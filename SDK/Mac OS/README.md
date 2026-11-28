# Code CIN SDK —— macOS

## 库文件

`libcodecin_native.dylib`，**arm64 与 x86_64 分开构建**（不支持 universal binary：
cgo 产物需要按架构分别编）。Release 资产名形如 `libcodecin_native-macos-arm64.dylib`。

## 构建

```bash
cd codecin/native
sh build.sh                       # 默认静态链接
```

前置：Go 1.26+、Xcode Command Line Tools（`xcode-select --install`）。

## 代码签名（重要）

Apple Silicon 上**未签名**的动态库会被内核直接拒绝加载（`dlopen` 返回
`code signature invalid`，Python 侧表现成 `OSError: dlopen(...)`）。本机自用可以
ad-hoc 签名：

```bash
codesign --force --sign - codecin/libcodecin_native.dylib
```

分发给最终用户时应使用 Developer ID 证书签名并对 App 做公证（notarization），
否则 Gatekeeper 会在首次运行时拦截。

> 顺带一提：`cincc -target aarch64-darwin` 生成的 Mach-O **可执行文件**也需要
> ad-hoc 签名（这是 Apple Silicon 的硬性要求，与权限位无关），见
> `docs/runtime/targets.md`。

## 注意事项

- 宿主进程架构必须与库一致；Rosetta 下运行 x86_64 宿主就要 x86_64 库；
- `@rpath` 依赖：库自身不依赖外部 dylib（静态链接），但仍建议用 `install_name_tool`
  检查一遍 `otool -L`；
- 权限：如果宿主是沙箱化 App（App Sandbox），需要允许 `com.apple.security.cs.disable-library-validation`，
  否则加载第三方 dylib 会被拦。

## 已验证

`aarch64-darwin` 的机器码后端只在本仓库的解释器差分测试（`codecin/native/mc/emu_test.go`）
与 `objdump` 反汇编核对中验证过，**尚未在真实 macOS 上跑过**（当前开发机没有 macOS）。
这条列在 `docs/roadmap.md` 的「真机验证」待办里。
