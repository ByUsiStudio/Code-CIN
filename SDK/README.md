# Code CIN SDK

在**宿主软件**（GUI、服务端、编辑器插件、移动端外壳）里嵌入 Code CIN 运行时的适配层。

Code CIN 的执行核心是一个 Go 编译出的 **c-shared 动态库**（`codecin_native`），
通过稳定的 C ABI 暴露给宿主。本目录放的是「让宿主用起来不疼」的封装与平台说明，
不是另一套运行时。

## 目录

| 路径 | 内容 | 状态 |
|---|---|---|
| `python/codecin_sdk.py` | Python 封装：`CodeCin` / `RunResult`，编译执行 CIN 源码或字节码 | ✅ 可用，有自动化用例 |
| `python/example.py` | 可直接运行的最小示例 | ✅ 可用 |
| `Windows/README.md` | DLL 放置、加载、ABI、注意事项 | 📄 说明 |
| `Linux/README.md` | `.so` 放置、`rpath`、Termux | 📄 说明 |
| `Mac OS/README.md` | `.dylib`、代码签名、arm64 | 📄 说明 |
| `Android/README.md` | JNI 封装路线、Termux 差异 | 📄 说明 |

C / C++ / .NET / Java 的**原生绑定尚未实现**：C ABI 已经稳定（见下），缺的是各语言的
薄封装与示例。要做时按「先 Python 封装 → 再按平台补 C 绑定」的顺序推进。

## Python 快速开始

```python
import sys
sys.path.insert(0, 'SDK/python')

from codecin_sdk import CodeCin, SdkError

if not CodeCin.is_available():
    raise SystemExit('原生引擎不可用')

rt = CodeCin()                     # 也可传 mem_size=... 调小内存
print(rt.version)                  # codecin-native 8.1.2 (Go)

res = rt.run_source('''
function main() -> int {
    println("hello from CIN")
    return 0
}
''')
print(res.ok, res.output, res.exit_code)
```

`RunResult` 字段：`status`（`ok`/`halted`/`unsupported`/`error`）、`output`（stdout 文本）、
`error`（错误信息或 `None`）、`steps`（执行步数）、`exit_code`（`main` 的返回值，失败为 -1）、
`raw`（引擎原始结果，含寄存器与内存段）。

编译失败、库缺失、引擎返回空结果都抛 `SdkError`；程序**运行期**错误不抛，写在
`result.error` 里（宿主通常要区分「编译不过」和「程序自己报错」）。

## C ABI（`codecin/codecin_native.h`）

| 函数 | 作用 |
|---|---|
| `codecin_run_v2(req, len, entry, sp, heapBase, memSize, maxSteps, seed, flags)` | 执行一次程序，返回结果块指针（失败返回 NULL） |
| `codecin_free(ptr)` | 释放上一条返回的结果块（**每次都必须调用**） |
| `codecin_run(...)` | 旧版入口，保留兼容；新代码用 `v2` |
| `codecin_crom_pack` / `codecin_crom_unpack` | `.crom` 内存镜像的压缩/解包 |
| `codecin_version()` | 库自报版本字符串 |
| `codecin_set_args(argv, argc)` | 注入 `arg_count()` / `arg(i)` 看到的数据 |

两条硬约束：

1. **结果块必须 `codecin_free`**，否则每次执行都泄漏；
2. **`flags` 位含义**：bit0 = 沙箱（拦截全部宿主能力系统调用），bit1 = 流式输出。
   两者都关时行为与 `codecin prog.cin` 一致。

请求/结果块的字节布局目前是包内私有格式（`codecin/native.py` 的
`_build_request_v2` / `_parse_result_v2` 是唯一权威实现）。宿主语言若不是 Python，
建议照这两个函数逐字段移植，并在库版本升级时同步 —— 这也是 C 绑定尚未落地的原因：
需要一个版本化的编解码模块。

## 平台差异一句话版

- **Windows**：`codecin_native.dll`，无外部依赖；控制台输出走 `WriteFile`。
- **Linux**：`libcodecin_native.so`，静态链接版无 glibc 版本要求；Termux 用同一份。
- **macOS**：`libcodecin_native.dylib`，arm64 与 x86_64 分开构建（不支持 universal）。
- **Android**：没有现成 `buildmode=c-shared` 产物，需用 Termux 或自行交叉编译 + JNI。

## 版本约定

`codecin.version.build_info()` 会报 `native_version_matches`（库自报版本里是否含包版本）。
宿主启动时建议做一次这个检查：库与包版本不一致时，请求/结果布局可能已经变了。
