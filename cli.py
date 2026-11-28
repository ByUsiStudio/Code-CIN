#!/usr/bin/env python3
"""Code CIN 入口 (兼容旧脚本的薄外壳)。

实现已拆分为 codecin/ 包:
  codecin.cli       命令行解析与启动 (唯一 CLI 入口)
  codecin.cpu       CPU 核心 (执行核, 由 Go 引擎驱动)
  codecin.assembler 汇编器 (.pl/.asm)
  codecin.cin       CIN 高级语言编译器 (.cin)
  codecin.native    Go 原生库桥接 (唯一执行引擎, Win/Linux/Termux)
  codecin.crom      CROM 内存镜像 / UCBC 字节码
  codecin.aot       AOT 构建 (--build-exe, 需 Go 工具链)
  codecin.cbackend  C 后端 (机器码路径的 C 转译)
  codecin.mkn       项目构建 (Maven 风格)
  codecin.pic       包管理 (pip 风格)
  codecin.cvm       CVM 虚拟机 / 模块运行时

注: `codecin.jit` 与 `codecin.debugger` 已于 v5.9.0 随纯 Python 解释器一起移除,
不要再在脚本里 import 它们 (旧文档提到的 `--jit` / 调试器均不存在)。

用法:
  codecin <program.[cin|pl|asm|bin]> [options]
  codecin --help
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from codecin.cli import main

if __name__ == '__main__':
    sys.exit(main())
