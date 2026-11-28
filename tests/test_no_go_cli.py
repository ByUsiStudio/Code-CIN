"""架构门禁: Go 侧只作为**库/内部工具**存在, 不对用户暴露 CLI 入口。

约定 (5.5.0 起, 8.1.2 修订):
Python 是唯一的**用户入口**。`codecin/native/` 下允许的 `package main` 只有两个,
且都不是给用户敲的命令:

* `codecin/native/main.go` —— c-shared 库入口, 由 Python ctypes 加载;
* `codecin/native/cmd/cincc/main.go` —— **内部** 机器码编译器, 由
  `codecin/cli.py` / `codecin/mkn.py` 以子进程方式调用, 不注册到
  `pyproject.toml` 的 `[project.scripts]`。

新增任何 `package main` 都必须在这里登记并说明理由, 否则视为又长出了一个
用户可见的 Go CLI。
"""

import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NATIVE = os.path.join(ROOT, 'codecin', 'native')

#: 允许存在的 `package main`, 以及它为什么不算「用户 CLI」。
ALLOWED_MAIN = {
    'codecin/native/main.go':
        'c-shared 库入口 (与 Python ctypes 共享)',
    'codecin/native/cmd/cincc/main.go':
        '内部机器码编译器, 由 Python CLI 子进程调用, 不注册命令',
}


def _go_files():
    out = []
    for base, dirs, files in os.walk(NATIVE):
        # Go 工具链忽略以 '.' 开头的目录; 这里同样跳过
        dirs[:] = [d for d in dirs if not d.startswith('.')]
        for name in files:
            if name.endswith('.go'):
                out.append(os.path.join(base, name))
    return out


def test_only_allowed_main_package_is_shared_lib_entry():
    mains = []
    for path in _go_files():
        with open(path, encoding='utf-8') as f:
            head = f.read(4096)
        if head.startswith('package main') or '\npackage main' in head:
            mains.append(os.path.relpath(path, ROOT).replace('\\', '/'))
    unexpected = sorted(set(mains) - set(ALLOWED_MAIN))
    assert not unexpected, (
        'Go 侧出现了未登记的 CLI 入口 (package main): '
        f'{unexpected}; 允许的只有 {sorted(ALLOWED_MAIN)}, '
        '新增入口请在本文件的 ALLOWED_MAIN 里登记并说明理由')
    missing = sorted(set(ALLOWED_MAIN) - set(mains))
    assert not missing, f'ALLOWED_MAIN 里登记的入口已不存在: {missing}'


def test_shared_lib_entry_is_cgo_shared_library():
    with open(os.path.join(NATIVE, 'main.go'), encoding='utf-8') as f:
        src = f.read()
    assert '#include <stdlib.h>' in src, 'main.go 不再是 cgo c-shared 库入口'
    assert 'import "C"' in src


def test_cincc_is_not_user_facing_command():
    """cincc 是内部工具: 不能在 [project.scripts] 里注册成用户命令。"""
    with open(os.path.join(ROOT, 'pyproject.toml'), encoding='utf-8') as f:
        text = f.read()
    scripts = re.search(r'^\[project\.scripts\]$(.*?)(?=^\[)',
                        text, re.M | re.S)
    assert scripts is not None, 'pyproject.toml 缺少 [project.scripts]'
    assert 'cincc' not in scripts.group(1), (
        'cincc 被注册成了用户命令: 它会绕过 Python CLI 的参数校验与日志, '
        '只应作为内部工具被子进程调用')


def test_no_go_cli_binary_committed():
    for name in ('codecin', 'codecin.exe', 'libcodecin_native.so',
                 'codecin_native.dll', 'libcodecin_native.dylib'):
        assert not os.path.exists(os.path.join(NATIVE, name)), \
            f'{name} 是构建产物, 不应出现在源码树里'
