#!/usr/bin/env bash
# Code CIN 发布脚本 (Linux / macOS / Termux) —— **只发布 sdist**。
#
# 为什么只发 sdist: 预编译原生库不进包, 由 setup.py 的 build_py 钩子在
# 用户机器上现场编译 (见 docs/BUILDING.md §6.2)。若把 wheel 也发到 PyPI,
# pip 会优先装 wheel 而跳过那次编译, 用户拿到的包将缺原生库、无法执行。
#
# 用法:
#   sh build.sh              # 构建 sdist + twine check
#   sh build.sh --upload     # 构建 + 上传到 PyPI (需 TWINE_USERNAME/TWINE_PASSWORD)
set -euo pipefail
cd "$(dirname "$0")"

# 发布物必须不含任何平台二进制 (用户安装时再编译)。
export CODECIN_SKIP_NATIVE=1

rm -rf dist build
python -m pip install --upgrade build twine
python -m build --sdist
python -m twine check dist/*.tar.gz

if [ "${1:-}" = "--upload" ]; then
    python -m twine upload dist/*.tar.gz
else
    echo "[build.sh] 已生成 dist/*.tar.gz; 加 --upload 才会上传 (只传 sdist, 不传 wheel)"
fi
