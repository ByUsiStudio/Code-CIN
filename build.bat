@echo off
rem Code CIN 发布脚本 (Windows) —— **只发布 sdist**。
rem
rem 为什么只发 sdist: 预编译原生库不进包, 由 setup.py 的 build_py 钩子在
rem 用户机器上现场编译 (见 docs/BUILDING.md §6.2)。若把 wheel 也发到 PyPI,
rem pip 会优先装 wheel 而跳过那次编译, 用户拿到的包将缺原生库、无法执行。
rem
rem 用法:
rem   build.bat             构建 sdist + twine check
rem   build.bat --upload    构建 + 上传到 PyPI (需 TWINE_USERNAME/TWINE_PASSWORD)
setlocal
cd /d "%~dp0"

rem 发布物必须不含任何平台二进制 (用户安装时再编译)。
set CODECIN_SKIP_NATIVE=1

if exist dist rmdir /s /q dist
if exist build rmdir /s /q build
python -m pip install --upgrade build twine || goto :fail
python -m build --sdist || goto :fail
python -m twine check dist/*.tar.gz || goto :fail

if /i "%~1"=="--upload" (
    python -m twine upload dist/*.tar.gz || goto :fail
) else (
    echo [build.bat] 已生成 dist/*.tar.gz; 加 --upload 才会上传 ^(只传 sdist, 不传 wheel^)
)
exit /b 0

:fail
echo [build.bat] 构建失败, 未上传任何产物。
exit /b 1
