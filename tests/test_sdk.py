"""SDK 门禁: `SDK/python` 的封装必须能真正加载引擎并跑通一段 CIN。

SDK 是给宿主软件用的入口, 它一旦失效 (接口改名/入口点算错/版本自检写反),
用户侧只会看到「加载失败」而仓库里的测试全绿 —— 所以这里用真实执行兜底。
"""

import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SDK_PY = os.path.join(ROOT, 'SDK', 'python')
if SDK_PY not in sys.path:
    sys.path.insert(0, SDK_PY)

from codecin_sdk import CodeCin, RunResult, SdkError  # noqa: E402

needs_engine = pytest.mark.skipif(
    not CodeCin.is_available(), reason='原生引擎不可用')

HELLO = '''
function main() -> int {
    println("hello from sdk")
    return 0
}
'''

RECURSIVE = '''
function fib(int n) -> int {
    if (n < 2) { return n }
    return fib(n - 1) + fib(n - 2)
}

function main() -> int {
    println(int_to_str(fib(10)))
    return 3
}
'''


def test_is_available_never_raises():
    assert isinstance(CodeCin.is_available(), bool)


@needs_engine
def test_version_reports_native_engine_and_package_version():
    import codecin

    version = CodeCin().version
    assert 'codecin-native' in version
    # 包与库版本必须一致, 否则请求/结果布局可能已经变了
    assert codecin.__version__ in version, version


@needs_engine
def test_run_source_returns_output_and_result_fields():
    result = CodeCin().run_source(HELLO, filename='hello.cin')
    assert isinstance(result, RunResult)
    assert result.ok, (result.status_name, result.error)
    assert result.output == 'hello from sdk\n'
    assert result.exit_code == 0
    assert result.steps > 0
    assert result.error is None


@needs_engine
def test_run_source_bootstraps_main_and_keeps_return_value():
    """入口点必须是 bootstrap (CALL main; HALT), 不是 main 的函数体。

    算错入口时 main 的 RET 会在空栈上弹出, 引擎报 "Stack underflow" ——
    这正是本用例要钉住的回归。
    """
    result = CodeCin().run_source(RECURSIVE, filename='fib.cin')
    assert result.ok, result.error
    assert result.output == '55\n'
    assert result.exit_code == 3
    assert 'underflow' not in (result.error or '').lower()


@needs_engine
def test_run_file_expands_relative_imports(workdir):
    lib = os.path.join(workdir, 'util.cin')
    with open(lib, 'w', encoding='utf-8') as f:
        f.write('function answer() -> int { return 42 }\n')
    main = os.path.join(workdir, 'main.cin')
    with open(main, 'w', encoding='utf-8') as f:
        f.write('import "./util.cin"\n\n'
                'function main() -> int {\n'
                '    println(int_to_str(answer()))\n'
                '    return 0\n}\n')
    result = CodeCin().run_file(main)
    assert result.ok, result.error
    assert result.output == '42\n'


@needs_engine
def test_run_file_missing_path_raises_oserror(workdir):
    with pytest.raises(OSError):
        CodeCin().run_file(os.path.join(workdir, 'nope.cin'))


@needs_engine
def test_compile_error_raises_sdk_error():
    with pytest.raises(SdkError):
        CodeCin().run_source('function main( -> int { return 0 }',
                             filename='broken.cin')


@needs_engine
def test_runtime_error_is_reported_not_raised():
    result = CodeCin().run_source(
        'function main() -> int {\n'
        '    int zero = 0\n'
        '    int bad = 1 / zero\n'
        '    println(int_to_str(bad))\n'
        '    return 0\n}\n', filename='div0.cin')
    assert not result.ok
    assert not result.ok and (result.error or result.status != 0)


@needs_engine
def test_sandbox_mode_blocks_host_capability():
    """沙箱模式下宿主能力调用必须失败, 而不是静默成功。

    `file_exists` 是 HOST_BUILTINS 里注册的宿主能力 (走 SYS), 不需要 import。
    """
    source = ('function main() -> int {\n'
              '    println(int_to_str(file_exists("x.txt")))\n'
              '    return 0\n}\n')
    runtime = CodeCin()
    normal = runtime.run_source(source, filename='sandbox.cin')
    blocked = runtime.run_source(source, filename='sandbox.cin', sandbox=True)
    assert normal.ok or normal.error, '普通模式连编译都不该静默失败'
    assert blocked.error or blocked.status != 0, '沙箱没有拦住宿主能力'
