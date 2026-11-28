#!/usr/bin/env python3
"""Code CIN SDK 最小示例: 在宿主进程里编译并执行 CIN 源码。

    python SDK/python/example.py

需要能 `import codecin`（源码树根，或已安装的 codecin 包）以及可用的原生引擎。
"""

import os
import sys

# 源码树里直接运行本示例时, 把仓库根加入 sys.path (安装后不需要)。
_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(os.path.dirname(_HERE)))

from codecin_sdk import CodeCin, SdkError  # noqa: E402

SOURCE = '''
function fib(int n) -> int {
    if (n < 2) { return n }
    return fib(n - 1) + fib(n - 2)
}

function main() -> int {
    println("fib(10) = " + int_to_str(fib(10)))
    return 0
}
'''


def main() -> int:
    if not CodeCin.is_available():
        print('原生引擎不可用: 先构建 codecin/native 下的共享库', file=sys.stderr)
        return 1

    try:
        runtime = CodeCin()
    except SdkError as exc:
        print(f'加载失败: {exc}', file=sys.stderr)
        return 1

    print(f'engine: {runtime.version}')
    result = runtime.run_source(SOURCE, filename='example.cin')
    print(f'status: {result.status_name}, steps: {result.steps}, '
          f'exit: {result.exit_code}')
    print('--- program output ---')
    print(result.output, end='')
    if result.error:
        print(f'--- error: {result.error}', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
