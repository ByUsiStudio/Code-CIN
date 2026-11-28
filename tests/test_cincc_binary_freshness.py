"""门禁: 仓库里的预编译 `cincc` 必须与当前源码同步。

`codecin/native/cincc(.exe)` 是提交进仓库的构建产物 (方便不装 Go 的用户直接用
`--native`)。它一旦落后于源码, `--native` 就会出现「源码明明支持、二进制报暂不支持」
的假故障 —— 8.1.2 就发生过: 源码已支持 aarch64-darwin, 而仓库里的 exe 仍报
``暂不支持目标 aarch64-darwin``。

这个用例只看二进制: 对四个目标各编一次最小程序并核对产物魔数。重建命令::

    cd codecin/native && go build -o cincc.exe ./cmd/cincc
"""

import os
import subprocess

import pytest

from codecin import cli

CINCC = cli._find_cincc()

pytestmark = pytest.mark.skipif(CINCC is None, reason='保留的 cincc 未构建')

#: 目标 → 产物魔数 (ELF64 / PE32+ / Mach-O arm64 小端)。
TARGETS = {
    'x86_64-linux': b'\x7fELF',
    'x86_64-windows': b'MZ',
    'aarch64-linux': b'\x7fELF',
    'aarch64-darwin': b'\xcf\xfa\xed\xfe',
}

PROGRAM = 'function main() -> int { println("ok") return 0 }\n'


def test_prebuilt_cincc_supports_all_four_targets(workdir):
    src = os.path.join(workdir, 'hello.cin')
    with open(src, 'w', encoding='utf-8') as f:
        f.write(PROGRAM)
    for target, magic in TARGETS.items():
        out = os.path.join(workdir, 'hello-' + target)
        proc = subprocess.run([CINCC, '-target', target, '-o', out, src],
                              capture_output=True, text=True, encoding='utf-8',
                              errors='replace', timeout=120)
        assert proc.returncode == 0, (
            f'预编译 cincc 不支持 -target {target} (二进制已落后于源码?):\n'
            f'  {proc.stdout}{proc.stderr}\n'
            f'  重建: cd codecin/native && go build -o cincc.exe ./cmd/cincc')
        with open(out, 'rb') as f:
            head = f.read(4)
        assert head.startswith(magic), (target, head)
