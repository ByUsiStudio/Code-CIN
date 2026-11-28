"""Code CIN SDK —— 在宿主应用（Python）里嵌入 CIN 运行时。

这个封装只依赖 `codecin` 包本身与 Go 原生引擎（`codecin_native` 共享库），
不依赖 `codecin` 的命令行入口，因此可以直接被 GUI / 服务端 / 编辑器插件调用。

三层接口:

* :meth:`CodeCin.is_available` / :attr:`CodeCin.version` —— 能力自检;
* :meth:`CodeCin.run_source` / :meth:`CodeCin.run_file` —— 编译并执行 CIN 源码,
  返回 :class:`RunResult`（输出、退出码、错误、步数）;
* :meth:`CodeCin.run_bytecode` —— 直接跑已编码的字节码 + 数据段（给需要
  缓存编译结果、或自己生成字节码的宿主用）。

限制（与 `codecin --build-exe` / `--native` 的边界一致）:

* 只支持当前宿主平台的引擎；交叉执行不在 SDK 范围内；
* 不支持 `extern` 全局符号（那是对象/链接流程的特性，见 `--emit-object`）;
* 宿主能力（网络/图形/音频/FFI）由引擎侧按平台提供，沙箱模式可整体拦截。

示例见同目录 `example.py`，平台加载细节见 `SDK/<平台>/README.md`。
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence, Tuple

__all__ = ['SdkError', 'RunResult', 'CodeCin']

#: 引擎 result['status'] 的含义（与 codecin/native.py 的解析保持一致）。
_STATUS_NAMES = {0: 'ok', 1: 'halted', 2: 'unsupported', 3: 'error'}


class SdkError(RuntimeError):
    """SDK 层错误: 原生库缺失、编译失败、引擎返回空结果。"""


@dataclass
class RunResult:
    """一次执行的结果。

    ``output`` 是程序写到 stdout 的文本（已按 UTF-8 解码）；
    ``exit_code`` 是 CIN ``main`` 的返回值（即 x0 寄存器），失败时为 -1。
    """

    status: int
    output: str
    error: Optional[str]
    steps: int
    exit_code: int
    raw: Dict[str, Any] = field(default_factory=dict, repr=False)

    @property
    def ok(self) -> bool:
        """程序是否正常跑完（无错误）。"""
        return self.status in (0, 1) and not self.error

    @property
    def status_name(self) -> str:
        return _STATUS_NAMES.get(self.status, f'unknown({self.status})')

    def __str__(self) -> str:                 # pragma: no cover - 便于调试
        tail = f' error={self.error!r}' if self.error else ''
        return (f'<RunResult {self.status_name} exit={self.exit_code} '
                f'steps={self.steps}{tail}>')


class CodeCin:
    """嵌入宿主进程的 CIN 运行时。

    构造即加载原生库（失败抛 :class:`SdkError`）；用
    :meth:`is_available` 做不抛异常的探测。
    """

    def __init__(self, *, mem_size: int = 1 << 30) -> None:
        from codecin import native

        #: 每次执行分配的虚拟内存（稀疏分页, 只占实际写入的物理页）。
        self.mem_size = int(mem_size)
        self._native = native
        engine = native.get_engine()
        if engine is None:
            raise SdkError(
                '原生引擎不可用: 未找到 codecin_native 共享库。\n'
                '  源码检出: sh codecin/native/build.sh (Windows: .\\build.ps1)\n'
                '  已安装包: 安装时需要 Go 工具链现场编译, 或从 Release 下载对应'
                '平台的预编译库放进 codecin/ 目录')
        self._engine = engine

    # ---------------- 自检 ----------------

    @staticmethod
    def is_available() -> bool:
        """原生引擎是否可用（绝不抛异常）。"""
        try:
            from codecin import native
            return native.get_engine() is not None
        except Exception:
            return False

    @property
    def version(self) -> str:
        """原生库自报版本，例如 ``codecin-native 8.1.2 (Go)``。"""
        try:
            raw = self._engine.version
            return str(raw() if callable(raw) else raw or '')
        except Exception:                      # pragma: no cover - 库异常
            return ''

    # ---------------- 执行 ----------------

    def run_file(self, path: str, **kwargs: Any) -> RunResult:
        """编译并执行一个 ``.cin`` 文件（支持 ``import`` 展开）。"""
        from codecin.cin import CINCompiler

        abspath = os.path.abspath(path)
        try:
            program = CINCompiler().compile(abspath)
        except OSError:
            raise
        except Exception as exc:
            raise SdkError(f'编译失败 ({path}): {exc}') from exc
        return self._run_compiled(program, **kwargs)

    def run_source(self,
                   source: str,
                   *,
                   filename: str = '<sdk>',
                   input_data: bytes = b'',
                   args: Optional[Sequence[str]] = None,
                   max_steps: int = 0,
                   seed: int = 0,
                   sandbox: bool = False) -> RunResult:
        """编译并执行一段 CIN 源码。

        ``filename`` 只用于报错定位：**``import`` 需要真实文件**，因为导入展开
        以文件路径为基准。要跑带 ``import`` 的源码请落盘后用 :meth:`run_file`。
        """
        from codecin.cin import CINCompiler

        try:
            program = CINCompiler().compile_source(source, filename=filename)
        except Exception as exc:
            raise SdkError(f'编译失败 ({filename}): {exc}') from exc
        return self._run_compiled(program, input_data=input_data, args=args,
                                  max_steps=max_steps, seed=seed,
                                  sandbox=sandbox)

    def _run_compiled(self, program: Any, **kwargs: Any) -> RunResult:
        """把 :class:`codecin.cin.CompileResult` 编码并执行。"""
        labels: Dict[str, int] = dict(getattr(program, 'labels', {}) or {})
        labels.update(getattr(program, 'data_labels', {}) or {})
        # 注意: 编译结果的 entry 是 **0 = bootstrap (CALL main; HALT)**,
        # 不是 main 的函数体入口。用 labels['main'] 当入口会跳过 bootstrap,
        # main 的 RET 就会在空栈上弹出 → "Stack underflow"。
        entry = int(getattr(program, 'entry_pc', 0) or 0)
        try:
            bytecode = self._native.encode_program(
                program.instructions, entry, labels)
        except Exception as exc:               # pragma: no cover - 编码异常
            raise SdkError(f'字节码编码失败: {exc}') from exc

        segments: List[Tuple[int, bytes]] = [
            (int(addr), bytes(data))
            for addr, data in (getattr(program, 'data_writes', []) or [])]
        return self.run_bytecode(bytecode, segments, entry=entry, **kwargs)

    def run_bytecode(self,
                     bytecode: bytes,
                     segments: Sequence[Tuple[int, bytes]] = (),
                     *,
                     entry: int = 0,
                     input_data: bytes = b'',
                     args: Optional[Sequence[str]] = None,
                     max_steps: int = 0,
                     seed: int = 0,
                     sandbox: bool = False) -> RunResult:
        """执行已编码的字节码（``codecin.native.encode_program`` 的产物）。"""
        mem_size = self.mem_size
        sp = (mem_size - self._stack_slot) & ~0x7
        heap_base = mem_size // 2
        result = self._engine.run_v2(
            bytecode=bytecode,
            segments=list(segments),
            entry=int(entry),
            sp=sp,
            heap_base=heap_base,
            mem_size=mem_size,
            input_data=input_data,
            max_steps=int(max_steps),
            args=list(args or []),
            seed=int(seed) or None,
            sandbox=bool(sandbox),
            stream_output=False,
        )
        if result is None:
            raise SdkError('原生引擎返回空结果 (库与包版本不匹配? 请重建原生库)')
        regs = result.get('regs') or []
        error = result.get('error')
        return RunResult(
            status=int(result.get('status', 0)),
            output=str(result.get('output', '')),
            error=str(error) if error else None,
            steps=int(result.get('steps', 0)),
            exit_code=int(regs[0]) if (regs and not error) else -1,
            raw=result,
        )

    # ---------------- 内部 ----------------

    @property
    def _stack_slot(self) -> int:
        from codecin import Constants
        return int(Constants.STACK_SLOT)
