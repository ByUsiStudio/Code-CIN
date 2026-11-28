# Code CIN SDK —— Windows

## 库文件

`codecin_native.dll`（c-shared，x86_64）。源码树里由 `codecin/native/build.ps1` 生成到
`codecin/` 目录；Release 页的资产名带平台后缀（`libcodecin_native-windows-x64.dll`），
下载后改回 `codecin_native.dll` 再放进 `codecin/`。

## 装载顺序（`codecin/native.py::_lib_candidates`）

1. 环境变量 `CODECIN_NATIVE_LIB` 指定的路径；
2. 包目录 `codecin/`；
3. `codecin/native/`；
4. PyInstaller 解包目录（打包成单文件 exe 时）。

宿主如果是非 Python 程序，直接用 `LoadLibraryW` / `LoadLibraryA` 加载，函数签名见
`codecin/codecin_native.h`。**同一进程只加载一次**：库内部持有全局状态（args 注入、
控制台句柄），重复 `LoadLibrary` 会得到同一模块句柄，但重复初始化没有意义。

## 构建

```powershell
cd codecin\native
.\build.ps1                      # 默认先试静态链接, 失败回退动态
$env:CODECIN_STATIC = '0'; .\build.ps1   # 强制动态链接
```

前置：Go 1.26+ 且 cgo 可用（需要 `gcc`：MinGW-w64 / TDM-GCC / llvm-mingw 任一在 PATH 里）。

## 注意事项

- **控制台编码**：库内输出走 `WriteFile` 直接写字节，不经 CRT，因此不受 `chcp` 影响；
  宿主自己拿到的 `output` 是 UTF-8 文本，写界面时按 UTF-8 解码。
- **没有控制台时**（GUI 宿主）：stdout 句柄可能无效，输出仍然会回传到 `output` 字段，
  宿主从结果里取即可，不要依赖进程 stdout。
- **DLL 位数必须与宿主进程一致**：x86 宿主无法加载 x64 库。
- **杀毒/EDR**：c-shared 库带 cgo 运行时，个别 EDR 会对 `LoadLibrary` 敏感，
  必要时给 DLL 签名或加入白名单。

## 已验证

`SDK/python/example.py` 在 Windows 11 + CPython 3.15 上跑通（`codecin-native 8.2.0 (Go)`）。
