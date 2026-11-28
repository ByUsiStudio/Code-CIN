# Code CIN SDK —— Android

Android **没有**现成的 `libcodecin_native.so`：`go build -buildmode=c-shared` 的产物
依赖桌面 libc 语义，直接丢进 APK 的 `jniLibs/` 不会可用。目前有两条可行路线。

## 路线 A：Termux（无需改动，推荐先走这条）

Termux 是一个完整的 Linux 用户态，自带 cgo 工具链：

```bash
pkg install golang clang python
cd codecin/native && sh build.sh      # 直出 libcodecin_native.so
python -c "from codecin import native; print(native.get_engine().version)"
```

Termux 上 `SYS 68`（Termux 专属功能号）有实现，`termux.cin` 标准库可用；
桌面 Linux 没有这个功能号，所以**同一份 CIN 源码在 Termux 和桌面上的可用能力不同**，
这是运行期能力差异，不是 SDK ABI 差异。

## 路线 B：NDK 交叉编译 + JNI 外壳（尚未实现）

要做成普通 Android App 内嵌，需要：

1. 用 NDK 的 clang 以 `-target aarch64-linux-android<API>` 构建 cgo 产物
   （`CGO_ENABLED=1 CC=<ndk>/toolchains/llvm/prebuilt/*/bin/aarch64-linux-android<API>-clang`），
   并处理 `libc++_shared` / `liblog` 的链接；
2. 写一层 **JNI 薄封装**（`Java_codecin_runtime_run` → `codecin_run_v2`），
   把请求/结果块按 `codecin/native.py` 的布局编解码（不要另造格式）;
3. 把 `.so` 放进 `app/src/main/jniLibs/arm64-v8a/`，按 ABI 分包（`arm64-v8a` 优先，
   `armeabi-v7a` 需要 arm32 后端，尚未支持）;
4. 给 `System.loadLibrary("codecin_native")` 做失败降级：设备上没有对应 ABI 时，
   在界面上明确提示「该设备不支持」而不是崩溃。

**当前状态**：路线 B 的 JNI 封装与 NDK 构建脚本都还没写。
`SDK/README.md` 里的 C ABI 表就是封装时要照着实现的部分。

## 内存与体积

- 引擎默认申请 1 GiB **稀疏**内存，只占实际写入的物理页 —— 手机上看 RSS 通常只有几百 KB，
  但 `--mem-size` 在 SDK 层是构造参数（`CodeCin(mem_size=...)`），低端机建议降到 64–256 MiB；
- c-shared 库本身约 10–13 MB，APK 里按 ABI 分包后每个包只带一份。

## 已验证

未验证。当前没有任何 Android 设备或模拟器参与构建/测试，本页描述的是路线而非现状。
