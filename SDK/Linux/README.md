# Code CIN SDK —— Linux

## 库文件

`libcodecin_native.so`（c-shared，x86_64 / aarch64 各一份）。Release 资产名形如
`libcodecin_native-linux-x64.so`，下载后改回 `libcodecin_native.so` 放进 `codecin/`。

## 构建

```bash
cd codecin/native
sh build.sh                       # 默认静态链接 (无 glibc 版本要求)
CODECIN_STATIC=0 sh build.sh      # 动态链接 (依赖宿主 glibc)
```

前置：Go 1.26+ 与 `gcc`（`build-essential`）。

## 装载与 rpath

- 由 `codecin/native.py` 加载时，搜索顺序是环境变量 → 包目录 → `codecin/native/`；
- 非 Python 宿主用自己的 `dlopen`，或链接时加 `-Wl,-rpath,'$ORIGIN'` 让 `.so`
  与可执行文件同目录即可被找到（**务必用 `$ORIGIN`，不要写绝对路径**）；
- 发行到只读文件系统的镜像里时，把 `.so` 放在 `/usr/lib/codecin/` 并配
  `/etc/ld.so.conf.d/codecin.conf`。

## Termux / Android 差异

- Termux 自带 cgo 工具链，`sh build.sh` 可直出 `.so`，与桌面 Linux 完全同一份代码；
- 纯 Android（非 Termux）**没有**现成的 `buildmode=c-shared` 产物：Android 动态库
  要按 NDK 的 `libc++_shared` / `__ANDROID_API__` 规则构建，且需要 JNI 外壳，
  见 `SDK/Android/README.md`；
- Termux 上 `SYS 68`（Termux 专属功能号）有实现，桌面 Linux 没有 —— 这属于
  标准库 `termux.cin` 的运行期能力，不影响 SDK 层的 ABI。

## 注意事项

- 同一进程只 `dlopen` 一次；引擎持有全局状态（args、控制台句柄）；
- 静态链接版可以被 `fork()` 之后继续使用；动态链接版在 `chroot`/容器里要注意
  glibc 版本；
- 输出是 UTF-8 字节流，宿主按 UTF-8 解码。

## 已验证

在本仓库 CI（ubuntu-latest）里由 `integration` 作业构建并加载该库，
`tests/test_features_*` 全部基于它运行。
