"""测试辅助: 构造指令级程序 / 汇编程序 / 运行 CPU (v5.9.0 起 native-only)。

也提供「外部工具是否可用」的共享判据, 让缺工具的环境 skip 而不是 fail
(缺 Go / git / C 编译器时直接报错, 会让新机器上一次 pytest 就一屏红)。
"""

import os
import shutil

import pytest

from codecin import CPU, Config


def cc_for_target(target_name: str):
    """某个 AOT 目标可用的 C 编译器描述; 找不到返回 ``None``。

    对象链接与 AOT 的 C 路径都要调 C 编译器 (Windows 上是 mingw/clang/zig,
    Linux 上是本机 gcc/clang 或交叉驱动)。
    """
    try:
        from codecin import toolchain
        spec = toolchain.get_target(target_name)
    except Exception:
        return None
    try:
        return toolchain.find_compiler(spec) or toolchain.find_zig()
    except Exception:
        return None


def _host_target_name() -> str:
    from codecin.cbackend import _host_target_name as host_name
    try:
        return host_name()
    except Exception:
        return ''


def host_c_compiler():
    """本机（宿主目标）可用的 C 编译器描述; 找不到返回 ``None``。"""
    name = _host_target_name()
    return cc_for_target(name) if name else None


def requires_cc(target_name: str):
    """生成「该目标需要 C 编译器」的 skipif 标记。"""
    return pytest.mark.skipif(
        cc_for_target(target_name) is None,
        reason=f'{target_name} 目标没有可用的 C 编译器')


#: 需要宿主目标的 C 编译器 (对象链接 / AOT 的 C 路径)。
requires_host_cc = pytest.mark.skipif(
    host_c_compiler() is None,
    reason='本机没有可用于宿主目标的 C 编译器 (对象链接/AOT C 路径需要)')

#: 需要 x86_64-linux 目标的 C 编译器 (交叉编译用例; Windows 上通常没有)。
requires_linux_cc = requires_cc('x86_64-linux')

#: 需要 go 命令 (AOT native 构建 / 原生库重建)。
requires_go = pytest.mark.skipif(
    shutil.which('go') is None, reason='未安装 Go 工具链')

#: 需要 git 命令 (pic 的发布/安装走 Git 仓库)。
requires_git = pytest.mark.skipif(
    shutil.which('git') is None, reason='需要 git 命令')


def reg(n: int):
    return ('reg', n)


def imm(v: int):
    return ('imm', v)


def mem(base: int, off: int = 0):
    return ('mem', base, off)


def new_cpu(**cfg) -> CPU:
    """空程序 CPU (指令由调用方直接赋值)。"""
    defaults = {'log_level': 'ERROR'}
    defaults.update(cfg)
    return CPU(Config(**defaults))


def run_program(program, **cfg) -> CPU:
    """运行指令元组程序 (Go 原生引擎), 返回执行完的 CPU。"""
    cpu = new_cpu(**cfg)
    cpu.instructions = list(program)
    cpu.entry_pc = 0
    cpu.pc = 0
    cpu.run()
    return cpu


def run_cin_source(source: str, **cfg) -> CPU:
    """编译并运行 CIN 源码 (内存内, 无需文件)。"""
    from codecin.cin import CINCompiler
    bounds = cfg.pop('bounds_check', False)
    res = CINCompiler().compile_source(source, bounds_check=bounds)
    cpu = new_cpu(**cfg)
    cpu.instructions = res.instructions
    cpu.labels = res.labels
    cpu.data_labels = res.data_labels
    for addr, data in res.data_writes:
        cpu.memory.write_block(addr, data)
    cpu.entry_pc = 0
    cpu.pc = 0
    cpu.run()
    return cpu


def asm_program(source: str, workdir: str, name: str = 'prog.asm', **cfg) -> CPU:
    """从汇编源码加载 CPU。"""
    path = os.path.join(workdir, name)
    with open(path, 'w', encoding='utf-8') as f:
        f.write(source)
    defaults = {'log_level': 'ERROR'}
    defaults.update(cfg)
    return CPU(Config(**defaults), path)


def run_cin_file(path: str, **cfg) -> CPU:
    """从文件编译并运行 CIN 源码 (支持 import 展开)。"""
    defaults = {'log_level': 'ERROR'}
    defaults.update(cfg)
    cpu = CPU(Config(**defaults), path)
    cpu.run()
    return cpu


def snapshot(cpu: CPU) -> dict:
    """执行后的确定性状态 (用于一致性比较)。"""
    return {
        'pc': cpu.pc,
        'sp': cpu.sp,
        'heap': cpu.heap_ptr,
        'regs': cpu.regs.get_all(),
        'vec': cpu.vec_regs.get_all(),
        'flags': dict(cpu.pstate),
        'mem': cpu.memory.get_snapshot(),
    }
