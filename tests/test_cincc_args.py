"""8.2.0 回归: cincc 产出的程序能拿到命令行参数与标准输入。

这三个功能号 (``SYS 129/130/131``) 以前在四个目标上都没有实现, 于是
``--native`` 编出来的程序既读不到命令行参数, 也没有 ``input_str()`` ——
``gostd.cin`` 的 ``go_os_args_len`` / ``go_os_args_get`` 正是这两条, 整个库
因此在 Windows 上编不过。

这里钉住四件事:

* ``arg_count()`` / ``arg(i)`` 与引擎一致 (含越界、负数、引号参数);
* ``input_str()`` 一行一行地返回, 连续的 CRLF / LF 都只吃掉行尾;
* 读完之后继续读返回空串 (EOF 语义与引擎一致);
* ``gostd.cin`` 在 PE 目标上确实能编过 (这是这几条 SYS 的直接受益者)。

运行 PE 的用例只在 Windows 上跑, 其余平台只看编译结果。
"""

import os
import subprocess

import pytest

from codecin import cli

CINCC = cli._find_cincc()
needs_cincc = pytest.mark.skipif(CINCC is None, reason='cincc 未构建')
needs_windows = pytest.mark.skipif(os.name != 'nt',
                                   reason='只能在 Windows 上执行 PE 产物')

ARGS_PROGRAM = '''
function main() -> int {
    int n = arg_count()
    println(n)
    int i = 0
    while (i < n) {
        println(arg(i))
        i = i + 1
    }
    println("<" + arg(99) + ">")
    println("<" + arg(-1) + ">")
    return 0
}
'''

LINES_PROGRAM = '''
function main() -> int {
    string a = input_str()
    string b = input_str()
    string c = input_str()
    println("1=[" + a + "]")
    println("2=[" + b + "]")
    println("3=[" + c + "]")
    return 0
}
'''


def _build(workdir, source, name='prog.cin', target='x86_64-windows'):
    src = os.path.join(workdir, name)
    with open(src, 'w', encoding='utf-8') as f:
        f.write(source)
    out = os.path.join(workdir, name.replace('.cin', '.exe'))
    proc = subprocess.run([CINCC, '-target', target, '-o', out, src],
                          capture_output=True, text=True, encoding='utf-8',
                          errors='replace', timeout=180)
    return proc, out


def _run(exe, args=(), stdin=b''):
    proc = subprocess.run([exe, *args], input=stdin, capture_output=True,
                          timeout=120)
    return (proc.returncode,
            proc.stdout.decode('utf-8', 'replace').replace('\r\n', '\n'))


@needs_cincc
@needs_windows
def test_cli_args_match_engine(workdir, capsys):
    """`arg_count` / `arg(i)` 与引擎逐行一致 (含引号、越界与负数)。"""
    from tests.helpers import run_cin_source

    proc, exe = _build(workdir, ARGS_PROGRAM)
    assert proc.returncode == 0, proc.stderr

    args = ['one', 'two words', 'three']
    code, got = _run(exe, args)
    assert code == 0

    run_cin_source(ARGS_PROGRAM, program_args=list(args))
    expected = capsys.readouterr().out.replace('\r\n', '\n')
    assert got == expected
    # 显式确认分词结果, 不只依赖「与引擎一致」
    lines = got.splitlines()
    assert lines[0] == '3'
    assert lines[1:4] == ['one', 'two words', 'three']
    assert lines[4] == '<>'      # 越界 -> 空串
    assert lines[5] == '<>'      # 负数 -> 空串


@needs_cincc
@needs_windows
def test_cli_args_without_arguments(workdir):
    proc, exe = _build(workdir, ARGS_PROGRAM)
    assert proc.returncode == 0, proc.stderr
    code, got = _run(exe)
    assert code == 0
    assert got.splitlines()[0] == '0'


@needs_cincc
@needs_windows
def test_readline_returns_one_line_per_call(workdir):
    """连续三次 `input_str()` 各取一行; 行尾 CRLF/LF 都要吃掉。"""
    proc, exe = _build(workdir, LINES_PROGRAM)
    assert proc.returncode == 0, proc.stderr

    code, got = _run(exe, stdin=b'alpha\r\nbeta\r\ngamma\r\n')
    assert code == 0
    assert got == '1=[alpha]\n2=[beta]\n3=[gamma]\n', got

    # 只有 LF 的输入同样正确 (Unix 风格文件/管道)
    code, got = _run(exe, stdin=b'alpha\nbeta\ngamma\n')
    assert got == '1=[alpha]\n2=[beta]\n3=[gamma]\n', got


@needs_cincc
@needs_windows
def test_readline_eof_returns_empty(workdir):
    proc, exe = _build(workdir, LINES_PROGRAM)
    assert proc.returncode == 0, proc.stderr
    code, got = _run(exe, stdin=b'only-one\n')
    assert code == 0
    assert got == '1=[only-one]\n2=[]\n3=[]\n', got


@needs_cincc
@needs_windows
def test_readline_with_empty_lines(workdir):
    """空行必须原样返回空串, 不能跳过 (否则行号会错位)。"""
    proc, exe = _build(workdir, LINES_PROGRAM)
    assert proc.returncode == 0, proc.stderr
    code, got = _run(exe, stdin=b'\nsecond\n\n')
    assert code == 0
    assert got == '1=[]\n2=[second]\n3=[]\n', got


@needs_cincc
def test_gostd_compiles_for_pe(workdir):
    """`gostd.cin` 依赖 `arg_count`/`arg`; 这两个补齐前它在 PE 目标编不过。"""
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    lib = os.path.join(root, 'codecin', 'lib', 'gostd', 'src', 'gostd.cin')
    out = os.path.join(workdir, 'gostd.exe')
    proc = subprocess.run([CINCC, '-target', 'x86_64-windows', '-o', out, lib],
                          capture_output=True, text=True, encoding='utf-8',
                          errors='replace', timeout=180)
    assert proc.returncode != 0          # 库没有 main, 链接期才会报
    assert '未定义标签: main' in (proc.stdout + proc.stderr), (
        f'gostd.cin 在 PE 目标上的失败原因不是缺 main, 说明又缺了别的功能号:\n'
        f'{proc.stdout}{proc.stderr}')
