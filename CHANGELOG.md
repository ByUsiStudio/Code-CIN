# Code CIN 更新日志

本文件记录 Code CIN 项目的所有重要变更。格式遵循 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.0.0/) 规范，
版本号遵循 [语义化版本](https://semver.org/lang/zh-CN/)。

---

## [8.2.0] - 2026-11-28

### 发布说明 (Release 8.2.0)

8.2.0 把机器码路径上「程序与外界打交道」缺的三块补齐，并让这些能力真正可验证。

补的三块都在 `cincc`（机器码后端）里：**命令行参数**（`SYS 129/130`）、
**标准输入**（`SYS 131`）、**宿主信息**（`SYS 93–96`）。在此之前 `--native`
编出来的程序拿不到 `argv`、没有 `input_str()`、一碰 `cpu_count()` 就在编译期
报「暂不支持指令」。补齐后 `gostd.cin` 能在 Windows 的机器码路径编过，内置库
在 `x86_64-windows` 上从 35/41 升到 **36/41**。

可验证性同步跟上：CI 新增 Windows PE 作业（本机执行 `.exe`），`integration`
作业开始构建 `cincc`（此前 `--native` 用例在 CI 上全部静默 skip），并新增
「四目标产物冒烟」用例守住预编译/本地构建的 `cincc` 与源码一致。

同时修掉一批长期红灯：CI 的 lint 作业因为命令里写了不存在的 `cpu.py` 必然
失败；「Go 侧不允许 CLI」的门禁与 8.x 的 `cincc` 自相矛盾；15 个 Go 文件
`gofmt` 不干净；10 个用例把「本机没装 Go/git/C 编译器」当成失败；测试会误提交
主仓库。Python 基线统一到 3.9，覆盖率从 72% 提到 80%。

### 新增 (Added)

- **`x86_64-windows` 的 `SYS 129/130/131`（`arg_count` / `arg` / `input_str`）**:
  `--native` 编出的程序此前**拿不到命令行参数**，也没有 `input_str()` —— 机器码
  后端从来没把 `argv` 接进来。现在用 `GetCommandLineA` + 一段最小分词（空格/
  制表符分隔，双引号成组，不做反斜杠转义），`input_str()` 走
  `GetStdHandle(STD_INPUT_HANDLE)` + `ReadFile`，并维护行缓冲状态（一次
  `ReadFile` 往往把整个文件读进来），连续调用才一行一行返回，行尾 `\r\n`/`\n`
  都会被吃掉，EOF 之后返回空串 —— 与引擎逐字一致。
  直接受益者 **`gostd.cin`**（`go_os_args_len` / `go_os_args_get`）。
- **`x86_64-windows` 的 `SYS 93–96`（`cpu_count` / `arch_name` / `mem_info` /
  `is_android`）**: 这四个此前四个目标全缺。Windows 侧用
  `GetActiveProcessorCount`（不用只报当前处理器组的 `GetSystemInfo`，64 核以上
  会截断）/ 静态串 `"amd64"`（与引擎 `runtime.GOARCH` 对齐，不是 `"x86_64"`）/
  `GlobalMemoryStatusEx` 拼出与引擎同格式的 `{"total_kb":N,"free_kb":M}` / 常量 0。
- **`x86_64-windows` 的 `SYS 83`（PATHABS）**: 用 `GetFullPathNameA` 一次完成
  「相对 → 绝对 + 规整」，返回语义对齐引擎 `filepath.Abs`。`io.cin` 因此能在
  Windows 上编译（Windows 从 34/41 追平到 35/41）。
- **CI 的 `windows-pe` 作业**: 构建 `cincc` → 四目标产物冒烟 → `go test ./...`
  → 本机执行 PE 的端到端用例。8.1.2 的 PE 后端此前在 CI 上零覆盖。
- **CI 的 `integration` 作业现在构建 `cincc` 并断言可用**: 之前它只构建 c-shared
  原生库，而 `cincc` 是构建产物 —— `--native` / `--emit-object` 这些机器码路径
  的用例在 CI 上全部静默 skip。
- **`SDK/` 落地**: `SDK/python/codecin_sdk.py`（`CodeCin` / `RunResult`，可编译
  执行 CIN 源码、文件或字节码）、可直接运行的示例、Windows / Linux / macOS /
  Android 四份平台加载说明；C/C++/.NET/Java 绑定与 Android JNI 外壳写明路线，
  尚未实现。`tests/test_sdk.py` 对封装做真实执行兜底。
- **新增测试**: `test_packaging_vcs.py`（33 例）、`test_pic_registry_client.py`
  （18 例）、`test_pic_api.py`（31 例）、`test_cincc_args.py`（6 例）、
  `test_cincc_binary_freshness.py`（四目标产物冒烟）。
- **汇编验收样例 `test_asm.asm` 补回**: 它被 `test_aot.py`、`docs/BUILDING.md`
  与 `.gitignore` 的显式放行规则同时引用，但文件根本不在仓库里。

### 修复 (Fixed)

- **CI lint 作业恒红**: `ruff check codecin cpu.py script tests registry` 里的
  `cpu.py` 在仓库根不存在（只有 `codecin/cpu.py`），命令直接 `E902`；改为按
  `[tool.ruff]` 配置 `ruff check .`，并清掉 24 处真实告警。
- **「Go 侧不允许 CLI」门禁与 `cincc` 冲突**: 门禁要求唯一 `package main` 是
  c-shared 入口，而 `cmd/cincc/main.go` 也是 `package main`。改为白名单登记两个
  入口并各自说明理由，另加「cincc 不得注册成用户命令」的断言。
- **本机 `cincc` 过期会给出误导性错误**: 源码已支持四个目标，残留的旧产物却报
  `暂不支持目标 aarch64-darwin`（aarch64-linux 卡 `CALL`），`--native` 看起来
  像后端缺功能。已重建，并由四目标冒烟用例守住。
- **`gofmt` 检查不过**: 15 个 Go 文件存在对齐/注释漂移（CI 的 gofmt 作业本会红）。
- **测试把环境缺失当失败**: 缺 Go / git / C 编译器时 12 个失败里 10 个是环境
  问题。新增 `requires_go` / `requires_git` / `requires_host_cc` /
  `requires_cc(target)` / `requires_linux_cc` 判据。
- **测试会误提交主仓库**: `packaging.vcs` 的用例建在仓库内的 `.pytest_tmp` 下，
  而 `vcs.commit_all` 执行 `git add -A` —— git 向上发现主仓库，把整个仓库暂存并
  提交（真发生过）。用例改用系统临时目录，并在 `conftest.py` 设
  `GIT_CEILING_DIRECTORIES`。
- **`--native` 用例拿 C 编译器当判据**: `test_cincc_*` 走的是机器码路径，却用
  「本机有没有 C 编译器」决定 skip —— 装了 gcc 但没构建 `cincc` 时假失败、没装
  gcc 时假跳过。改为 `needs_cincc`；其中 6 条硬编码 `/tmp` 的用例额外标
  `needs_posix`。
- **`mkn build --native` 的产物名断言过期**: Windows 上默认出 PE，产物是
  `app-0.1.0.exe`。
- **`packaging.vcs.remote_url` 与签名不符**: 声明 `Optional[str]` 却在「没有该
  远端」时抛异常；现在返回 `None`，只有「不是仓库」才抛。
- **`pic_registry.source_digest` 对不存在的目录静默算空树摘要**: 不同包会串味，
  现在直接报 `源码目录不存在`。
- **满负载假失败**: `test_cbackend.py::test_tcp_server_accept_matches_vm` 只给
  15 秒绑定端口窗口，整套用例同时跑 clang/go 构建时会超时；放宽到 45 秒。
- **机器码里字符串必须走 VM 偏移**: `arch_name` 第一版直接返回 `.data` 的绝对
  地址，`println` 打印空串 —— CIN 侧字符串是「VM 偏移」，打印/strlen 会自己再加
  一次 `r15`，绝对地址会被当成偏移又加一遍。常量串现在统一先复制到 VM 堆。
- **`input_str()` 永远返回空串**: `ReadFile` 的第 5 个参数 `lpOverlapped` 落在
  shadow slot `[rsp+0x20]`，不显式清零就是上一次调用的残留，`ReadFile` 以
  `ERROR_INVALID_PARAMETER` 失败并读回 0 字节。
- **`arg(i)` 返回空串或崩掉**: `emitMalloc` 会踩掉 `rcx`（扫描指针），分配完再
  复制就拿了垃圾源地址。
- **`build.sh` / `build.bat` 缺失**: 文档与 `tests/test_packaging.py` 都引用，
  但文件不在仓库里 —— 发布链路实际没有脚本可跑。补回，两者只构建并上传 sdist。
- **`py.typed` 声明了但不存在**（`pyproject.toml` 的 package-data 里列着）。
- **源码树垃圾**: 删除工具探针残留 `codecin/lib/.codec_write_probe.txt`、0 字节的
  `codecin/native/mc/t.txt`、构建产物 `misc/vscode-cin/*.vsix`。
- **根 `cli.py` 的模块清单已过期**（还写着 v5.9.0 删除的 `jit` / `debugger`）。
- **`docs/ISA.md` 落后于 `codecin/isa.py`**（已重新生成，112 条指令）。

### 变更 (Changed)

- **`--native` 程序现在能接收命令行参数**（Windows）：`arg_count()` / `arg(i)`
  不再恒为 0 / 空串。分词是最小实现（空格/制表符 + 双引号成组，不支持 CRT 风格
  的反斜杠转义）。
- **Python 基线统一到 3.9**: `requires-python` 原为 `>=3.8`，但 CI 矩阵从未覆盖
  3.8。声明与矩阵统一，`ruff` 的 `target-version` 同步到 `py39`；PEP 585 的
  `typing.List -> list` 迁移（700+ 处）单独排期，暂在 lint 里显式忽略。
- **`docs/` 归属厘清**: `.gitmodules` 与索引长期不一致（`git submodule status`
  一直为空），已移除该声明并把 `docs/` 整目录写进 `.gitignore`。
- **`docs/roadmap.md` 重写到当前基线**: 原页停在 7.22.10，把已实现的 GUI/音频/
  画布仍列为未完成。同时落定「阶段 2/3 删除清单」的决策：`assembler.py` /
  `disasm.py` / `aot.py` / `cbackend.py` / `nativegen.py` **长期保留**。
- **覆盖率 72% → 80%**: `pic_api.py` 26% → 82%、`pic_registry.py` 22% → 85%、
  `pic_login.py` 27% → 66%、`packaging/vcs.py` 21% → 61%。CI 门槛仍为 70%，
  待 CI 实测后再提到 75%。
- **已知限制**: `SYS 83` / `93–96` / `129–131` 目前只有 `x86_64-windows` 实现；
  两个 Linux 目标与 `aarch64-darwin` 仍缺（`--native` 可用库分别为 35/41 与
  35/41/35/36）。逐功能号矩阵见 `docs/runtime/targets.md`。

---

## [8.1.2] - 2026-11-15


### 发布说明 (Release 8.1.2)

8.1.2 把 `cincc` 的机器码后端真正做成了能用的东西，同时补上语言侧缺了很久的
编译期 `const`。

改动最大的是 Windows 后端。`cincc -target x86_64-windows` 过去只是一个骨架：
只能编码 `MOV`/`ADD`/`SUB`/`OUT`/`HALT` 的直线程序，一碰函数调用、数组或字符串
就报「不支持」，41 个内置标准库一个也编译不过去。这一版把 x86-64 编码器参数化
成「同一套指令编码 + 五个落到操作系统的原语按目标分支」，Windows 后端因此直接
继承了完整的指令集，只额外负责 PE 容器与 `.data` 镜像；同时修掉两处只在
Windows 上暴露的硬伤（Win64 的 32 字节 shadow space 没人负责、PE 节之间留了
RVA 空洞导致映像被判无效）。结果是 41 个内置库里 34 个能直接编译出 PE32+，
函数调用、递归、循环、数组、字符串与全部纯计算 `SYS` 都能跑。

Linux 侧的编码器补上了移位、位运算和按字节读取，`math.cin`、`str.cin`、
`bits.cin`、`set.cin`、`vec.cin` 不再在半路撞「暂不支持指令」。浮点打印从
「截断成整数」改成真实的十进制输出（15 位有效小数、去尾零、`NaN`/`±Inf`），
`sin`/`cos`/`tan`/`pow` 用 x87 指令补齐——此前它们只有引擎能算，机器码路径
根本算不出来。

此外修掉 8.1.0 留下的三处错：`SYS` 越界报错打印的是寄存器编号而不是功能号；
`--native` 拿不到内置标准库目录，`import "math.cin"` 在机器码路径上必然失败；
裸名字 import 在 cincc 里会命中当前目录的同名文件，与默认引擎结论相反。

目标平台从两个变成四个。`aarch64-linux` 与 `aarch64-darwin`（macOS 只做 arm64）
走的是同一份 AArch64 编码器，差别只在两件事：一张系统调用表和一个可执行文件
容器（ELF64 / Mach-O）。macOS 侧额外要做 ad-hoc 代码签名，否则 Apple Silicon
的内核会直接 `Killed: 9`——这跟权限位无关，是硬性要求。三角函数和对数在
AArch64 上没有现成指令可用（x87 那套 `fsin`/`fyl2x` 是 x86 独有），所以在
`mc/aarch64_math.go` 里用象限规约 + Taylor 级数软件实现，与 Go `math` 包的
差在 1~2 ULP。

同时把 Linux x86-64 侧欠的功能号补齐到与 ARM64 同一水位：`SYS 58` 目录列举、
`SYS 83` 绝对路径、`SYS 84` 文件复制，并把 `FILEMOVE`/`DIRREMOVE`/`ISDIR`/
`FILEMTIME` 统一到一份 `stat` 实现上。补齐后两个 Linux 目标的内置库编译结果
完全一致，`io.cin` 终于能在三个目标上编译。这些 x86-64 新代码没有在真实
Linux 上跑过（当前环境起不了 WSL），是逐条反汇编核对出来的。

### 新增 (Added)

**Windows 机器码后端（`cincc -target x86_64-windows`）**

- 从骨架后端升级为完整后端：`mc/x86_64.go` 的编码器按目标参数化
  （`targetLinux` / `targetWindows`），`Encode` 与 `EncodeWin` 共用同一份指令
  编码，`mc/win64.go` 只负责声明 `kernel32` 导入表、构造 `.data` 初值、把三个
  节交给 PE 写出器。此前 Windows 侧需要一份独立的千行编码器才能追平，现在是
  同一份代码的两个出口。
- 函数调用与递归可用：Win64 要求 caller 预留 32 字节 shadow space 且 `rsp`
  16 字节对齐，实现上给每个 `CALL` 目标在函数入口插 `sub rsp, 0x28`、在 `RET`
  前插 `add rsp, 0x28`（标签偏移必须指向序言起点，否则 `CALL` 会跳过它）。
- `kernel32` 导入扩到 8 个函数：`GetStdHandle`、`WriteFile`、`ExitProcess`、
  `VirtualAlloc`、`GetSystemTimeAsFileTime`、`GetTickCount64`、`Sleep`、
  `GetTempPathA`。控制台输出走 `WriteFile`，VM 内存走 `VirtualAlloc`
  （64 MiB，Windows 是实提交，不像 `mmap` 那样惰性分配）。
- 平台相关 `SYS` 分支：`TIME`（`GetSystemTimeAsFileTime` + 换算）、`TIMEMS`
  （`GetTickCount64`）、`SLEEPMS`（`Sleep`）、`TEMPDIR`（`GetTempPathA`）、
  `OSNAME` 返回 `"windows"`。
- PE 布局改为 `ImageBase = 0x200000`、`.text` RVA `0x1000`、`.data` RVA
  `0x202000`。`.data` 的 RVA 由 `dataAddr - peBase` 反推，寄存器组的绝对地址
  `0x402000` 因此恰好落在 `.data` 起点，编码器可以继续用 `mov rax, [abs32]`
  访问虚拟寄存器。
- 未实现的功能号不再静默降级：网络、图形、进程类 `SYS` 直接
  `x86-64 后端暂不支持指令: SYS 145 (Windows 后端暂未实现网络/图形能力)`，
  更不会生成一个跑到一半才崩的可执行文件。

**Windows 文件与目录能力（`SYS 51`–`58`、`66`、`84`–`90`）**

- 15 个文件/目录功能号全部落到 Win32 API：`CreateFileA`、`ReadFile`、
  `WriteFile`、`CloseHandle`、`DeleteFileA`、`CopyFileA`、`MoveFileA`、
  `GetFileAttributesA`、`GetFileSizeEx`、`GetFileTime`、`CreateDirectoryA`、
  `RemoveDirectoryA`、`GetCurrentDirectoryA`、`SetCurrentDirectoryA`、
  `FindFirstFileA`/`FindNextFileA`/`FindClose`（导入表共 20 个 kernel32 函数）。
- `file_read` / `file_write` / `file_append` / `file_exists` / `file_delete` /
  `file_size` / `mkdir` / `dir_list` / `file_copy` / `file_move` /
  `dir_remove` / `is_dir` / `file_mtime` / `cwd` / `chdir` 在机器码路径上可用，
  返回值语义与引擎一致（成功 `0`、失败 `-1`、`file_size` 失败 `-1`、
  `dir_list` 失败空串）。
- `dir_list` 的输出格式对齐引擎：条目之间 `\n` 分隔、末尾不留换行、目录名带
  尾部 `/`、`.` 与 `..` 不计入。
- `file_mtime` 把 `FILETIME`（1601 年起的 100ns）换算成 Unix 秒：
  整除 1e7 再减 11644473600。
- `cincc` 的 `.data` 里新增 `winScratch3` 槽位，存放 `LARGE_INTEGER` /
  `FILETIME` / `WIN32_FIND_DATAA` 这类 API 输出结构。
- 仍未实现的是纯路径运算（`path_join` / `path_basename` / `path_dirname` /
  `path_abs`，`SYS 80`–`83`）与进程/网络/图形：这几项需要精确复刻
  `filepath` 的清洗规则（`a/./b`、`..`、盘符根目录），宁可直接报错也不做出
  一个「差不多」的实现。`io.cin` 因此在 Windows 目标下会停在 `SYS 83`。

**`--native` 在 Windows 上直接出 PE**

- `codecin prog.cin --native` 过去在 Windows 上默认编出 ELF，再靠 WSL 执行
  （没装 WSL 就直接报错）。现在 Windows 宿主默认选 `x86_64-windows`，
  编完直接跑。
- 程序用到 Windows 后端尚未实现的宿主能力（网络/图形）时，自动回退
  `x86_64-linux` + WSL 并给出提示，不会因为默认目标变化而丢掉原本能跑的路径。
- `--build-target` 新增 `windows/amd64` / `windows/x86_64` 映射；
  `mkn build --native --build-target <OS/ARCH>` 同样可用，产物按目标加 `.exe`。
- 修掉两处 `-target` 排序问题：Go 的 flag 解析遇到第一个位置参数就停，
  所以 `-target` 必须排在入口文件之前（旧代码排在后面，等于没传）。

**编译期 `const`**

- 新增 `const int N = 10;` / `const float PI = 3.14;` / `const string NAME = "x";`
  命名常量，支持一条语句声明多个、支持全局与局部位置。常量是纯编译期的，不占
  数据段、不产生指令，因此可直接用作数组维度、`case` 标签与全局初始化器。
- 常量表达式在解析阶段折叠（`const int N = 4 * 4;`），引用其它常量也成立；
  引用变量时报
  `Constant expression uses non-constant name 'x' ...`，同一次报错里提示该
  用 `const int x = ...` 声明，并说明不支持变长数组。
- 对常量赋值报编译错误而不是悄悄写进数据段；常量名与关键字、枚举成员、已有
  常量重名都在解析阶段拦下。

**浮点（机器码后端）**

- `FTOA` 从「截断成整数再打印」升级为真实十进制输出：符号 + 整数部分 + 最多
  15 位小数、去掉尾随零，按位判定 `NaN` / `+Inf` / `-Inf` 并分别输出。
  `0.5` 打印 `0.5`，`1.0/3.0` 打印 `0.333333333333333`，不再变成 `0`。
- `SYS 0/1/3/4/5`（`sqrt`/`pow`/`sin`/`cos`/`tan`）用 SSE2 与 x87 实现，
  机器码路径终于能算浮点数学，与引擎结果对齐到 1e-6。

**x86-64 编码器补齐的指令**

- 移位：`SHL`/`SHR`/`ASR`（`SAR` 语义，算术右移）。
- 位运算：`ANDI`/`ORI`/`XORI`、`MVN`（按位取反）。
- 窄读：`LB`/`LH`/`LW`（`movsx`/`movsxd`，与 VM 的有符号扩展一致），
  `LD`/`SD` 的寄存器间接寻址补上。
- 这些指令此前只在 VM 里有实现，机器码后端一到 `>>`、`>>>=`、`~`、`s[i]`
  就报「暂不支持指令」。

**测试**

- `codecin/native/mc/pe_bisect_test.go`：7 层 PE 后端子测试（`mov` /
  `pushpop` / `callret` / `call_mov_ret` / `push_in_fn` / `call_out` /
  `call_out_halt`），按层定位出事的是函数调用、栈帧还是输出。
- `codecin/native/mc/pe_print_test.go`：`OUT str` + `HALT` 的 IR 用例，断言
  生成的 exe 真的输出 `hi\n`。
- `tests/test_features_native_windows.py`：Windows 后端的端到端用例，覆盖
  PE32+ 头字段、**节之间不留 RVA 空洞**、递归/数组/`const` 维度/浮点/字符串
  综合程序、`os_name`/`time_ms`/`sleep_ms` 的 kernel32 分支、文件与目录
  API 往返（含失败路径）、`dir_list` 与引擎的输出格式一致，以及 `--native`
  在 Windows 上默认选 PE 且 `-target` 排在入口文件之前。
- `tests/test_features_syscall_raw.py`：`syscall()` / `syscall_str()` 的回归
  用例，覆盖运行期功能号分派、实参进 `x0`–`x4` 与功能号进 `x7` 的布置、缺省
  实参补 0、字符串返回值当新堆指针使用、6 实参上限（编译期报错）、未知功能号
  的报错文案，以及 `syscall(159)` 这类高位功能号不被截断。
- `tests/test_features_import_glob.py`：相对 import 的 `*` 通配展开与平台专用
  源码择优用例，覆盖多模块展开、非 `.cin` 文件忽略、`foo_<平台>.cin` 优先于
  `foo.cin`、其它平台文件在通配时被排除并按去掉平台后缀的路径去重、模式无
  匹配时报错，以及无平台变体时回退普通文件。平台一律用 `CIN_TARGET_PLATFORM`
  固定，不依赖宿主机实际平台。
- `tests/test_features_native_import.py`：cincc 侧 import 解析用例（8 例），
  覆盖 `-lib` 参数与 `CODECIN_LIB_DIR` 两条库目录来源、裸名字不命中兄弟文件、
  相对导入缺失的提示、通配无匹配、平台专用文件优先与跨平台排除，并锁定
  `--native` 调用 cincc 时不带 `-lib` 参数（靠环境变量传目录）。
- `codecin/native/compiler/import_test.go`：同一套解析规则的 Go 单测（6 例），
  直接打 `resolveImport`，不依赖编译产物。

**ARM64 机器码后端（`cincc -target aarch64-linux` / `aarch64-darwin`）**

- 新增 AArch64 编码器 `mc/aarch64.go`：MOVZ/MOVK 立即数装载（含 64 位大常量
  的四段拼装）、ADD/SUB 的寄存器与立即数形式、LDR/STR/LDRB/STRB、B/BL/
  B.cond/CBZ/CBNZ 回填、MADD 乘除与取余、逻辑与移位、浮点
  （FADD/FSUB/FMUL/FDIV/FSQRT/FABS/FNEG/FCMP/SCVTF/FCVTZS/FRINTM/FRINTP/
  FRINTA）、FMOV 寄存器与 X↔D 互转。
- 虚拟寄存器组挪到 VM 地址空间的高端保留区（`a64MemSize - 0x200000`）。原先
  放在 VM 偏移 0，与编译器写入的静态数据（也从 0 开始）重叠，`file_write` /
  `file_exists` 这类用例里字符串字面量会被 R0 悄悄写坏。相应地所有 `scr*`
  偏移改成相对 `x19`（寄存器组基址），`a64*` 常量为相对 VM 的偏移。
- 分支回填按指令类分开处理位宽：`B`/`BL` 是 26 位偏移，`B.cond` 与
  `CBZ`/`CBNZ` 只有 19 位。统一按 19 位掩码截断会让超过 ±128 KiB 的 `B`
  落到完全不相干的位置（`loop_array` 的表现就是跳进映像之外）。
- 超越函数用软件实现（`mc/aarch64_math.go`）：AArch64 的浮点单元没有 x87 的
  `fsin`/`fcos`/`fptan`/`fyl2x` 那一套。`sin`/`cos` 先用 `round(x*2/pi)` 求
  象限，把参数规约到 `|r| <= pi/4`，再用 Taylor 级数（sin 到 r¹³、cos 到
  r¹⁴）求值，最后按 `q&1` 在 sin/cos 之间换名、`q&2` 变号；`pow` 的整数指数
  走平方乘快速幂（结果与 `math.Pow` 一致），非整数走
  `exp2(y*log2(x))`（log2 用 atanh 级数、exp2 用 Taylor 级数）。与 Go
  `math` 包的差在 1~2 ULP。
- Linux AArch64 与 Darwin AArch64 各有一张系统调用表：mmap 222/197、
  write 64/4、read 63/3、close 57/6、openat 56 / open 5、newfstatat 79 /
  stat64 338、getdents64 61 / getdirentries64 344、clock_gettime 113 /
  gettimeofday 116、nanosleep 101/240。功能号都在 `x8`，但错误约定不同：
  Linux 把负 errno 放在 `x0`，Darwin 用进位标志——所以 Darwin 侧每次 `svc`
  之后必须立刻紧跟 `b.cs`。
- 目录列举（`SYS 58`）按平台的 dirent 布局取字段：Linux `d_reclen`@16、
  `d_type`@18、`d_name`@19；Darwin `d_type`@20、`d_name`@21 且 `d_namlen`
  占 2 字节。

**macOS (arm64) 后端（`cincc -target aarch64-darwin`）**

- `mc/macho.go`：完整的 64 位 Mach-O 写出器。`MH_EXECUTE` +
  `MH_PIE|MH_NOUNDEFS`、16 KiB 页，四个段 `__PAGEZERO`/`__TEXT`/`__DATA`/
  `__LINKEDIT`，装载命令 `LC_SEGMENT_64`×4 + `LC_MAIN` + `LC_LOAD_DYLINKER`
  + `LC_BUILD_VERSION` + `LC_CODE_SIGNATURE`。
- ad-hoc 代码签名：Apple Silicon 上未签名的可执行文件会被内核直接
  `Killed: 9`。签名是 SuperBlob（`0xFADE0CC0`）+ CodeDirectory
  （`0xFADE0C02`），SHA-256 按 4 KiB 一页哈希，签名区紧贴文件末尾，
  `codeLimit` 与页数自洽。
- `LC_MAIN` 的 `entryoff` 由 `WrapMachO` 回填，装载器是相对 `__TEXT` 段起点
  计算，不是段内偏移也不是虚拟地址。

**Linux x86-64 后端补齐（与 ARM64 对齐）**

- `SYS 58`（DIRLIST）：`open(O_DIRECTORY)` + `getdents64` 循环，输出格式与
  引擎一致（`\n` 分隔、末尾不带换行、`.`/`..` 跳过、目录带尾部 `/`）。输出
  缓冲 64 KiB，写满前主动收尾，不会越界。
- `SYS 83`（PATHABS）：已是绝对路径就复制一份返回，否则拼
  `cwd + "/" + path`（与 ARM64 一致，不做 `filepath.Abs` 那种 `.`/`..` 规整）。
- `SYS 84`（FILECOPY）：读全部到 1 MiB 缓冲再一次写出。
- `SYS 85`/`86`/`87`/`88`（FILEMOVE/DIRREMOVE/ISDIR/FILEMTIME）改为统一走
  `stat` + 栈上 `struct stat`（`st_mode`@24、`st_mtim.tv_sec`@88），失败返回
  值同时规范成 `-1`——旧实现直接回传负 errno（`-2`、`-20`…），与引擎和
  ARM64 后端都不一致。
- 补齐后 `x86_64-linux` 与 `aarch64-linux` 的内置库编译结果完全一致：34 个
  纯计算库全部通过，只有 `ffi`/`gostd`/`gui`/`key`/`net` 因
  `SYS 117/119/129/140/145`（网络、图形、FFI、桌面集成）报错——这几个功能号
  两个 Linux 后端都还没实现。`io.cin` 也终于能在 `x86_64-linux`、
  `aarch64-linux`、`aarch64-darwin` 上编译（此前卡在缺 `SYS 84`）。

**测试**

- `mc/emu_test.go`：一个按位模式匹配的 AArch64 解释器，在本机真实执行 ARM64
  机器码并与 Go 引擎差分（stdout 逐字节 + 退出码）。支持 Linux / Darwin 双
  模式，系统调用号、错误约定、`O_*` 位值都分开。
- `mc/macho_test.go`（文件名不能叫 `*_darwin_test.go`——Go 会按 GOOS 过滤，
  在 Windows 上根本不编译）：Mach-O 结构校验（magic / cputype / filetype /
  ncmds / flags、装载命令总长、段数量、签名区落在文件末尾、SuperBlob 与
  CodeDirectory 的 magic、页数覆盖 `codeLimit`），外加四个用例与引擎逐字节
  比对。
- `mc/aarch64_test.go` 增补 `mathfn` 用例：`pow`/`sin`/`cos`/`tan`/`floor`/
  `ceil`/`round` 与引擎差分。精确可表示的值直接比字符串，非平凡值放大取整后
  只比前 6 位有效数字，避免末位 ULP 差异导致误报。

**Python 侧**

- `--build-target` 支持 `linux/arm64`、`linux/aarch64`、`darwin/arm64`、
  `darwin/aarch64`（`codecin/cli.py`、`codecin/mkn.py`）。
- `cincc -target` 白名单扩到四个目标，各自打印产物类型（`ELF` / `PE32+` /
  `AArch64 ELF` / `Mach-O arm64`）。

### 修复 (Fixed)

- Windows 下调用任何函数都会崩（`0xc0000005`）：原先没有函数序言，而被调函数
  一调 `kernel32` 就往 `[rsp]` 写 shadow space——那里正是 `call` 压入的返回
  地址，于是函数把自己的返回地址写坏。现在由函数入口的 `sub rsp, 0x28` 负责
  让出 shadow space。
- Windows 下 `println` 输出变成 `55\0` 而不是 `55\n`：换行字节最初放在
  `[rsp]`，被 `WriteFile` 前的调用覆盖；改放 `[rsp+0x30]`。
- 改了 `ImageBase` / `.data` RVA 后所有 exe 都无法加载
  （`WinError 193 不是有效的 Win32 应用程序`）：`.text` 与 `.data` 之间留了
  RVA 空洞，加载器判映像无效。现在把 `.text` 的 `VirtualSize` 铺到 `.data`
  起点。

- 寄存器形式 `SYS` 的未知功能号报错改报**运行期**功能号：`syscall(999)` 现在
  输出 `unsupported SYS call id: 999`，旧实现取的是操作数的 `value`（寄存器
  编号 `x7` → `7`）。外层预检查的文案同时与 `execute()` 内的实现对齐。
- 操作数既不是立即数也不是寄存器时，外层预检查不再落进「unsupported SYS call
  id」分支，统一报 `SYS requires an immediate or register call id`。
- `--native` / `mkn build --native` 下裸名字 import 终于能用了：`cmd/cincc`
  过去给 `CompileFile` 传的是空库目录，`import "math.cin"` 直接
  `Import file not found`，41 个内置标准库在机器码路径上全部不可用。现在
  cincc 支持 `-lib <dir>` 参数与 `CODECIN_LIB_DIR` 环境变量，猜不到时按可执行
  文件位置推断（`<pkg>/native/cincc` → `<pkg>/lib`）。
- cincc 的裸名字 import 不再命中当前目录的同名文件：旧实现先查兄弟文件，于是
  同一份源码在 `--native` 下能编译、在默认引擎下报 `Import file not found`。
  现在按文档规则只查内置标准库（`<lib>/<name>` 与 pic 布局
  `<lib>/<pkg>/src/<file>`），两种执行路径解析出同一文件集合。
- cincc 找不到相对导入目标时不再抛裸 OS 错误（`open ...: The system cannot
  find the file specified.`），改为与默认引擎一致的
  `Import file not found: "./nope.cin" (相对引用, 已查找 <绝对路径>)`。
- `codecin` CLI 与 `mkn` 通过 `CODECIN_LIB_DIR` 传递库目录，而不是加 `-lib`
  参数：旧版 cincc 不认识该参数，直接在 `flag provided but not defined` 上
  失败，升级 Python 包就会连带打断 `--native`。

### 新增 (Added)

- `tests/test_features_syscall_raw.py`：`syscall()` / `syscall_str()` 的回归
  用例，覆盖运行期功能号分派、实参进 `x0`–`x4` 与功能号进 `x7` 的布置、缺省
  实参补 0、字符串返回值当新堆指针使用、6 实参上限（编译期报错）、未知功能号
  的报错文案，以及 `syscall(159)` 这类高位功能号不被截断。
- `tests/test_features_import_glob.py`：相对 import 的 `*` 通配展开与平台专用
  源码择优用例，覆盖多模块展开、非 `.cin` 文件忽略、`foo_<平台>.cin` 优先于
  `foo.cin`、其它平台文件在通配时被排除并按去掉平台后缀的路径去重、模式无
  匹配时报错，以及无平台变体时回退普通文件。平台一律用 `CIN_TARGET_PLATFORM`
  固定，不依赖宿主机实际平台。
- `tests/test_features_native_import.py`：cincc 侧 import 解析用例（8 例），
  覆盖 `-lib` 参数与 `CODECIN_LIB_DIR` 两条库目录来源、裸名字不命中兄弟文件、
  相对导入缺失的提示、通配无匹配、平台专用文件优先与跨平台排除，并锁定
  `--native` 调用 cincc 时不带 `-lib` 参数（靠环境变量传目录）。
- `codecin/native/compiler/import_test.go`：同一套解析规则的 Go 单测（6 例），
  直接打 `resolveImport`，不依赖编译产物。

### 变更 (Changed)

- 版本号 8.1.2：`codecin/__init__.py` 的 `__version__`、`codecin/native/engine/`
  下 `version_gen.go` 的 `BuildVersion` 与 41 个内置库的 `pic.toml` 同步
  （由 `script/bump_version.py` 生成）。
- `mc/win64.go` 从「自带一份简化编码器」改为「PE 容器 + `.data` 镜像」，
  代码量从 284 行降到约 120 行，编码逻辑统一在 `mc/x86_64.go`。
- VM 的 `FTOA` 输出缓冲区从静态数据区旁（`dataBase+0x600`）挪到 VM 地址
  `0xF0000`。原位置紧挨 `itoaBuf`，静态字符串一多就会被覆盖；新位置在静态
  数据增长区（`0x410000` 起）与堆起点（`0x100000`）之间的空隙里，任何一方都
  不会踩到。

### 注意

- 仅更新 Python 包时，新的报错文案不会生效——`unsupported SYS call id` 由 Go
  引擎产生，需要重建 `codecin_native`（源码树 `codecin/native/build.ps1` 或
  `build.sh`）。执行本身不受影响，旧库仍可运行 8.1.2 的字节码。
- import 解析、`const`、浮点打印与 Windows 后端的修复都在 cincc 里，同样需要
  重建：`cd codecin/native && go build -o cincc ./cmd/cincc`。旧二进制仍按老
  规则解析（裸名字会命中兄弟文件），不支持 `const`，浮点打印仍是整数截断，且
  不会读 `CODECIN_LIB_DIR`。
- Windows 后端的网络、图形与进程（`exec`）能力仍未实现，`net` / `gui` /
  `key` / `ffi` / `gostd` / `termux` 六个库在 `-target x86_64-windows` 下会
  明确报错。Linux 目标不受影响。
- 机器码后端的浮点打印最多输出 15 位小数再去掉尾随零，引擎用的是 Go 的最短
  往返表示。`sqrt(2.0)` 因此是 `1.414213562373095` 而不是
  `1.4142135623730951`。要逐位一致得在机器码里实现完整的最短十进制转换
  （Ryu/Grisu 那一类），本版没有做。
- ARM64 与 macOS 后端的验证方式是「解释器 + 引擎差分」，不是真机：仓库里的
  AArch64 解释器把机器码的每条指令按位模式解出来真的执行，再和 Go 引擎比
  stdout 与退出码，但没有在 Apple Silicon 或 ARM64 Linux 机器上跑过。macOS
  产物已带 ad-hoc 签名、Mach-O 结构自检通过，首次在真机上运行时若被
  Gatekeeper 拦下，需要 `xattr -d com.apple.quarantine <文件>`。
- `x86_64-linux` 新增的 `SYS 58/83/84/85/86/87/88` 同样没有在真实 Linux 上
  执行过（当前环境无法起 WSL），是靠逐条反汇编核对编码实现的。若发现行为
  不对，优先查这几段的栈/寄存器使用（`mc/x86_64_dirlist.go`、
  `mc/x86_64_fileops.go`）。

---

## [8.1.0] - 2026-11-14

### 发布说明 (Release 8.1.0)

这次把 SYS 从「只能写死在语言内建里」变成源码可直接调度：新增
`syscall(nr, ...)` / `syscall_str(nr, ...)`，按运行期功能号分派宿主能力，
还没封装成内建的系统调用不必等编译器更新。相对 `import` 同时学会两件事——
通配展开与 `_win` / `_linux` / `_macos` / `_android` 平台专用文件择优，一份
源码可以各自带平台实现。此外修掉了 `cincc` 在含 `import` 源码上报错跑偏的
问题。

**新增**
- 通用系统调用 `syscall(nr, a0..a4)`：按运行期 **ISA SYS 号**直接分派宿主
  能力，最多 6 个实参（功能号 + 5 个），返回 `int`；`syscall_str(...)` 是同
  一次调用，但把返回的 `x0` 当字符串（新堆指针）使用。不做平台封装，参数
  适配与平台差异完全交给源码。
- 参数布置：宿主能力只读 `x0`–`x5`，功能号放 `x7` 以免被实参覆盖；实参先
  求值入栈再回填，未给出的补 0。
- 相对 `import` 支持 `*` / `?` / `[` 通配：按路径排序展开、去重，只收
  `.cin`，多文件项目不必逐条维护 import；模式无匹配时报
  `Import pattern matched no .cin file`。
- 平台专用源码 `foo_win.cin` / `foo_linux.cin` / `foo_macos.cin` /
  `foo_android.cin`：导入 `foo.cin` 时优先取当前平台文件，缺失才回退
  `foo.cin`；通配展开时排除其它平台文件，并按去掉平台后缀的路径去重。
- 平台判定可用 `CIN_TARGET_PLATFORM`（`win` / `linux` / `macos` /
  `android`）覆盖，便于交叉构建与测试；Termux 判为 `android` 优先于
  `linux`。

**变更 (Changed)**
- VM 的 `SYS` 指令接受寄存器形式的功能号（此前只认立即数），运行期按寄存器
  值分派，`syscall()` 的动态功能号才得以成立；错误信息统一为
  `SYS requires a call id` 与 `unsupported SYS call id: N`。
- `codecin/cin.py` 与 `codecin/native/compiler` 的 import 解析逻辑对齐，
  同一份源码在默认 Go 引擎与 `cincc` 下解析出相同的文件集合。
- 版本号 8.1.0：`codecin/__init__.py` 的 `__version__` 与
  `codecin/native/engine/version_gen.go` 的 `BuildVersion` 同步。

**修复 (Fixed)**
- 含 `import` 的源码编译失败时，`cincc` 不再回退 `Compile` 而报出与真实原因
  无关的解析错误，改为直接输出 `CompileFile` 的原始错误。

**移除 (Removed)**
- `build_whl.sh` / `build_whl.bat`：跨平台纯 Python wheel 打包脚本，打包流程
  已由 PEP 517 工具链承担。

**注意**
- `syscall` / `syscall_str` 依赖运行期分派，只在默认 Go 引擎可用。
  `--native`（cincc 机器码后端）在编译期直接报错；`--build-backend auto`
  会回退 Go 引擎，`--build-backend c` 报 `SYS 功能号必须是常量`，均不静默
  降级。
- 功能号仍受引擎白名单约束（`id <= 159`），超出报 `unsupported SYS call
  id`，不是任意数字都能调。

---

## [8.0.1] - 2026-11-14

### 发布说明 (Release 8.0.1)

本次补上原生引擎的执行统计签名。程序由 Go 引擎一次性跑完后，之前只回传
`steps`，于是 `--debug` 的热指令、周期分布、内存读写、分支准确率全是占位值。
8.0.1 让引擎把真实计数一并回传，旧库仍可正常工作。

**新增**
- 原生 v2 结果尾部新增可选统计块：头部第 4 字节写入 magic `0xA5`，
  之后依次是 `mem_reads` / `mem_writes` / `branches` / `branch_hits` /
  `branch_total` 五个 `u64` 与 256 槽操作码直方图。该字节在旧布局中是恒 0 的
  padding，旧 Python 解析器读完 `err` 即停止，因此布局**向后兼容**。
- Python 侧 `codecin/native.py` 依据 magic 解析统计尾部，
  `codecin/stats.py` 新增 `Statistics.apply_native_stats()`，用真实直方图生成
  热指令与周期分布；分支用与旧实现一致的 2-bit 饱和计数器统计。
- 引擎侧 `isBranchOpcode` / `noteBranch`：CALL/RET 与各平台条件分支都计入，
  初始计数器为 2（预测跳转）。
- 回归用例：`tests/test_native_stats.py`、Go 侧 `TestExecutionStats`。

**变更 (Changed)**
- `InstructionProfiler.record()` 增加 `count` 参数，可按直方图批量记账。
- `BranchPredictor.get_accuracy()` 在无分支样本时返回 `None`，
  报告显示 `N/A`，不再伪造 `100%`；旧原生库（只回传 `steps`）同样显示
  `N/A`，并提示重建原生库。
- 版本号 8.0.1：`codecin/__init__.py` 的 `__version__` 与
  `codecin/native/engine/version_gen.go` 的 `BuildVersion` 同步。

**注意**
- 统计尾部需要新版 `codecin-native` 动态库。仅更新 Python 包时
  `--debug` 会显示 `N/A`，执行本身不受影响；重建方式为
  `codecin/native/build.ps1`。

## [8.0.0] - 2026-11-14

---

### 发布说明 (Release 8.0.0)

8.0.0 标记编译架构切换完成第一阶段：**CIN → Go 编译器（cincc）→ 目标机器码**，
Python 仅保留 CLI、日志与工程管理。本次同时把版本真源、Go 侧常量与 41 个
内置库 `pic.toml` 统一到 8.0.0。

**新增**
- x86-64 后端（ELF）覆盖：控制台、字符串全套、数组/struct/全局、分支与循环、
  函数与实参、多文件 `import`、`malloc`、时间/随机/休眠、文件与目录、
  TCP 与 UDP（均在 WSL 真跑验证）。
- Windows PE32+ 后端骨架：`cincc -target x86_64-windows`，本机验证
  `return 42` / `CALL+RET` 的退出码；控制台输出暂未稳定，明确报错。
- AArch64 后端骨架（`e_machine=0xB7`），仅结构校验。
- `docs/native-backend.md`（交接文档）与 `docs/roadmap.md`（后续路线图）。

**已知限制（后续目标）**
- 未移除自带指令集：`.asm` / BIN / UCBC / `.crom` / VM / 内部 opcode IR 仍在。
- PE 控制台输出、AArch64 真实运行、GUI / 音频 / 画布 / HTTP / DNS 未完成。
- `--native` 与 `mkn build --native` 均依赖 Go 工具链现编 `cincc`。

### 文档 (Docs)

- 新增 Windows PE 后端（部分可用）：`cincc -target x86_64-windows` 产出
  PE32+ 可执行文件，本机实测 `return 42` 的程序运行后退出码为 **42**，
  `CALL/RET` 组合退出码为 **7**。
  当前支持 `MOV/ADD/SUB/CALL/RET/PUSH/POP/SYS 137/HALT`；
  **控制台输出仍不可用**：已把 `strlen` 改为 `repne scasb` 后，PE 程序能真实
  打印（`print("hi")` 输出 `hi`），但随后进程以 0xC0000005 退出——
  已排除 IAT/句柄/缓冲区/`scasb` 本身，怀疑与 `CALL/RET` 后的栈对齐或
  退出路径有关；`OUT`/`SYS 24` 仍保持明确报错，不产出会崩的二进制。
- **A-29（目录与元信息）**：新增 `SYS 86`（DIRREMOVE，`rmdir`）、
  `SYS 85`（FILEMOVE，`rename`）、`SYS 87`（ISDIR，`stat` + `S_IFMT` 判断）、
  `SYS 88`（FILEMTIME，`stat.st_mtim`）。WSL 实测：建目录 → `is_dir=1` →
  写文件并 `file_move` → 存在=1、`mtime>0` → 删文件删目录 → `is_dir=0`。
- **A-28（文件追加）**：新增 `SYS 53`（FILEAPPEND，`open(O_WRONLY|O_CREAT|
  O_APPEND)` → `write` → `close`）。WSL 实测：写入 `a`、追加 `bc` 后读回
  `abc`，已加入回归用例。
  已定位并修复的 PE 问题：`.rdata` 缺 `MEM_WRITE`、导入表清单与代码不一致、
  `HALT` 提前返回导致 `CALL` 跳 0、`PUSH/POP` 地址寄存器被覆盖。
- 新增 `docs/roadmap.md`：7.23.0（PE 直出 / AArch64 可运行 / 剩余 syscall）、
  7.24.0（移除自带指令集，BREAKING）、8.0.0（编译器统一到 Go，删除 Python
  编译器）、8.x（GUI/音频/画布/更多平台）的分阶段目标、完成定义（DoD）、
  决策点与验收原则。

---

## [7.22.10] - 2026-11-07

### 发布说明 (Release 7.22.10)

本次为**收尾发布**：把 Code CIN 的编译主线锁定为「CIN → Go 编译器 →
目标机器码（不经 C、不经字节码）」，Python 只保留 CLI 与日志。

**亮点**
- `.sdgcc` 成为默认产物，兼容读取旧 BIN v3，`cvm` 默认多文件（读 `mkn.toml`）。
- `cincc`（Go）直出 x86-64 ELF，已在 WSL 实测覆盖：控制台、字符串全套、
  数组/struct/全局、分支与循环、函数与实参、多文件 `import`、`malloc`、
  时间/随机/休眠、文件与目录、`cwd/chdir/os_name/temp_dir`、**TCP 与 UDP**。
- Python 侧 `codecin --native`、`mkn build --native` 均改为调用 `cincc`。
- 全部测试：Python `91 passed`，`go test ./mc` 通过，`go vet` 干净。

**已知限制（后续目标）**
- 未移除自带指令集：`.asm` / BIN / UCBC / `.crom` / VM / 内部 opcode IR 仍在。
- Windows PE 直出未实现；AArch64 仅骨架（只做结构校验）。
- GUI / 音频 / 画布运行时未实现；HTTP / DNS 未实现。
- 收尾发布不改变上述范围，后续按新目标继续。


### 变更 (Changed)

- **版本号统一为 7.22.10**：`codecin/__init__.py` 的 `__version__` 与
  `codecin/native/engine/version_gen.go` 的 `BuildVersion` 同步（此前
  Python 侧仍是 7.0.0，导致 `test_version` 反复失败）。
- **A-10（函数与分支打通）**：x86-64 后端把 `PUSH/POP` 改到 **VM 栈**
  （`R32` 相对），`CALL` 在 VM 栈压返回槽、`RET` 弹出，使 CIN 的实参
  传递与帧偏移对齐；新增 `CMP reg,reg` 与条件分支 `B label, cond`
  （`EQ/NE/LT/LE/GT/GE`，基于 ZF/LF 标志字节）。
  WSL 实测：`add(2,3)` 输出 `5`；`if (x>3) ... else ...` 输出 `big`。
- **A-11（内存分配与 struct）**：新增 `SYS 20`（MALLOC，bump allocator，
  堆顶存于 `dataBase+0x480`）、`SYS 16`（STRLEN）；`struct` 字段读写因此
  可用。WSL 实测：`p.x=3; p.y=4; println(p.x+p.y)` 输出 `7`；
  `hello`/字符串变量/整数输出均回归通过。
  字符串拼接 `SYS 25` 曾尝试实现，但因**静态字符串在 ELF 数据段、堆字符串
  在 mmap 区**（两套地址空间）而输出为空，已**回退为明确报错**
  `SYS 25 (STRCONCAT)`，待把静态数据统一搬进 VM 内存后再启用。
- **A-12（地址空间统一，拼接打通）**：入口处把 `DataWrites` 搬进 VM 内存
  （`rsi`=ELF 数据段, `rdi`=r15+addr——上一轮方向写反导致字符串被清零），
  `PRINT_STR`/`OUT`/`ITOA` 全部改用 `r15 + addr`，并启用 `SYS 25`
  （STRCONCAT）。WSL 实测：`"ab" + "cd"` → `abcd`；`hello`/字符串变量/
  整数/struct 全部回归通过，并新增对应回归用例。
- **A-13（字符串函数）**：新增 `SYS 17`（STRCMP，逐字节比较返回符号差）
  与 `SYS 28`（SUBSTR，`R0=str,R1=start,R2=len`，malloc 后 `rep movsb` 复制
  并补 NUL）。WSL 实测：`substr("hello world",6,5)` → `world`；
  `strcmp("a","b")` → `-1`。
- **A-14（多文件打通）**：`cincc` 改用 `compiler.CompileFile`（失败再退回
  单文件 `Compile`），因此 `import "./util.cin"` 的闭包会被展开进同一编译
  单元。WSL 实测：`import` + `double_it(21)` → `42`；此前被 skip 的
  多文件用例已启用并通过（`16 passed`，无 skip）。
- **A-15（大小写转换）**：新增 `SYS 30`（TOUPPER）/`SYS 31`（TOLOWER），
  共享 `emitCaseConv`（strlen → malloc → 逐字节按区间 ±0x20 → 补 NUL）。
  WSL 实测：`upper("ab cd")` → `AB CD`，`lower("XY Z")` → `xy z`。
- **A-16（数值/布尔转换）**：新增 `SYS 35`（ATOI，支持负号与十进制累加）
  与 `SYS 26`（BOOLSTR，`malloc` 后写入 `true`/`false`）。WSL 实测：
  `atoi("123")+1` → `124`，`atoi("-45")` → `-45`，`println(true)` → `true`。
- **A-17（子串查找）**：新增 `SYS 29`（INDEXOF，双指针嵌套循环，
  找到返回下标、否则 `-1`，空子串返回 0）。WSL 实测：
  `indexof("hello world","world")` → `6`，`indexof("hello","zz")` → `-1`。
- **A-18（时间与随机）**：新增 `SYS 15`（TIME，`time(201)` 系统调用）、
  `SYS 13/14`（RAND/SRAND，xorshift64 状态存 `dataBase+0x488`，输出取
  低 31 位非负）。WSL 实测：同种子两次 `rand()` 结果一致，`time() > 0`
  为 `true`。
- **A-19（空白裁剪）**：新增 `SYS 36/37/38`（TRIM/LTRIM/RTRIM），
  左右指针收缩 + `malloc` 复制。修掉一个真实缺陷：`emitMalloc` 会破坏
  `rcx`，导致复制长度丢失、裁剪无效——改为先把长度存到 `R9` 再重载。
  WSL 实测：`"[  x  ]"` → `[x]`、`[y  ]`、`[  z]`。
- **A-20（AArch64 起点）**：新增 `codecin/native/mc/aarch64.go`：
  AArch64 指令编码（`movz/movk/ldr/str/add/sub/mov/svc`）与 `AArch64 ELF64`
  写出（`e_machine=0xB7`），`cincc -target aarch64-linux` 已接线。
  当前覆盖 `MOV/ADD/SUB/OUT(str)/HALT`；**只能做结构校验**——WSL 无
  `qemu-aarch64` 且 `sudo` 需密码无法安装，尚未真实执行验证；`CALL/RET`
  等更完整覆盖待后续补齐。
- **A-21（文件 I/O）**：新增 `SYS 52`（FILEWRITE：`open(O_CREAT|TRUNC)` →
  `write` → `close`）与 `SYS 51`（FILEREAD：分配 64 KiB 缓冲 → `open` →
  `read` → 补 NUL → `close`）。WSL 实测：写入 `t.txt` 再读回 → `hello`。
- **A-22（文件元信息）**：新增 `SYS 54`（FILEEXISTS，`access(F_OK)`）、
  `SYS 56`（FILESIZE，`open`+`lseek(SEEK_END)`+`close`）、`SYS 55`
  （FILEDELETE，`unlink`）、`SYS 57`（MKDIR，`mkdir(0755)`）。
  WSL 实测：写文件 → `exists=1`、`size=3` → 删除 → `exists=0`。
- **A-23（TCP 网络）**：新增 `SYS 147`（TCPDIAL，点分 IPv4 解析 + `socket`/
  `connect`）、`SYS 148`（TCPSEND，`write`）、`SYS 149`（TCPRECV，`read`）、
  `SYS 150`（TCPCLOSE）。WSL 实测：本地 echo 服务器（Python）收到 `ping`
  回 `PING`，CIN 侧打印 `n=4`、`buf[0]=1196312912`（即 `PING` 的小端整数），
  已固化为回归用例。
- **A-24（时间/目录系统调用）**：新增 `SYS 91`（TIMEMS，`clock_gettime` +
  毫秒换算）、`SYS 92`（SLEEPMS，`nanosleep`）、`SYS 66`（CWD，`getcwd`）、
  `SYS 90`（CHDIR，`chdir`）。修掉两处把 `mov rdi,r15` 误写成
  `mov rsi,r15` 的缺陷（cwd/chdir 因此拿到野指针）。WSL 实测：
  `sleep_ms(120)` 后时间差 `>= 100` 为 true，`chdir("/tmp")` 后
  `cwd() == "/tmp"` 为 true。
- **A-25（UDP：部分完成，已停用）**：实现 `SYS 153/154/155/156`
  （udp_open/sendto/recvfrom/close）。修掉一处 `mov r8,r15` 误写成
  `mov rdi,r15` 的错误后，`udp_sendto` 已能返回 4（发送成功）；但与本地
  UDP echo 服务器的**往返**在测试中超时未返回，未能稳定验证，
  因此已把这四个 syscall **统一改为明确报错**
  （`SYS 153 (UDP 未验证)`），避免产出会阻塞的二进制。
  **补充定位（第二轮尝试）**：加了服务器端日志后确认——客户端 `sendto`
  返回 4，但服务器**从未收到数据报**，说明 sockaddr 的目标地址/端口组装
  有误（family/port/IP 写入位置或字节序），而不是接收端问题；因 WSL 内
  无 `strace/gdb`，无法继续逐指令核对，保持停用状态。
- **A-26（UDP 修复并打通）**：**根因找到**——UDP 的 IPv4 解析循环累加器是
  `eax`，但初始化时清零的是 `r8d`（`xor r8d,r8d`），导致 `sin_addr`
  由残值算出错误地址，数据报被发往别处（`sendto` 仍返回 4）。
  改为 `xor eax,eax` 后 WSL 实测：`sent=4`、`n=4`、`buf[0]=1196312912`
  （`PING` 小端整数），UDP 往返成功并加入回归用例。
- **A-27（系统信息）**：新增 `SYS 63`（OSNAME → `linux`）与 `SYS 89`
  （TEMPDIR → `/tmp`），均由 `malloc` 写入常量串。WSL 实测输出
  `linux` / `/tmp`。全量回归：Python `90 passed`（nativegen/cli/mkn/
  version/sdgcc）+ `go test ./mc`。

- **编译后端迁移到 Go 直出机器码（阶段 A-1）**：新增 `codecin/native/mc`
  （IR → x86-64 指令编码 + ELF64 写出）与 `codecin/native/cmd/cincc`
  （`cincc -o out prog.cin`）。产物**不经过 C 编译器、不经过 UCBC 字节码**，
  Python 不参与编译；已验证 Go 生成的 ELF 在 WSL 中真实执行
  （`MOV R0,42; HALT` → 进程退出码 42）。当前覆盖 `MOV/ADD/SUB/HALT`，
  其余指令返回明确的 `x86-64 后端暂不支持指令: X`，下一步补
  `CMP/JMP/Jcc/CALL/RET` 与 `SYS`。
- **A-3（打通）**：x86-64 后端新增 `CALL/RET/PUSH/POP`、`MOV reg,reg`、
  `SYS 24`（PRINT_STR，运行时 `strlen` + `write`）、`OUT` 换行与 `SYS 137`。
  修掉一个关键缺陷：`Encode` 在首个 `HALT` 处提前返回，导致 `HALT` 之后的
  函数体根本没被编码（`CALL main` 跳到偏移 0 造成段错误）。
  **端到端验证**：`cincc` 把真实 `hello.cin`（16 条 IR）编译为 66 KB
  x86-64 ELF，在 WSL 中输出 `hi`、退出码 0 —— 全程无 C、无 UCBC、无 Python。
- **A-4（已修复）**：`SYS 22`（ITOA）内联机器码可用——根因是三个
  `jns/jnz/jz` 的 fixup **位置记录在操作码之前**，回填时把 `0F 89/85/84`
  覆写成了位移字节（`eb ff ff ff`），导致跳进指令中间。修正后 WSL 实测：
  `println(42)` 输出 `42` 且退出码 0；`println("hi")` 回归通过。
  负数输出仍被 `SUB reg,reg` 形式挡住（下一步补）。
- **A-5（局部变量打通）**：x86-64 后端补齐 `ADD/SUB/AND/OR/XOR` 的 reg,reg
  形式、三操作数 `ADDI`、`LD/SD`（mem 基址+偏移），并实现 **VM 内存模型**：
  程序入口 `mmap` 1 GiB 匿名内存（基址存 `r15`），初始化 `R32 = memSize-8`，
  `SYS 137` 真实执行 `R32 -= n; R0 = R32`。WSL 实测：
  `int x = -7; println(x)` 输出 `-7`、退出码 0；`println("hi")` 回归通过。
  `MUL` 等仍未实现（明确报错）。
- **A-7（Python 只剩 CLI）**：`codecin --native` / `--native-out` 改为直接
  `subprocess` 调用 Go 编译器 `cincc`（默认找 `codecin/native/cincc[.exe]`，
  可用 `CODECIN_CINCC` 覆盖），Python 不再参与编译；Windows 上运行 Linux
  ELF 产物会自动经 WSL。实测 `codecin hello.cin --native` 输出 `hi`，
  `int a=7 b=3 println(a*b+a%b)` 输出 `22`。
  同时把 `tests/test_nativegen.py` 的 CLI 用例改为针对 `cincc`（旧
  Python 后端 `nativegen.py` 进入退役状态，其部分用例随本次替换删除）。
- **A-8（mkn 切换）**：`mkn build --native` 同样改为调用 `cincc`
  （`_cincc_path()` + `subprocess`），不再经过 `nativegen`。实测
  `mkn build --native` 产出 `target/app-0.1.0`，在 WSL 中运行输出 `42`。
- **A-9（收尾）**：`nativegen.py` 标记为 LEGACY（CLI/mkn 均已不再调用）；
  最终回归：Python `76 passed, 1 skipped`，`go test ./mc` 通过，
  `go vet` 干净。
- **A-6（算术打通）**：x86-64 后端新增 `MUL`（imul）、`DIV/MOD`（cqo+idiv）、
  浮点转换与运算 `SYS 12/11`（cvtsi2sd / cvttsd2si）与 `SYS 6/7/8/9`
  （ssse `addsd/subsd/mulsd/divsd`）、`SYS 23`（FTOA，整数场景截断后
  复用 ITOA）。WSL 实测：`7*3`、`7/3`、`7%3` 分别输出 `21 / 2 / 1`，
  退出码 0。

- **移除自带指令集（进行中，阶段 0 已落地）**：目标是取消 UCPU 指令集作为
  唯一执行层，让每个设备直接运行本机指令。本阶段新增
  `codecin/nativegen.py`：CIN 源码 → **AST → C** 直接生成，完全不产生
  UCPU 操作码、BIN/UCBC 字节码或 `.sdgcc` 容器，再由本机/交叉 C 编译器
  产出设备本机机器码。
  - 已覆盖语言子集：`int` 局部变量/参数/返回值、`+ - * / %`、比较、
    `while`/`block`/赋值/`return`、`print`/`println`（整数）；超出子集抛
    `NativeGenError`，不静默降级。
  - 新增目标：`arm-linux`（arm32，ELF e_machine 0x28）与
    `riscv64-linux`（0xF3），与既有 `x86_64-linux`(0x3E)、
    `aarch64-linux`(0xB7) 一起构成"各设备本机 ELF"的编译链路
    （`zig cc -target` 或目标 GCC）。
  - 验收：`tests/test_nativegen.py`（源码→C 无 ISA 痕迹、越界构造报错、
    本机运行输出 15、四个目标 ELF 头校验）全部通过。
  - **阶段 1（部分）**：新增 CLI 入口 `codecin <src> --native`（直接编译为
    设备本机可执行文件并运行）与 `--native-out OUT`（只构建）；
    `--build-target linux/amd64|linux/arm64|linux/arm|linux/riscv64`
    可交叉产出对应 ELF。超出语言子集时以 `Native Build Error` 面板报错、
    退出码 1，不会静默回退到指令集。
  - **阶段 1（续）**：`mkn build --native` 同样走 AST→C，产物为
    `target/<name>-<version>[.exe]`，项目级构建不再产生指令流/字节码。
  - **阶段 4（部分）**：直接原生后端补齐 `if/else`、`bool`（按
    `true`/`false` 输出）与字符串字面量的 `print/println`；字符串出现在
    表达式位置（如 `int x = "s"`）会明确报错。
  - **阶段 4（续）**：新增定长数组（`int a[N]`、下标读写）、`for`
    （含 init/cond/step）与 `break`/`continue`；数组长度须为整数字面量。
  - **阶段 4（续）**：新增 `float`（C `double`）：变量/参数/返回值/算术与
    `%g` 输出，`println(area(1.5))` 会按函数返回类型选择浮点打印。
  - **阶段 4（续）**：新增 `string` 变量/参数/返回值（C `const char *`），
    支持字面量赋值与 `print/println`；字符串字面量赋给非 string 变量会报错。
  - **阶段 4（续）**：新增字符串拼接 `+`（64 KiB 静态 arena，超出返回空串），
    `println(a + "-" + b)` 与字面量/变量混合拼接均可。
  - **阶段 4（续）**：新增逻辑运算 `&&`/`||`/`!` 与 `bool` 字面量，以及字符串
    `==`/`!=`（`strcmp`）；字符串其它比较运算符明确报错。
  - **阶段 4（续）**：新增 `struct`（标量字段）：`typedef` 生成、零初始化、
    字段读写（`p.x`）与字段类型感知的打印分派；嵌套 struct 成员暂不支持。
  - **阶段 4（续）**：`struct` 现在可作为函数参数按值传递（`cin_X` 类型）。
  - **阶段 4（续）**：`struct` 可作为返回值（`P q = mk()`），并修掉无初值
    struct 声明被错误清零赋值（`p = 0`）的问题。
  - **阶段 4（续）**：支持多文件 —— `import "./x.cin"` 闭包会被解析并合并为
    同一编译单元（struct/函数去重检查），函数原型统一前置以消除 C 的前向
    引用问题；`codecin --native` 与 `mkn build --native` 均已使用该路径。
  - **阶段 4（续）**：支持全局变量（`int`/`float`/`string`/数组/struct），
    声明与初始化分离到 `__cin_init_globals()`，并修掉函数内赋值同名变量
    会误建局部变量、遮蔽全局的问题。
  - **阶段 4（续）**：新增位运算 `& | ^ << >>` 与内建 `strlen/abs/indexof/
    atoi/idiv/min/max`；用标准库 41 个文件做探针，可通过数由 3 提升到 6
    （其余阻塞在 `int[]` 参数、字符串内建 `upper/substr` 等）。
  - **阶段 4（续）**：支持 `int[]` 形参（C `int64_t *`，数组实参自动退化），
    标准库探针通过数 6 → 12；`int[][]` 仍明确报错。
  - **阶段 4（续）**：新增字符串内建 `substr/upper/lower/int_to_str/strcmp/
    trim`（复用 64 KiB arena），标准库探针通过数 12 → **24**。
  - **阶段 4（续）**：新增数学/系统内建 `pow/floor/ceil/round/sin/cos/tan/
    fabs/time/rand/srand`、`~` 取反；数组元素类型扩展到 `float`/`string`/
    `bool`，`float[]`/`string[]` 形参与下标打印分派修正；标准库探针通过数
    24 → **32**（剩余 9 个依赖宿主内建或 struct 数组字段）。

### 修复 (Fixed)

- **内置标准库 pic 清单版本漂移**：`codecin/lib/*/pic.toml` 的 `version`
  一直停在 6.4.2，而唯一真源已升到 7.22.10，导致 `pypi-packages.yml` 与
  `ci.yml` 的 `python script/sync_stdlib_packages.py --check` 全线路失败。
  现已按真源重新生成全部 41 个清单，并让 `script/bump_version.py` 在提升
  版本时自动重写它们，避免下次发布再次漂移。
- **Windows 构建日志编码**：Windows runner 的 ANSI 代码页是 cp1252，
  Python 输出被重定向到 Actions 日志时打印中文会抛 `UnicodeEncodeError`。
  `pypi-packages.yml` 现全局设置 `PYTHONUTF8=1`，`sync_stdlib_packages.py`
  自身也强制 UTF-8 输出，本地与 CI 行为一致。
- **发布工作流幂等化**：PyPI / TestPyPI 改为逐个文件上传，已存在的文件用
  `--skip-existing` 跳过，单个文件失败不中断其余文件；版本与最新 Release
  一致时，把含预编译原生库的平台 wheel 逐个追加为 Release 资产，不覆盖同名
  资产，单个失败只告警。

### 待办 (Roadmap)

- 阶段 1（续）：让 `cvm`/`mkn` 也接受 `--native`，并评估把直接原生后端
  设为默认；指令集降级为兼容输入。
- 阶段 2：删除对外 ISA（`.asm` 汇编器/反汇编器、BIN/UCBC、`.crom`），
  AOT 的 Go 后端（`native`/`vm`）下线。
- 阶段 3：删除内部 opcode IR，`cin.py` 的代码生成直接产出 C（当前
  `cin.py` 仍有 186 处 `Opcode` 引用）。
- 阶段 4：补齐直接原生后端的语言覆盖面（struct/数组/字符串/浮点/指针/
  `if`/函数指针/标准库），并让 GUI/音频等运行时在这条新链路上对齐。

---

## [7.0.0] - 2026-11-01

一次以「编译产物格式统一 + AOT 去 Go 化」为主题的大版本：默认产物从 `.bin`
切换为可自描述的 `.sdgcc`（内部 `CODE` 段仍与 BIN v3 逐字节一致），`cvm`
改为读取 `mkn.toml` 驱动多文件编译，AOT 新增纯 C 后端（GCC/Clang/Zig），
不再依赖 Go 工具链即可产出 Windows PE 与 Linux ELF（x86-64 / AArch64）。

### 新增 (Added)

- **`.sdgcc` 编译产物容器**（`codecin/sdgcc.py`）：28 字节头 + 24 字节/段的
  定长段表，`CODE` 段逐字节保存 BIN v3，另附 `META`（TOML）、`SYMS`（标签）、
  `SRCS`（源码清单）。`CODE` 与旧 `.bin` 完全同构，旧读取器可直接消费。
- **单文件 / 多文件模式**：容器内记录 `mode` 与源码清单；`cvm build` 对 mkn
  项目默认**多文件**（入口 + `import` 闭包），`--single` 切换单文件模式。
- `cvm` 模块（CVM format 2）改为 `code/program.sdgcc` 成员，仍可读取旧
  `code/program.bin`（format 1）；`cvm build` 接受 `.sdgcc` / `.bin` 混合输入，
  旧 `.bin` 输入会被原样封装。
- **AOT 工具链层**（`codecin/toolchain.py`）：为去除 Go 依赖后的 C 后端提供
  编译器发现与交叉编译支持——三个目标（`x86_64-windows` / `x86_64-linux` /
  `aarch64-linux`）、`CODECIN_CC_<TARGET>` 覆盖、自带工具链目录、
  `-dumpmachine` 目标校验，以及 `python -m codecin.toolchain install` 从镜像
  下载/校验/解包（含路径穿越防护）。
- **AOT C 后端**（`codecin/cbackend.py`）：把 UCBC 指令逐条展开成 C（寄存器
  数组 + 显式 NZCV + 扁平内存 + 栈/call-ret），由 GCC/Clang 生成机器码；
  不再经过 Go。已覆盖整数运算、比较跳转、`B`/`CBZ` 条件分支、内存读写、
  `PUSH/POP/CALL/RET`、`OUT` 与核心 syscall（ALLOCFRAME/TIME/RAND/MALLOC/
  ITOA/FTOA/PRINT_STR/ABORT 等），未实现指令在运行期以明确信息退出（码 1）。
  与 VM 对同一 CIN 程序的输出已做逐字节比对。
- **C 后端 syscall 覆盖 0-38**：浮点数学（`sqrt/pow/sin/cos/tan/FADD…/FCMP/
  FTOI/ITOF`）、整数/字符串（`abs/strlen/strcmp/strcpy/strcat/malloc/itoa/
  ftoa/str_concat/bool_str/substr/indexof/upper/lower/trim/ltrim/rtrim/atoi`）
  与 `floor/ceil/round`、`time/rand/srand`、`abort`，全部按 VM 语义实现
  （含 `malloc` 16 字节对齐、`itoa` 有符号、`strcmp` 字节差、`substr` 越界裁剪）。
- **C 后端文件 I/O（SYS 51-57）**：`file_read/file_write/file_append/
  file_exists/file_delete/file_size/mkdir`，返回值与 VM 对齐（失败 -1、
  `file_read` 失败返回空串、`mkdir` 递归建目录），并与 VM 做了同一程序
  的输出对拍。
- **C 后端系统层（SYS 58/61-67）**：`dirlist`（有序、目录带 `/`）、
  `getenv/setenv`、`osname/hostname/username/cwd/homedir`；Windows 的
  `username` 与 Go `user.Current()` 对齐为 `DOMAIN\user`。
- **C 后端网络（SYS 147-150/157）**：`tcp_dial/tcp_send/tcp_recv/tcp_close`
  与 `dns_lookup`，Windows 走 Winsock（`-lws2_32`）、POSIX 走 BSD socket；
  与 VM 在本地 echo 服务器上做了同程序对拍（收发字节数、退出码一致）。
- **C 后端 HTTP（SYS 97/98/145/146）**：`http_get`/`http_post`/`http_req` 与
  `http_code`；URL 解析（host/port/path）、`Connection: close` 读尽响应、
  8 MiB 上限、状态码记录，GET 与 POST 均与 VM 在本地 HTTP 服务上对拍。
- **C 后端 TCP 服务端（SYS 151/152）**：`tcp_listen/tcp_accept`，与
  `tcp_recv/tcp_send/tcp_close` 组合可让 AOT 产物直接对外提供 TCP 服务；
  已用 Python 客户端对 VM 与 AOT 两个版本做同一协议对拍。
- **C 后端 UDP（SYS 153-156）**：`udp_open/udp_sendto/udp_recvfrom/
  udp_close`（可选 `ip:port` 回填），与 VM 在本地 UDP echo 对端上完成
  收发字节数对拍。
- **C 后端 Base64（SYS 101/102）**：`base64_encode/base64_decode`
  （标准字母表、`=` 填充、解码忽略空白与非法字符），与 VM 对拍一致。
- **C 后端 SHA-256（SYS 100）**：`sha256` 返回小写十六进制摘要（自实现
  压缩函数，无第三方依赖），`"abc"` 与空串摘要均与 VM 一致。
- **C 后端画布（SYS 43-46/48/49）**：`canvas/set_color/fill_rect/
  fill_circle/draw_line/save_png`，白底 RGBA8、坐标裁剪、Bresenham 直线，
  PNG 用 zlib stored 块 + CRC32 手写输出；用例解码像素后校验红块/蓝圆/
  绿线与白底，并与 VM 产物尺寸对齐。
- **C 后端 `download`（SYS 99）**：GET → 仅 2xx 落盘（非 2xx 或网络错误
  返回 -1），与 VM 的 0/-1 语义一致，并有用例校验落盘内容。
- **C 后端 `show_canvas`（SYS 50）**：无窗口环境下明确返回 `-1`（不静默成功、
  也不崩溃），画布内容仍可 `save_png` 落盘。
- **C 后端路径/环境补充（SYS 87/89/90）**：`is_dir`、`temp_dir`、`chdir`
  （Windows 走 `_chdir`），与 VM 输出对拍一致。
- **C 后端 `dir_remove`（SYS 86）**：递归删除（`rm -rf` 语义），与 VM 对拍
  一致，用例额外断言目录确实不存在。
- **C 后端 `file_copy`/`file_move`/`file_mtime`（SYS 84/85/88）**：复制、
  重命名（跨盘回退为复制+删除）、mtime（unix 秒，失败 -1），与 VM 对拍一致。
- **C 后端 `path_join`/`path_basename`/`path_dirname`（SYS 80-82）**：
  按平台分隔符归一化（Windows `\`，POSIX `/`）、折叠重复分隔符，与
  `filepath.Join/Base/Dir` 输出一致。
- **C 后端 `path_abs`（SYS 83）**：Windows 用 `_fullpath`、POSIX 用
  `realpath`（失败回退 `getcwd + 拼接`），输出与 `filepath.Abs` 一致。
- **C 后端不支持项提示更精确**：`supports()` 报错从「未实现的 SYS 47」升级为
  「未实现的 SYS 47 (CANVASTEXT)」，`auto` 回退/`c` 报错时可直接看出缺什么。
  对应端到端用例改为用 `draw_text` 触发，验证报错含 syscall 名。
- **C 后端时间/平台信息（SYS 91-94）**：`time_ms`（单调时钟）、
  `sleep_ms`（上限 600s）、`cpu_count`、`arch_name`（amd64/arm64/x86），
  与 VM 语义一致，并有用例验证计时单调与休眠生效。
- **C 后端 `mem_info`/`is_android`（SYS 95/96）**：`mem_info` 输出
  `{"total_kb":N,"free_kb":M}`（Windows `GlobalMemoryStatusEx`、Linux 解析
  `/proc/meminfo`）；`is_android` 以 `/system/build.prop` 判定。
- **C 后端交叉编译打通（Zig 兜底）**：`toolchain.find_zig()` 自动发现
  `~/.codecin/zig/**/zig` 或 `CODECIN_ZIG`，在缺少目标 GCC 时改用
  `zig cc -target <triple>`（自带 libc，无需 sysroot）。已实测同一份指令流
  交叉编译为 `x86_64-linux`（ELF e_machine 0x3E）与 `aarch64-linux`
  （0xB7），并加入自动跳过式用例 `test_cross_compile_elf_targets`。
- **测试稳定性**：网络用例改用 `ThreadingTCPServer` + `daemon_threads`
  并在 `finally` 里 `server_close()`；TCP 服务端用例改为按需重新分配端口
  重试；`tcp_echo` 的对端在 accept 超时后直接退出。`tests/test_cbackend.py`
  全量从偶发挂起恢复到 ~78s 稳定通过。

### 变更 (Changed)

- **AOT 默认走 C 后端**：`--build-backend auto` 在指令流可被 C 后端完整翻译时
  使用「C → GCC/Clang」管线（不再经过 Go），遇到未覆盖的指令/syscall 才回退
  旧的 Go 后端；新增 `--build-backend c` 可强制 C 后端（不支持时直接报出
  具体指令/SYS 号，不静默换后端）。`--build-target windows/amd64`、
  `linux/amd64`、`linux/arm64` 映射到 `x86_64-windows` / `x86_64-linux` /
  `aarch64-linux`；AOT 输入新增 `.sdgcc`。
- `mkn build` / `codecin --compile-only` 默认产物由 `.bin` 改为 `.sdgcc`；
  显式 `-o *.bin` 仍产出旧格式，`.bin` 作为**兼容输入**继续受支持。
- `crom.dump_bin()` 抽出序列化逻辑供容器复用，`cvm` 单文件编译不再落临时
  `.bin`；`cvm build` 读取 `mkn.toml` 的 `[build] optimize/mem_size` 与
  `entry`，产物元数据随之记录。
- **弃用 `--max-instructions`，默认不限制指令数**：`Config.max_instructions`
  默认改为 `0`（0 = 不限），`aot`/`native_codegen` 的步数上限默认同步改为
  0（引擎侧 `maxSteps <= 0` 即不限）；`codecin`/`cvm` 的帮助中不再展示该
  参数（保留为隐藏参数以兼容旧脚本）。死循环请用 `Ctrl+C` 中断。

### 修复 (Fixed)

- **安装提示仍在承诺纯 Python 回退**：`setup.py` 在 PATH 缺 `go` 时输出
  「本次安装回退纯 Python 解释执行」，而 v5.9.0 起解释器与 JIT 已整体删除，
  缺少 `codecin-native` 时程序根本无法执行。现改为说明真实后果与两条修复路径
  （安装 Go 后重装 / 从 Release 取预编译库），并在安装收尾打印
  `原生引擎: 可用/不可用` 汇总，避免 `pip install` 静默成功、首次运行才暴露。
- `codecin/native.py:get_engine()` 的 docstring 改为「无纯 Python 回退」，
  与 `cpu.py` 的 native-only 语义一致。

### 已知限制 (Known limitations)

- **C 后端运行时尚未覆盖**：`draw_text`(47)（缺内嵌点阵字体）、音频
  (39–42)、GUI 与键盘类 SYS。含这些调用的程序在 `--build-backend auto`
  下会回退旧的 Go 后端，`--build-backend c` 会明确报出 `SYS 47
  (CANVASTEXT)` 之类的功能号，不会静默产出错误结果。
- **交叉编译产物未在目标机执行验证**：`x86_64-linux` / `aarch64-linux`
  已能产出合法 ELF（e_machine 0x3E / 0xB7），但本机为 Windows，未在
  Linux 真机或 WSL 中运行过。
- **旧 Go 后端仍保留**：`--build-backend native|vm` 作为回退路径存在，
  待 C 后端覆盖足够后再移除。

---

## [6.4.2] - 2026-10-31

一次以「内置标准库 pic 包化 / 注册表文档补全」为主题的维护发布。

### 新增 (Added)

- `codecin/lib/<name>/`：41 个内置标准库改为 pic 包目录（`pic.toml` +
  `src/<name>.cin`），可独立 `pic build` / `pic install`；新增
  `script/sync_stdlib_packages.py` 负责生成、`--check` 校验与 `--build` 构建，
  CI 校验包结构一致性。

### 变更 (Changed)

- 内置标准库改为 `codecin/lib/<name>/` 包目录，运行时直接解析
  `codecin/lib/<name>/src/<name>.cin`；`import "math.cin"` / `import "lib/math.cin"`
  写法不变，`import "math"` 也可用。
- 版本号提升至 **6.4.2**（`codecin/__init__.py` 单一真源，Go 侧
  `version_gen.go` 与 registry 服务端同步）。
- registry README 补全发布字段、搜索参数、下载 ETag/Range、错误码、认证缓存、
  后台 UI 与 Docker/nginx/备份说明；Dockerfile 增加健康检查。
- 41 个内置库已发布到中央注册表 `package.codecin.org.cn`（6.4.2），`repo` 统一为
  `https://gitee.com/codecin/internal-libraries`。

---

## [6.4.0] - 2026-10-30

一次以「pic 搜索 / 版本管理 / 分块导入」为主题的发布：CIN 的 `import` 现在可以
按包、模块和版本选择（`rich:*` / `rich:table` / `rich::1.1.1:*`），不再只能
整包导入；`pic install` 默认安装最新版本；中央注册服务器补齐搜索、统计、
latest 指针、版本删除与浏览器后台管理页。

### 新增 (Added)

#### CIN 分块导入 (pic 包)

- `import` 新增包规格语法，与 `pic install` 共用
  `codecin/packaging/spec.py`：
  - `import "rich"` —— 包入口（兼容旧写法）；
  - `import "rich:*"` —— 入口 + 全部公开模块；
  - `import "rich:table"` / `import "rich:table,markdown"` —— 指定模块；
  - `import "rich::1.1.1:*"` / `import "rich::1.1.1:table"` —— 指定版本；
  - `import "rich@1.1.1:table"` —— 旧式版本写法。
- 通配 `*` 跳过 `main.cin`、`test/`、`demo/`、`internal/` 等非公开模块；
  显式选择私有模块时先展开入口，避免 `rich` 的 `internal/table.cin`
  依赖 `style.cin` 符号而编译失败。
- 包版本解析支持全局存储 `$PIC_HOME/packages/<name>/<current>` 与显式
  `::<版本>`；版本未安装时给出 `pic install <name>@<version>` 的可执行提示。
- 新增 `pic modules <name>`：列出已安装/远程包内可导入模块，并给出
  `import "<name>:*"`、`import "<name>:<module>"` 示例。

#### pic 安装与搜索

- **默认安装最新版本**：`pic install <name>` 不写版本时按中央注册表的
  `latest` 指针（无指针时取最高未撤回版本）解析，即使本地已安装旧版本
  也会升级；`--project` 安装同样适用。`name@^1.2` / `name@1.2.3` 保持
  “满足约束即可”的旧语义。
- `pic install` 支持 `name:*` / `name::<版本>:*` 规格；选择器只影响安装后
  推荐的 `import` 写法，安装始终复制整个包。
- `pic search` 大幅增强：
  - 搜索范围扩展为包名 / 仓库 / 描述 / 关键词；
  - 相关度排序（精确 > 前缀 > 包含 > 关键词 > 描述 > 仓库）；
  - `--sort name|latest|updated|downloads|versions`、`--order asc|desc`、
    `--limit` / `--offset` 分页、`--keyword` 过滤、`--json`；
  - 输出 latest、版本数、下载量与描述。
- 新增 `pic versions <name>`（latest / yanked / installed 标记）、
  `pic info <name>`（仓库、描述、关键词、许可证、入口、模块、下载量、
  版本列表）。搜索、`versions`、`info`、`registry list` 改为公开只读，
  无需登录。

#### pic 版本管理与后台

- 中央注册服务器新增：
  - `latest` 指针与 `POST /api/v1/packages/{name}/{version}/latest`；
  - 版本/整包删除 `DELETE /api/v1/packages/{name}[/{version}]`；
  - 统计 `GET /api/v1/stats`、当前用户 `GET /api/v1/me`；
  - 制品下载计数与包级/版本级 `downloads`；
  - 发布时保存描述、关键词、许可证、入口、模块列表。
- 搜索 API 支持 `q` / `keyword` / `sort` / `order` / `limit` / `offset`，
  返回 `total` / `count` / `offset` / `limit`，并包含描述、关键词、
  下载量、已撤回版本数。
- 新增 `/admin` 浏览器后台管理页（零外部前端依赖）：
  - 统计卡片、包搜索/排序、包详情与版本表；
  - 撤回/恢复版本、设置 latest、删除版本、删除整个包；
  - 令牌保存在浏览器 `localStorage`，支持 URL fragment 传入；
  - 管理员由 `PIC_ADMIN_EMAILS` / `PIC_ADMIN_IDS` 配置，未配置时发布者
    仍可管理自己发布的包。
- 新增 `pic yank` / `pic unyank` / `pic latest` / `pic use` / `pic admin`
  （`--no-browser` / `--print-token`）命令。
- latest 指向的版本被撤回时，解析自动回退到最高未撤回版本；
  设置 latest 时拒绝已撤回版本。

### 变更 (Changed)

- 版本号提升至 **6.4.0**（`codecin/__init__.py` 单一真源，
  `codecin/native/engine/version_gen.go` 同步；registry 服务端版本同步）。
- `pic install <name>` 不再优先复用本地任意已安装版本；默认 latest 会
  升级到服务端最新版本。需要固定旧版本时显式写 `name@<版本>`。
- CIN `import "name"` / `import "name:*"` 默认选择**最高已安装版本**，
  不再受 `$PIC_HOME/index.json` 的 `current` 指针影响（`current` 仍供
  `pic show` / `pic use` 等本地命令使用）；显式 `name::<版本>` 不变。
- 包记录新增可选字段 `latest` / `latest_pointer` / `description` /
  `keywords` / `license` / `homepage` / `entry` / `modules` / `downloads`；
  旧记录缺少这些字段时按默认值读取，向后兼容。
- `DELETE /api/v1/packages/{name}` 由 405 改为可删除（发布者或管理员）；
  删除不可恢复，后台页会二次确认。
- 服务端搜索默认按相关度/名称排序，`pic search` 输出列由 `REPO` 改为
  `VERSIONS` / `DOWNLOADS` / `DESCRIPTION`。

### 修复 (Fixed)

- 修复 `pic install <name>` 在本地已安装旧版本时不会升级的问题。
- 修复 `pic search` 只能匹配包名/仓库、无法按描述/关键词搜索的问题。
- 修复 `pic` 缺少版本列表、latest、撤回恢复与后台管理入口的问题。
- 修复 `rich` 等包含私有模块的包在分块导入时缺少入口符号导致的
  `Unknown function` 编译错误。
- 修复服务端统计中已撤回版本仍可能被当作 latest 的问题。

### 兼容性

- 既有 `import "./x.cin"`、`import "math.cin"`、`import "hello"`、
  `import "hello/util.cin"` 写法全部保持；不带冒号的包名仍先查内置标准库。
- `pic install name@version`、`git+URL`、本地路径、`.cinpkg`、`mkn`
  依赖解析行为不变；`mkn` 的空版本依赖同样默认最新。
- 服务端旧包记录可直接读取；`pic.lock` 格式不变。

## [6.3.1] - 2026-10-25

一次以「终端缓存与实时输出」为主题的小版本：新增终端缓存技术，启动/编译期间
提前键入的内容不再丢失，程序输出在执行过程中即可实时呈现，终端交互与动态特效
更加生动流畅；同时保留完整输出缓存，管道 / 重定向 / 测试捕获行为保持不变。

### 新增 (Added)

#### 终端缓存技术

- **输入缓存 (type-ahead)**：键盘监听 / 交互式行输入首次激活时，不再清空
  终端里尚未被读取的残留输入，而是读入统一的键码队列 —— 用户在程序启动、
  编译期间提前键入的字符不会丢失，`get_key` / `key_wait` / `input` /
  `input_str` 可直接消费。
  - Windows 端同时跳过鼠标、窗口、焦点与 key-up 事件继续读取，避免队列
    被非按键事件卡住。
  - 需要主动丢弃旧输入时调用 `key_flush()`：清空键码队列、解码中间态与
    终端残留输入（Windows `FlushConsoleInputBuffer`，Unix 非阻塞排空）。
- **输出缓存**：实时输出模式下，程序输出在逐条写往终端的同时仍完整保留在
  执行结果中（`Result.Output`），新增 `streamed` 标记告知宿主"已实时显示、
  不要重复打印"；API 调用方与测试仍可读取完整输出。
- **运行前状态实时显示**：真实终端下依次输出 `Loading <文件> ...` →
  `Loaded N instructions in X ms` → `Running ...`，编译/装载阶段不再黑屏
  等待；`--log-level ERROR` 与管道输出保持干净。
- **演示程序**：新增 `examples/terminal_cache_demo.cin`，覆盖打字机/旋转指示器/
  进度条实时动画、动画期间提前输入的文字与原始键码读取，以及 `key_flush()`
  显式清理；直接运行 `codecin examples/terminal_cache_demo.cin` 即可体验。

### 变更 (Changed)

- **执行与输出时效性优化**：Python CLI 与 AOT 产物（VM 后端及生成的原生
  后端）在真实终端下改为边执行边写标准输出，`print` / 终端绘制类特效不再
  等整个程序结束后一次性出现；管道 / 重定向 / 测试捕获仍保持"缓冲 + 结束
  回传"，输出字节与旧版本完全一致。
- **原生 ABI 扩展**：`codecin_run_v2` 的 `flags` 新增 bit1 = 实时输出请求；
  结果缓冲 36 字节头中 `offset 2` 由保留字节改为 `streamed` 标志（`offset 3`
  仍为保留字节），布局与长度不变。
- 版本号提升至 **6.3.1**（`codecin/__init__.py` 单一真源，
  `codecin/native/engine/version_gen.go` 同步）。

---

## [6.2.2] - 2026-10-24

一次以「注册服务与输入设备」为主题的小版本：`registry` 服务端由 Go 迁移到
Python；CIN 的键盘监听与查询输入（`input` / `input_str`）统一为同一套按键
事件监听，行输入改由引擎自行编辑；虚拟键盘支持扩展为 Windows / Linux /
macOS 全平台；修复 `pic publish` 因 Cdifit 认证接口调用方式错误而返回 502
的问题。

### 新增 (Added)

#### 屏幕/触摸键盘 (虚拟键盘, 全平台)

- 新增内建 `vkb_show()` / `vkb_hide()`（SYS 158/159）与标准库包装
  `g_vkb_show()` / `g_vkb_hide()`：弹出/收起当前图形会话的屏幕键盘，
  成功返回 `0`，不可用返回 `-1`。
- **Windows**：经 WinRT `IInputPaneInterop` → `IInputPane2::TryShow/TryHide`
  为顶层窗口弹出/收起系统触摸键盘 (TabTip / 输入体验)。绑定窗口优先
  GUI 窗口；终端 raw 模式绑定可见的控制台窗口，ConPTY (Windows Terminal)
  或无可控制台时退回前台窗口；GUI 窗口关闭 / 程序退出时自动收起键盘。
- **Linux**：按 `onboard` → `matchbox-keyboard` → `xvkbd` 顺序探测并启动
  屏幕键盘；收起时结束本进程启动的实例，并对桌面常驻实例兜底执行
  `onboard -x` / `pkill`。无 `DISPLAY` / `WAYLAND_DISPLAY` 或均未安装时
  返回 `-1`，程序退出时清理自启进程。
- **macOS**：以 App 方式打开系统「辅助功能键盘」(Accessibility Keyboard)，
  收起时结束对应进程；系统路径不存在或未启用时返回 `-1`。
- 键盘监听补全虚拟键盘/输入法输入通道：Windows 窗口过程新增 `WM_UNICHAR`
  (含 `UNICODE_NOCHAR` 能力探测) 与 `WM_IME_CHAR`，与既有
  `WM_KEYDOWN`(VK_PACKET) / `WM_CHAR` 共用同一按键队列，`get_key` /
  `key_wait` 无需区分按键来源；支持代理对与 emoji。
- 终端侧确认 `VK_PACKET + UnicodeChar` (`KEYEVENTF_UNICODE` 注入) 按字符
  入队，并补充对应回归测试。

#### 统一的交互式行输入 (查询输入)

- `input()` / `input_str()`（`IN` 指令 / SYS 131）在真实终端与 GUI 窗口中
  改由引擎的 **raw 键码队列** 直接读取，与 `get_key` / `key_wait` 使用同一
  套事件监听：不再临时把终端切回行规程（Windows `ReadConsoleW` / Unix
  canonical 模式），也不再依赖操作系统自带行编辑。
- 内置跨平台行编辑器：字符输入（UTF-8 / 代理对 / emoji）、退格、Delete、
  左右方向键、Home/End、Ctrl+A/E/U/K/W、Ctrl+左右（按词移动）、Enter；
  `Ctrl+D` 空行为 EOF，`Ctrl+C` 恢复终端后按 SIGINT / CTRL_C_EVENT 中断。
  Windows 控制台（已开启 VT 输出）与 Unix 终端共用同一套 ANSI 重绘实现，
  CJK 等宽字符按 2 列计算光标。
- GUI 窗口打开时，窗口过程注入的按键（含虚拟键盘/输入法）直接作为查询
  输入来源；窗口关闭后 `input()` 立即按 EOF 返回，不再永久阻塞。
- 无真实终端且无 GUI 窗口（管道 / 重定向 / 测试捕获）时保持原有字节流
  读取路径，输出字节与旧版本完全一致。

### 变更 (Changed)

- 交互式终端上首次执行 `input()` / `input_str()` 时，与键盘监听一样切换为
  **直写输出**：提示与随后的 `print` 立即落到标准输出，不再等程序结束一次
  性回传；管道 / 重定向 / 测试捕获仍保持纯缓冲语义。
- **`registry` 服务端由 Go 迁移为 Python**：仅使用标准库 `http.server`
  (`ThreadingHTTPServer`，不依赖 Flask)，终端输出与日志由 `rich` 渲染；
  对外 HTTP API、存储布局与校验规则保持不变，默认监听端口为 `18080`，
  Dockerfile / nginx / systemd 服务文件同步更新。
- 服务端测试由 Go 改为 `registry/test_server.py`（pytest）；部署方式更新为
  Python 3.10+ 虚拟环境 + `requirements.txt`，文档同步改写。

### 修复 (Fixed)

- 修复 `pic publish` 提交时返回 **502**：registry 调用 Cdifit 用户信息接口
  误用了 `POST /api/v4/session/oauth/userinfo`（实际为 `GET`，POST 得到
  `404 page not found`，被服务端包装成 `502 auth_unavailable`）。
- 修复无效/过期 Token 被误报为 502：Cdifit 以 `HTTP 200 + code=401` 返回
  鉴权失败，服务端现将其映射为客户端 `401`；`pic_api.userinfo()` 同步改为
  `GET`，并让 `code=401/403` 触发 Token 刷新，而非作为未知状态码上报。
- 修复 SYS 号 158/159 被 `syscallSupported` 上限拦截，导致 `vkb_show` /
  `vkb_hide` 报 `unsupported SYS call id`。
- 修正 `registry/README.md` 中 Docker 端口映射为 `18080:18080`。

---

## [6.2.0] - 2026-10-23

一次以「工具链生态」为主题的发布：新增 **mkn**（Maven 风格构建）、**pic**
（pip 风格包管理，package.codecin.org.cn 中央注册/分发 + Cdifit 浏览器登录）
与 **cvm**（JVM 风格虚拟机/模块运行时），三者共享清单、依赖解析与可复现归档格式；
CIN 语言与 UCBC 指令集不变。

### 新增 (Added)

#### mkn：项目构建与依赖 (Maven 风格)

- 新增 `codecin/mkn.py` 与 `mkn` 命令：`new` / `init` / `build`(=`compile`) /
  `run` / `test` / `package` / `install` / `deploy` / `add` / `tree` /
  `verify` / `clean` 完整生命周期。
- `mkn.toml`（`[project]` / `[build]` / `[dependencies]`）：标准目录
  `src/main.cin`、`src/test/**`、`target/`；依赖支持版本约束、Git 仓库与本地路径。
- 依赖统一解析到项目 `pic_modules/`（`mkn` 复用 `pic` 的安装实现），并写入
  `pic.lock`；本地仓库为 `$MKN_HOME/repository/<name>/<version>`。
- 自动区分应用/库：入口及 import 闭包中没有 `function main` 时，`mkn build`
  产出可重定位 `.co` 对象而不是误报缺少 `main`。
- `mkn package` 生成确定性 `.mkn` 归档（含自动生成的 `pic.toml`、源码、
  `target/*.bin|.co` 与 `META-INF/SHA256SUMS`）。

#### pic：中央注册/分发 + 浏览器登录 (pip 风格)

- 新增 `codecin/pic.py`、`codecin/pic_api.py`、`codecin/pic_login.py`、
  `codecin/pic_registry.py` 与 `pic` 命令：`login` / `logout` / `whoami` /
  `init` / `build` / `publish` / `install` / `uninstall` / `list` / `show` /
  `freeze` / `search` / `registry` / `doctor`。
- **独立中央服务器 `package.codecin.org.cn`**：新增 `registry/` Go 服务，
  提供包记录、版本列表、`.cinpkg` 制品上传/下载、yank、搜索与健康检查；
  Cdifit (`https://www.cdifit.cn`) 仅用于登录/Token 校验，不再存储包数据。
- **首次使用登录**：`pic login` 在 `127.0.0.1` 随机端口启动临时 Web 服务并
  打开浏览器；登录页使用相对布局（flex + `min(92vw, 26rem)`，无绝对定位），
  支持密码与 2FA；令牌写入 `$PIC_HOME/auth.json` (0600)，服务随后关闭。
  无 `auth.json` 时首次运行任意 `pic` 命令会自动进入登录流程；`PIC_OFFLINE=1`
  可离线绕过。
- **登录安全**：只绑定 loopback；同源 `Origin` + 随机 CSRF 校验；
  `Cache-Control: no-store` / `X-Frame-Options: DENY`；密码不落盘、不写日志。
- **发布**：`pic publish --repo <git-url> --name <name>` 校验清单、生成
  `.cinpkg`、创建 `v<version>` 标签，向中央服务器提交元数据并上传制品；
  `--push` 推送标签，`--no-tag` 改用 Git 提交记录。
- **按名称安装**：从中央记录选版本 → 优先下载 `.cinpkg` 并校验 SHA-256，
  否则回退 Git 拉取 → 重算源码/清单摘要与 `rev` 校验；任一不匹配则删除并拒绝。
  仍然支持 `name@version`、`git+URL@ref`、本地路径、`.cinpkg`、`--project`
  与 `-e/--editable`。
- **详细输出**：`pic publish` 输出 8 步（认证/清单/Git/构建/标签/本地缓存/
  中央注册/完成），`pic install` 输出解析/锁定/路径/来源/提交/入口/import 提示；
  `search`/`registry list` 显示服务器与结果数。
- **本地回退**：`PIC_OFFLINE=1` 或 `config.toml` 的 `offline=true` 时使用
  `registry.json` 本地注册表；`pic registry add/remove` 保留为本地回退。
- 安装存储 `$PIC_HOME`（默认 `~/.pic`）：`auth.json`、`config.toml`、
  带自愈能力的 `index.json`、`packages/<name>/<version>/`、`cache/git/` 与
  `cache/artifacts/`；归档安装前校验 `META-INF/SHA256SUMS`，解包拒绝绝对路径、
  盘符、`..` 与符号链接。

#### CVM：虚拟机与 `.cvm` 模块 (JVM 风格)

- 新增 `codecin/cvm.py` 与 `cvm` 命令：`build` / `run` / `inspect` /
  `verify` / `install` / `which` / `list` / `env`；对外运行时概念为 **CVM**，
  `CPU` 仅保留为内部执行核。
- `.cvm` 模块（zip）：`CVM-INF/MANIFEST.TOML` + `code/program.bin` (BIN v3) +
  `META-INF/SHA256SUMS`；清单记录格式版本、引擎、ABI、模块名/版本与构建信息。
- 模块路径类似 `CLASSPATH`：`CVM_MODULE_PATH` + `$CVM_HOME/modules`；
  `cvm install` / `which` 支持按名称解析模块。
- 支持从 `.cin/.asm/.pl/.bin` 或含 `mkn.toml` 的项目构建模块；校验和/字节码
  magic 任一不匹配都会在装载阶段失败。

#### 包导入与共享基础设施

- CIN `import` 新增包解析：`import "hello"` 导入包入口，
  `import "hello/util.cin"` 导入包内文件；搜索顺序为
  相对路径 → 内置标准库 → 项目 `pic_modules/`/`.mkn/deps`/`.pic/packages` →
  `CIN_PATH` → 全局 `$PIC_HOME/packages/<name>/<current>`。
- 新增 `codecin/packaging/`：零依赖 TOML 读写（兼容 Python 3.8）、清单与语义化
  版本约束、包存储、Git 封装、确定性 zip/安全解包/校验和。
- 新增 `codecin/toolkit.py`：工具 CLI 的 UTF-8 标准输出初始化。
- 新增 console scripts：`mkn = codecin.mkn:main`、`pic = codecin.pic:main`、
  `cvm = codecin.cvm:main`；`codecin --help` 增加工具链提示。

### 变更 (Changed)

- 版本号提升至 **6.2.0**（`codecin/__init__.py` 单一真源，
  `codecin/native/engine/version_gen.go` 同步）。
- 裸名字 import 仍**优先命中内置标准库**（如 `import "math.cin"`），避免既有程序
  被同名第三方包劫持；第三方包推荐使用无 `.cin` 后缀的包名形式。
- `pic` 首次运行（除 `login`/`logout`/`doctor`）要求登录 Cdifit；无 `auth.json`
  时自动打开临时本地登录页。离线开发/CI 使用 `PIC_OFFLINE=1` 或
  `pic --offline ...` 保持旧行为；`mkn` 按名称解析依赖同样走该登录。
- `mkn`/`pic`/`cvm` 的错误统一为 `prog: error: ...` 并返回退出码 1，不打印
  Python traceback；`--help`/`--version` 退出码 0。

### 兼容性

- 现有 `codecin <program>` 参数、`.cin/.pl/.asm/.bin/.crom/.co/.colib` 格式、
  ABI v2、BIN v3、CROM v4 全部不变；`tests/test_features_import.py` 的原有用例
  保持通过。
- 原生库版本自报仍为旧值时不影响执行；`codecin --build-info` 会提示不一致，
  重建原生库后即可一致。

---

## [6.0.1] - 2026-10-18

### 修复 (Fixed)

- **旧版 BIN v2 在 v5.9.0+ 内存布局下首条指令即误报栈溢出**：v2 头部只记录
  `mem_size`/`sp`、不记录 `heap_base`，旧运行时固定按 `heap_base = mem_size // 2`
  布局。用 v6.0.0 默认 1 GiB 加载旧版 64 KiB BIN 时，SP（≈`0xfff0`）远低于新
  `heap_base`（`0x20000000`），首条 `PUSH`/`SYS ALLOCFRAME` 报
  `Stack overflow (collides with heap)`，看起来像真实栈溢出。现在 `load_bin()`
  在**加载阶段**检测到 v2 布局与当前 `--mem-size` 不一致时直接报
  `CPUSimulatorError`（CLI 显示 `Load Error`），列出文件头/当前布局并提示
  “用当前版本重新编译”或“使用 `--mem-size <文件头 mem_size>`”；原生引擎也会在
  执行前拒绝 `SP < heap_base` 的非法初始状态（`steps=0`）。
- BIN v2/v3 加载增加头部元数据校验：`mem_size` / `SP` / `heap_base` 越界、
  段地址越过声明内存、文件截断等损坏输入均在加载阶段给出明确错误，而不是
  执行到首条指令后才失败。
- 文档补充“格式可读 ≠ 内存布局兼容”：BIN v2 需匹配 `--mem-size`，v5.9.0 之前
  的旧 BIN 建议重新编译（见 `docs/runtime/formats.md`）。

---

## [6.0.0] - 2026-10-17

### 新增 (Added)

- **恢复 `--debug` 调试模式**（native-only 架构下的等价能力）：强制 `DEBUG`
  日志（优先于 `--log-level`）、执行结束输出寄存器/向量现场与执行统计表、
  未预期异常打印 rich 完整堆栈；`Config.debug_mode` 配置项同步回归。
- **native AOT 后端（第一阶段）**：新增 `--build-backend auto|native|vm`，默认
  `auto` 在指令数 ≤ 20000 时走 `native`，把指令流直接展开为 Go 语句，核心
  整数/控制流/内存/SYS 指令不再经过 UCBC 解码与 opcode dispatch，由 Go 编译器
  产出 x86-64/ARM64 机器码；大程序自动回退 VM，避免大量指令让 `go build`
  极慢。ARM64/RISC-V 扩展整数、FP 与 Vector 指令也已直接降级；仅动态控制流/
  无法静态求值的操作数保留受控单指令回退。
- **大程序 native 基本块拆分**：超过 800 条指令自动按跳转目标/返回点切分
  为多个 Go 函数，避免单个函数过大导致 `go build` 极慢；`basic.cin`
  （约 4500 条指令）现在可直接走 native 并产出与 VM 一致的输出。
- **AOT 支持 ASM/PL/BIN 输入**：`--build-exe` 不再只接受 `.cin`；汇编器/
  `crom.load_bin` 装载的指令流同样可走 native 或 VM 后端并生成静态可执行文件。
- **AOT 增量构建缓存**：按源文件/import 闭包、目标平台、后端、优化级别、
  内存/步数以及 Python/Go 工具链指纹缓存产物；命中时跳过 `go build`，
  `--no-build-cache` 可禁用，`CODECIN_AOT_CACHE` 可指定缓存目录。
  对象/归档链接同样按输入对象内容与链接选项缓存。
- **AOT 调试构建**：`--build-debug` 跳过 `-s -w`，保留 Go 符号表/DWARF，
  产物仍为独立静态可执行文件。
- **独立编译/链接 (CIN/ASM/PL)**：`--emit-object` 生成可重定位 `.co` 对象
  （保留未解析标签、代码/数据符号、内存段），`--link` 合并多个对象、
  分配代码/数据基址并解析跨对象符号；链接结果可直接走 native/VM AOT，
  并支持链接期 `--optimize 0-3`。重定位覆盖 `NAME±N` 与
  `DW/DD/DQ label` 数据指针。CIN 新增 `extern function` / `extern` 全局
  声明：无 `main` 的 CIN 文件可作为函数库对象参与链接，库内字符串/标量
  全局/struct 指针槽会按对象数据基址重定位。
- **`.colib` 静态库归档**：`--emit-archive` 把多个对象打包，`--link`
  按未定义符号只拉取需要的归档成员 (C 风格静态库语义)。
- **源文件直接链接**：`--link` 可直接接受 `.cin/.asm/.pl`，即时编译为
  对象后链接，省去显式 `--emit-object` 步骤。
- **链接期代码段 GC**：`--gc-sections` 从入口做保守控制流可达性分析，
  删除未调用的函数/桩；遇到动态 CALL/JMP 或代码指针时自动放弃以避免误删。
- **真实可用的 `--optimize 0-3`**：新增 IR 优化器（窥孔、常量折叠、不可达
  代码删除），同时作用于 VM 执行路径、`--compile` 与 native AOT；
  标签/入口在删除指令后自动重映射。
- 新增 `NativeRuntime`（Go 引擎侧）与 `native_codegen`/`optimizer`（Python
  侧），并补充 native AOT、优化器、交叉编译测试。

### 修复 (Fixed)

- native 后端 `ASR rd, rn, shift` 三操作数形式被误当成两操作数 Base 形式，
  导致算术右移与复合赋值结果错误。

---

## [5.9.0] - 2026-10-05

一次「单引擎 + 大内存 + 系统能力」的架构发布：**纯 Python 解释器与 JIT
被移除**，全部程序统一由 Go 原生引擎执行；内存默认从 64 KB 提升到
**1 GiB（稀疏分页, 按需提交）**；新增 **FFI 动态库调用**与**完整网络**
（HTTP 扩展 / TCP / UDP / DNS）系统调用。持久化格式升级为段式
（CROM v4 / BIN v3），只保存实际使用的内存页。

### 变更 (Changed)

#### 删除 Python 解释器与 JIT (native-only)
- **`jit.py` / `debugger.py` / `cache.py` 整体删除**，`CPU` 重构为
  native-only 执行编排：编译/装载 (.cin/.asm/.pl/.bin/.crom) + 结果回传。
  动态库缺失时抛 `CPUSimulatorError` 并附重建指引（不再有解释器回退）。
- 引擎 ABI 升级为 **v2**（`codecin_run_v2`）：一次调用回传寄存器/向量/
  NZCV/脏内存段/输出，Python 侧无逐条解释开销。
- 相关 CLI 选项与配置项（`use_native` / JIT 统计 / 调试器等）随之移除，
  `--stats` 只保留原生引擎数据。
- 新 ABI 下原生库版本不匹配（缺 `codecin_run_v2` 导出）会被识别并提示
  重建，而非静默失败。

#### 内存默认 64 KB -> 1 GiB (动态分配)
- **逻辑 1 GiB, 4 KiB 稀疏分页**：Python 侧 `FastMemory` 重写为按需分配页
  的稀疏字典，`resident_bytes` 只统计已触碰页——1 GiB 地址空间常驻内存
  只有实际写入的几 KB。
- Go 引擎侧配合 `make([]byte, memSize)`（OS 懒提交）+ **脏页位图**：执行
  结束只回传被写过的 4 KiB 页（段式），整程序执行后写回稀疏内存。
- 大数组/大缓冲不再需要 `--mem-size`：默认即可 `int a[1000000]`。

#### 持久化格式: 段式 CROM v4 / BIN v3
- CROM v4（16 B 头 + zlib 可选压缩段表）与 BIN v3（50 B 头 + 段表 +
  bytecode）只保存已分配页；`.pytest_tmp` 内 1 GiB 镜像实测仅数 KB。
- 旧 BIN v2（34 B 头）仍可读；反汇编器（`disasm.py`）同步支持两种头。

### 新增 (Added)

#### FFI: 动态库调用 (SYS 140-144)
- `ffi_load(path)` / `ffi_find(handle, symbol)` / `ffi_call(fn, argbuf, n)` /
  `ffi_callf(fn, argbuf, n)` / `lib_close(handle)`：Windows
  (LoadLibrary/GetProcAddress) 与 Unix (dlopen/dlsym) 双实现，最多 8 个
  int64/IEEE754 位参数（浮点经 Windows x64 XMM0-3 / SysV XMM0-7 正确传参）。
- 标准库 `lib/ffi.cin`：`ffi_call0..ffi_call8` / `ffi_callf1..ffi_callf4`
  便捷封装（局部数组作参数缓冲）。
- 无效句柄/参数越界报明确错误信息；`dlopen`/`dlsym` 失败返回 0 不抛异常。

#### 网络: HTTP 扩展 / TCP / UDP / DNS (SYS 145-157)
- **HTTP**：`http_req(method, url, headers, body)`（自定义方法与
  `Key: Value\n` 头）+ `http_code()` 状态码查询；既有 `http_get`/`http_post`
  同样记录状态码。15 s 超时，响应体上限 8 MiB。
- **TCP**：`tcp_dial` / `tcp_send` / `tcp_recv` / `tcp_close` /
  `tcp_listen` / `tcp_accept`（10 s 连接超时；收发上限 4/8 MiB）。
- **UDP**：`udp_open` / `udp_sendto` / `udp_recvfrom`（源地址回填
  "ip:port"）/ `udp_close`。
- **DNS**：`dns_lookup(host)` 返回 IP 字符串（偏好 IPv4 —— Windows 下
  `localhost` 常先返回 ::1，对端只听 IPv4 时不再丢包）。
- 主机名参数统一支持（`tcp_dial("example.com", 80)`、
  `udp_sendto(fd, "localhost", ...)`）。
- 标准库 `lib/net.cin`：字符串收发（`tcp_send_str`/`tcp_recv_line`/
  `udp_send_str` 等）、`http_get_headers`/`http_post_headers`/`http_ok`、
  `tcp_roundtrip`/`tcp_server`、`dns_resolve`/`dns_ok`。

### 修复 (Fixed)
- **`http_get`/`http_post` 不记录状态码**：`http_code()` 此前对这两个内建
  恒返回 0（只有 `http_req` 更新 `lastHTTPSt`），现在三者语义一致。
- **FFI 浮点传参走错寄存器**：C 桥此前把函数指针声明为整型参数，Windows
  x64/SysV 下目标函数从 XMM 读到垃圾——`ffi_callf2(pow, 3.0, 4.0)` 实际算出
  `pow(x, 0) = 1`。现按 double 类型传参（位模式经 memcpy 保持不变）。
- `udp_sendto` 主机名解析只取第一个地址（可能为 IPv6），现偏好 IPv4。

### 移除 (Removed)
- `codecin/jit.py`、`codecin/debugger.py`、`codecin/cache.py` 及对应测试
  （9 个废弃测试文件删除；`use_native` 参数化全部收敛为单路径）。
- `PageFaultError`（并入 `MemoryAccessError`）。
- 沙箱语义不变：`--sandbox` 下仅放行 ALLOCFRAME/TIMEUS/TIMENS，
  其余宿主 SYS（网络/FFI/音频/画布等）报
  `Host capability disabled in sandbox mode`。

---

## [5.8.2] - 2026-10-04

一次以「真实压测程序暴露的错误信息与栈安全」为主线的修复发布。核心结论：
5.5.3 的浮点下标修复在三条执行路径均有效（`a[(n * p) / 100]` 一类变量参与
的浮点表达式同样覆盖）；用户在 Termux 上报告的 `address ffffffffffffc6f8
out of bounds` 实为**局部大数组把栈推成负地址**——`int lat[10000]` 需要
80 KB 局部空间，超过默认 64 KB 内存后 SP 绕回，越界检查检查的是绕回后的
地址。为此新增带防护的帧分配系统调用（SYS 137），并全面改进运行时/编译期
错误信息、补齐 CLI 直传参数与高精度计时。

### 修复 (Fixed)

#### 局部大数组撑爆栈（静默生成负地址）
- **函数序言的帧分配改为带防护的系统调用**。此前 prologue 用裸 `ADDI sp, sp,
  -frame_bytes` 递减栈指针，局部数组总大小超过可用内存时 SP 绕回为巨大无符号
  值（如 0xFFFFFFFFFFFFC6F8），后续所有访问都指向"负地址"，报错只看到一句
  out of bounds，看不出真因。现在两侧编译器（`cin.py` / `codegen.go`）改为
  `SYS ALLOCFRAME`：VM 侧用**有符号比较**在分配前检查栈余量（含 4 KB 警戒
  线），不足时直接报
  `Stack overflow: frame needs N bytes, stack headroom only M bytes (...)
  Try --mem-size (default 65536) or smaller local arrays`，
  不再让绕回地址流入访存路径。Python 解释器、JIT、Go 原生三条路径语义一致。
- **负地址越界提示兜底**：地址 >= 2^63 的越界报错（Python `memory.py` 与
  Go `checkAddr`）追加
  `(negative address: stack overflow or bad pointer?)`，把"看起来像随机大数"
  的地址翻译成可排查的方向。

#### 错误信息补全（问题 2/4/5）
- **Heap exhausted 附用量与建议**：三处堆耗尽点（malloc / 字符串拼接 / 字符串
  操作）在 Python 与 Go 两侧逐字一致地报
  `Heap exhausted: need N bytes, free M bytes (heap 0x...0x...).
  Try --mem-size (default 65536) or reduce allocations`。
- **非常量数组长度的编译期报错附 hint**：
  `array lengths must be compile-time constants; declare it as
  \`const int NAME = ...\`; variable-length arrays are not supported —
  use a fixed-size array plus a count variable`。
- **`float(x)` / `int(x)` 报错附替代写法**：提示使用 `to_float(x)` / `to_int(x)`
  或依赖混合表达式的隐式提升。

#### 兼容层与文档
- `gostd.cin` 头注释明确列出当前覆盖的包（strings / strconv / math / slices /
  os.Args）与**未覆盖项**（time、os 文件读写、net/http、sync），并指向对应
  内建（`time_ms/time_us/time_ns`、`file_*` 函数族），避免"Go 标准库兼容层"
  的命名让人误以为常用包会逐步全覆盖。

### 新增 (Added)

#### CLI 程序名后直传参数
- `codecin 压测.cin https://example.com 24` 现在可用：程序文件之后的裸参数
  原样传给 CIN 程序（`arg_count()` / `arg(i)`），已知 CLI 选项放在程序之前或
  之后均可识别；形如选项的直传参数给出 stderr 提示并用 `--` 显式分隔。
  `--` 分隔符行为不变且优先级最高，`--help` 新增 Program arguments 说明段。

#### 高精度计时 `time_us()` / `time_ns()`（SYS 138/139）
- 微秒 / 纳秒级单调计时，补齐 `time_ms()` 只能测毫秒的短板（压测与微基准
  基础设施）。两侧编译器同步登记，解释器 / JIT / 原生三条路径均可用；
  与 ALLOCFRAME 同属核心 VM 机制，不触发沙箱门禁与原生路径限定。

#### 显式类型转换 `to_int()` / `to_float()`
- 数值类型（int/float/bool）间的显式转换，语义与隐式转换一致（float→int 向零
  截断）。非数值参数在编译期报错并说明。

---

## [5.8.0] - 2026-10-04

一次「图形、媒体与跨平台兼容」发布：新增 **GUI 窗口**（Windows Win32 /
Linux X11）、**本地音频扩展**（真实音量 / 播放进度 / 合成蜂鸣）、**键盘输入
多平台优化**（Unicode 码点、F11/F12、修饰键组合），并补齐 **命令行参数与
行输入**（SYS 129..131）、**终端输出缓存的跨平台冲刷**（Windows VT/UTF-8
初始化）与 **C/C++/Go 三语言标准库兼容层**（36 → 39 个）。随后在同一版本内
继续增强：**音频控制全家桶**（查询 / 暂停恢复 / 音量读取，SYS 132..136）、
**三兼容层 API 扩容**（40+ 新函数）、**工具链缺失检测与平台化安装提示**
（environment）与 **`--libs` 内置库清单**（标注执行路径要求）。核心实现全部
在 Go 原生引擎（纯标准库，零第三方依赖），三条执行路径语义与 5.7.x 保持一致。

### 新增 (Added)

#### GUI 窗口（SYS 119..125、128，全部 Go 原生实现）

- **`gui_new(w, h, title)` / `gui_update()` / `gui_close()` / `gui_closed()` /
  `gui_active()` / `mouse_x()` / `mouse_y()` / `mouse_button()`**：
  - `gui_new` 成功返回 0 并把画布内建（`set_color` / `fill_rect` / `fill_circle` /
    `draw_line` / `draw_text`）直接绑定为**窗口后备缓冲直画**，`gui_update`
    处理事件并呈现一帧（主循环每帧调用）；`gui_close` 销毁窗口（画布保留，
    仍可 `save_png`）；点 X / Alt+F4 / WM 删除协议由 `gui_closed` 报告。
  - 平台后端：Windows 用 Win32（专用窗口线程 + 消息泵，`StretchDIBits`
    呈现，`AdjustWindowRect` 精确客户区）；Linux 用**纯 Go X11 客户端**
    （Unix socket / TCP 连接、MIT-MAGIC-COOKIE-1 认证、`PutImage` 分块呈现、
    WM_DELETE_WINDOW 协议）；其他平台与无显示服务环境一律优雅失败
    （`gui_new` 返回 -1，不报错不崩溃）。
  - 鼠标：客户区坐标 + 键位掩码（bit0 左 / bit1 右 / bit2 中）；键盘事件注入
    与终端共用的同一键码队列（`get_key` 可直接读）。
  - 并发安全：快照复制防撕裂（呈现线程读 / VM 线程写）。
- **`codecin/lib/gui.cin` 重构**：窗口封装 `g_new` / `g_update` / `g_close` /
  `g_closed` / `g_active` / `g_clear` / `g_mouse_*`（含键位判定），并**保留**
  5.7.x 的离屏绘图助手（`g_rgb` / `g_bar_chart` / `g_line_chart` / `g_grid` /
  `g_rect_outline` / `g_save` / `g_show`）。

#### 本地音频扩展（SYS 126、127）

- **`audio_pos()`**：当前播放已进行毫秒；无播放 / 已播完 / 时长未知返回 -1。
- **`beep(freq, ms)`**：合成 16-bit 单声道 22050Hz 正弦蜂鸣（10% / 5ms 淡入
  淡出防爆音）；频率 20..20000 Hz、单次上限 10 秒，参数校验在三平台一致地
  于触碰设备之前完成。
- Windows 后端从 PlaySoundW 升级为 **waveOut 流式**：`audio_volume` 经
  `waveOutSetVolume` 实时生效、`audio_stop` 即时中止（`waveOutReset`）；
  Unix 后端向 `paplay` / `ffplay` / `afplay` 透传音量参数。

#### 音频控制增强（SYS 132..136）

- **`audio_duration()`**：当前播放总时长毫秒；无播放 / 自然播完 / 时长未知返回 -1
  （播放与暂停期间返回同一总时长）。
- **`audio_playing()`**：1 = 正在发声（已开始、未暂停、未播完），否则 0。
- **`audio_pause()`**：暂停当前播放（Windows `waveOutPause`；Unix 向播放器
  进程投递 SIGSTOP），成功 0；无播放 / 已暂停 / 平台失败为 -1。
- **`audio_resume()`**：恢复暂停的播放，时间基线整体后移暂停时长——
  `audio_pos` 无缝续走、自然结束时刻保持正确；成功 0 / 无暂停可恢复 -1。
- **`audio_level()`**：读取当前音量 0..100（`audio_volume` 的读端）。
- **`audio_pos` 暂停冻结**：暂停期间进度停在暂停时刻，不随真实时间前进；
  `audio_stop` / 重新播放即解除暂停态。
- 五个内建在两侧编译器同步登记，ISA 真源（`isa.py`）→ Go 生成物一致。

#### 键盘输入多平台优化（键码表扩展）

- 新增键码：**F11 / F12**（1031 / 1032）、**Ctrl+方向**（1101..1104）、
  **Shift+方向**（1105..1108）、**Shift+Tab**（1109）。
- **XTerm 修饰参数解析**：`CSI 1;5C`（Ctrl+Right）等修饰变体三端一致。
- **Unicode 码点解码**（Linux / macOS / Termux）：终端 UTF-8 多字节序列解码为
  码点（>255，如 "中" → 0x4E2D），非法序列回退按字节处理；Windows 端
  UTF-16 代理对组合为同一码点。
- **Windows 输入重写**：msvcrt `_getch` → `ReadConsoleInputW` 事件流
  （UTF-16 字符 + VK 虚拟键，键抬起过滤、重复计数、扩展键），启用时关闭
  QuickEdit 防误选卡死。
- `codecin/lib/key.cin`：`K_F11` / `K_F12` / `K_CTRL_*` / `K_SHIFT_*` /
  `K_SHIFT_TAB` 常量与 `k_is_function` / `k_is_modified_arrow` 判定；
  `k_is_special` 范围同步扩展。

#### 命令行参数与行输入（SYS 129..131，跨平台一致语义）

- **`arg_count()` / `arg(i)`**：读取传给 CIN 程序的命令行参数（不含程序文件名；
  越界 / 负下标返回空串）。传参约定三端统一：
  - CLI：`codecin prog.cin -- a b c`（`--` 之后的参数全部交给 CIN 程序）；
  - AOT 产物：直接取进程 `os.Args[1:]`；
  - c-shared 库：新导出 `codecin_set_args`，Python 桥接层每次运行前注入
    （空列表即清空，同进程多次运行不残留）。
- **`input_str()`**：读入一行 UTF-8 文本（不含行尾；EOF 为空串）。优先消费
  预读输入缓冲（与解释器 `input()` 的管道语义一致），耗尽后阻塞读标准输入；
  Windows 控制台用 `ReadConsoleW`（UTF-16 → UTF-8，中文输入不乱码），其余平台
  用 `bufio` 按行读；行尾 `\n` / `\r\n` 三平台统一剥离，与键盘 raw 模式
  （监听激活时临时恢复行模式）互不干扰。
- 新内建在两侧编译器同步登记（`arg_count` / `arg` / `input_str`）。

#### 终端输出缓存与 Windows 控制台兼容

- **阻塞读前冲刷输出缓冲**：原生引擎把输出缓冲到程序结束一次性回传；
  当 `input_str()` / 数字输入将要阻塞读真实终端时先冲刷已缓冲输出，
  `"你的名字: "` 这类交互提示立即可见。冲刷**仅在 stdout 为终端时生效**——
  管道 / 重定向 / 测试捕获下输出字节序列与旧版本完全一致。
- **Windows 控制台一次性初始化**（进程级、幂等、失败安全）：
  `ENABLE_VIRTUAL_TERMINAL_PROCESSING`（ANSI/VT 转义序列在传统 conhost 上
  与 Linux/macOS 行为一致）+ `SetConsoleOutputCP(65001)`（输出代码页切
  UTF-8，中文 Windows 默认 GBK 下中文/Emoji 不再乱码）。
- AOT 产物在打印输出前执行同一初始化；非 Windows 平台为空操作
  （终端原生支持 VT 与 UTF-8）。

#### C / C++ / Go 标准库兼容层（36 → 39 个，全部纯 CIN）

- **`codecin/lib/cstd.cin`（`libc_*`）**：`<ctype.h>`（isdigit / toupper …，
  字符码可用字符字面量 `'A'` 直接传入）、`<string.h>`（strlen / strcmp /
  strstr / strchr / strrev / memcpy …）、`<stdlib.h>`（abs / atoi / qsort_asc）、
  `<math.h>`（fabs / sqrt / pow / floor / ceil / fmod 商向零截断）与
  `<stdio.h>`（puts / print）。
- **`codecin/lib/cppstd.cin`（`stl_*`）**：`std::string`（find / rfind /
  substr / append / to_string，npos 以 -1 表示）、`vector<int>` / `stack<int>` /
  `queue<int>`（**数组 + 长度游标**表达，push/pop 返回新长度）、
  `<utility>`（max / min / abs / swap / sort 固定升序）。
- **`codecin/lib/gostd.cin`（`go_*`）**：`strings`（Contains / Index /
  HasPrefix / Repeat / Count / ReplaceAll / EqualFold …）、`strconv`（Itoa /
  Atoi / FormatFloat）、`math`、`slices`（Index / Contains / Max / Reverse …）
  与 `os.Args`（经 `go_os_args_len` / `go_os_args_get`，依赖原生路径）。
- 类型映射约定：C `char*` → `string`、C `char` → 字符码 `int`、C 数组参数 →
  CIN 数组引用 + 显式长度；与 C/C++ 指针返回值不可表达的 API（如返回
  `char*` 的 strchr）以**下标**语义对齐，头注释均注明差异。

#### 兼容层 API 扩容（三库 40+ 新函数，纯 CIN、三路径一致）

- **cstd**：`<ctype.h>` 补 iscntrl / isgraph / isblank / ispunct / toascii；
  `<string.h>` 补 memmove / strspn / strcspn / strpbrk / strlwr / strupr；
  `<stdlib.h>` 补 labs / rand / srand；`<math.h>` 补 sin / cos / tan /
  round（C 语义半值远离零）/ trunc；`<stdio.h>` 补 putchar（配套内部
  字符码 → 字符串转换）。
- **cppstd**：`std::string` 补 starts_with / ends_with（C++20）/
  find_first_of / find_last_of / at / front / back / insert / erase /
  replace；`vector<int>` 补 find / count / insert / erase；`<algorithm>`
  补 sort 降序版与 clamp。
- **gostd**：`strings` 补 LastIndex / IndexAny / TrimLeft / TrimRight /
  TrimPrefix / TrimSuffix；`strconv` 补 FormatInt（base 2..36）/
  ParseInt（任意进制解析）；`math` 补 Round / Trunc；`slices` 补
  LastIndex / Equal / Clone / Sort。

#### 工具链缺失检测与平台化安装提示（environment）

- **`codecin/environment.py`**：`find_tool` / `tool_available`（只读
  `shutil.which` 探测，绝不自动安装）、`install_hint`（按当前平台给出可复制
  执行的安装命令：Windows winget/MSYS2、macOS brew/xcode-select、Linux
  apt/dnf/pacman、Termux pkg）、`missing_tool_message`（缺工具 + 用途 +
  怎么装合一）、`native_runtime_hint`（原生库缺失时的三条出路指引）。
- 接入点（所有缺失入口提示一致）：
  - AOT 构建缺 Go：报错附 `install_hint('go')`（原先只有干巴巴的
    "go 命令未找到"）；
  - 解释路径（含 `--no-native`）调用宿主能力内建：报错附原生库安装指引；
  - pip 安装（`setup.py`）缺 Go：打印安装命令并说明重装后获得原生加速。

#### `--libs`：内置标准库清单与执行路径标注

- 新 CLI 选项 **`--libs`**：列出 `codecin/lib/` 全部官方库并按**执行路径
  要求**标注三类——纯 CIN（三路径一致）/ 兼容层（C/C++/Go 三语言标准库
  兼容层）/ 需原生运行时（调用宿主能力内建，`--no-native` 与沙箱下不可用）。
- 分类由**源码扫描**得出（是否引用 `HOST_BUILTINS` 内建名），与库头注释
  保持单一事实来源；`gostd.cin` 的 `go_os_args_*` 原生依赖自动标注。

#### 其他

- 新内建在两侧编译器同步登记：Python `HOST_BUILTINS` 与 Go
  `compiler.hostBuiltins`（并补上 5.6.0 遗漏的 `key_hit` / `get_key` /
  `key_flush`）。
- 新示例：`examples/gui_demo.cin`（无显示服务自动降级为提示后退出）、
  `examples/local_audio.cin`、`examples/args_demo.cin`（`--` 传参与
  `input_str`）。
- 新测试：`tests/test_lib_compat.py`（三兼容层函数语义、参数注入管道、
  预读缓冲行输入、无原生库可编译，解释 / 原生双路径参数化）。
- 本轮新增：Go 侧 `engine/audio_test.go`（audio_duration / playing /
  pause / resume 状态机、暂停冻结、自然播完回落）、`tests/test_environment.py`
  （安装提示契约）、`tests/test_cli.py::test_list_libs_reports_categories`
  （--libs 分类标注）；`examples/local_audio.cin` 增补音量读取与暂停 /
  恢复演示。

### 变更 (Changed)

- **`lib/gui.cin` 签名变更**（窗口化重构）：`g_new(w, h)` → `g_new(w, h, title)`
  （旧的无窗口画布用法请直接使用 `canvas(w, h)`）；`g_clear(w, h, rgb)` →
  `g_clear(rgb)`（沿用最近一次窗口尺寸，从未开窗时返回 -1）。
  图表助手内部已同步适配，`g_bar_chart` / `g_line_chart` / `g_save` /
  `g_show` 调用方式不变。

### 修复 (Fixed)

- 音频自然播完后 `audio_pos` 不再恒返回总时长（正确恢复 -1）。
- GUI：Windows 窗口线程改为常驻，`gui_close` 之后可以再次 `gui_new`；
  窗口销毁（无论来自 `gui_close` 还是用户点 X）后清理失效句柄。
- `guiSnapshot` 增加窗口打开校验（关闭后不再产出快照）。

---

## [5.7.4] - 2026-09-28

一次「静默错误清零 + 标准库扩容」的发布：修掉一族会**静默破坏内存/静默给错结果**的
struct 缺陷与两处**同一程序两条路径结论不同**的分歧，并把官方标准库从 20 个扩到 36 个。

### 新增 (Added)

- **标准库 20 → 36 个**（全部为纯 CIN，只调用语言内建，三条执行路径一致）：
  - 数据结构与算法：`tree.cin`（`tree_`）、`unionfind.cin`（`uf_`）、`heap.cin`（`heap_`）、
    `graph.cin`（`graph_`）、`dp.cin`（`dp_`）、`set.cin`（`set_`）、`bitset.cin`（`bs_`）
  - 文本与格式化：`text.cin`（`txt_`）、`token.cin`（`tok_`）、`fmt.cin`（`fmt_`）、`csv.cin`（`csv_`）
  - 数值与科学计算：`bigint.cin`（`bi_`，任意精度）、`frac.cin`（`fr_`，有理数）、
    `combin.cin`（`comb_`，数论与组合）
  - 工程与系统：`path.cin`（`path_`，纯字符串路径）、`codec.cin`（`codec_`，十六进制/URL/
    Base64/RLE/摩尔斯/XOR）
- **`const` 命名常量**：`const int N = 4`（全局与局部），支持 `int/float/bool/string`，
  纯编译期、不占数据段，可用于**数组维度**与任意表达式；可被同名局部变量遮蔽。
- **数组维度接受整型常量表达式**：`int a[N]`、`int a[2 + 3]`、`int a[enumMember + 1]`。
- **struct 聚合初始化**：`P p = {3, 4}`、`P ps[2] = {{1,2},{3,4}}`、嵌套 `Out o = {{5,6},7}`；
  未列出的字段取默认值，初始化器过多是编译期错误。
- **`string +=`**：右侧任意可字符串化的值。
- **`exit(code)`**：立即结束程序，三条路径与 AOT 产物一致。
- **版本设施**：`codecin/version.py`（`version_info()` / `compare()` / `build_info()` 等，
  `build_info()` 永不抛异常）、CLI 新增 `--build-info` 与 `--build-info --json`、
  `script/bump_version.py`（改真源 → 重生成 Go 版本常量 → 插 CHANGELOG 骨架，含回滚与 `--dry-run`）。

### 修复 (Fixed)

- **struct 聚合初始化写穿指针槽**：`P p = {3, 4}` 会把第 2 个字面量写到 `FP + 0`，
  **覆盖保存的帧指针**；全局 `P o = {3,4}` 覆盖对象指针。现按字段写入堆对象。
- **struct 数组成员访问写到绝对地址 0 / 8**：元素槽被当成指针解引用，
  `ps[0].y = 1` 会**静默破坏数据段**（字符串字面量所在处）。现统一为
  「槽里存对象指针」模型，每个元素各有对象。
- **初始化器过多时两条路径结论不同**：解释器越界写后返回残值、原生 VM 抛
  `Address out of bounds`。现为编译期错误 `Too many initializers for struct P`。
- **struct 整体赋值是指针别名**：`P b = a; b.x = 7` 会改到 `a.x`，与文档承诺的
  「值拷贝」不符。现按槽逐字拷贝（**传参仍保持文档规定的「引用可见」**）。
- **嵌套 struct 字段只按 1 槽推进**：`struct Out { In i; int c }` 的 `c` 压在 `i.b` 上；
  且成员取值会把内嵌字段当指针解引用。两处均已修正。
- **`parse_array_literal` 静默丢弃尾部平铺元素**：`{{5, 6}, 7}` 里的 `7` 消失。
- **字符串字节语义分歧**：解释器侧 `+` / `substr` / `indexof` 先做 UTF-8 解码，
  非法字节序列被替换成 U+FFFD，实测 `strlen(substr("中",2,1)+substr("中",1,1))`
  解释器 9 / 原生 3。现全部改为字节级。
- **用户函数与内建同名时永远不会被调用**：`--no-native` 报宿主能力错误、原生路径
  静默走宿主实现（两条路径结论不同）。现用户函数优先于同名内建。
- **局部 struct 字段默认值**：`MALLOC` 并不清零，此前「全零」只是堆恰好干净；
  现于函数序言显式清零。
- **AOT 临时目录**：清理失败不再静默（记 warning 并给出残留绝对路径与手动删除命令）；
  每次构建前清扫超过 6 小时的 `.aotbuild-*` / `.aotprobe-*`；
  新增 `[tool.setuptools.exclude-package-data]` 使残留不再进 wheel。

### 变更 (Changed)

- **无法自洽的 struct 写法改为编译期报错**（原先静默算错）：多维 struct 数组
  `P ps[2][3]`、struct 数组字段 `struct Bag { P items[3] }`、跨 struct 类型赋值
  `P p; Q q; p = q;`、把 struct 写进标量槽 `int a[2]; a[0] = p;`。
- `tests/test_keyboard.py`、`tests/test_p0_fixes.py` 由 `tmp_path` 改用 `workdir` 夹具，
  受限沙箱下不再出现 5 个 setup 阶段 `ERROR`。
- 新增跨库集成护栏 `tests/test_all_libs_together.py`：31 个纯 CIN 库同时 import 并各调用一个接口。

---

## [5.6.0] - 2026-09-27

一次以「静默错误清零 + 安全加固」为主的修复发布，落地 `docs/SUGGESTIONS_NEXT.md`
第一轮评审的全部 P0/P1 项。所有语义修复均同步 Python 解释器与 Go 原生 VM 两条路径，
并新增 25 个回归测试（`tests/test_p0_fixes.py`）；同时新增**键盘输入监听**宿主能力
（非阻塞轮询）与键盘场景的**顺序实时输出**、终端输入缓存兼容。

### 修复 (Fixed)

- **`enum` 末成员无尾逗号解析失败**：`expect(RBRACE)` 前未跳过换行导致
  `enum Color { RED, GREEN = 5 }` 报 `Expected RBRACE but got NL`。
  Python 编译器与 Go 编译器同步修复。
- **`input()` 真实现**：此前恒编译为 `MOV x0, 0`，任何输入都返回 0。现编译为
  `IN` 指令：解释器从 `input_buffer` / 标准输入逐行读取（非法行返回 0），
  Go 原生 VM 在缓冲耗尽后回退标准输入；CLI 启动时预读管道 stdin，
  管道喂入（`echo 42 | ...`）与交互输入均可用。
- **`substr` / `indexof` 统一字节语义**：此前按字符索引，与 `strlen` / `s[i]`
  的字节语义不一致，非 ASCII 字符串算错下标。现与 Go 侧一致按 UTF-8 字节切片/查找。
- **`sqrt` / `pow` 数学域错误对齐 NaN**：解释器此前对 `sqrt(-1.0)` 抛 CPython
  `ValueError`，与 Go 路径（返回 NaN）不一致。现统一返回 NaN
  （IEEE-754 允许同一 NaN 有多个位模式，不做精确位断言）。
- **CLI 编码兜底**：Windows GBK 控制台下输出非 ASCII 即崩，`main()` 入口对
  stdout/stderr 强制 `reconfigure(encoding='utf-8', errors='replace')`。
- **Go 编译器无法构建**（既有）：`genRangeFor` 的 `elemType` 参数误声明为
  `*Node` 导致整个 compiler 包编译失败，改回 `*Type`；同步修正两个从未跑通的
  Go 测试（range-for 标签前缀、enum 全局初始化器用例的期望值）。

### 安全 (Security)

- **`--sandbox` 真实现**：此前为空壳。现拦截全部宿主能力 SYS 调用
  （`AUDIOPLAY=39` 起的文件/网络/桌面/进程类），并强制放弃原生 DLL 路径
  回退解释器执行，保证拦截无旁路。
- **条件断点白名单求值**：`debugger` 的断点条件此前直接 `eval`，远程调试端口
  可执行任意代码。现以 AST 白名单（字面量/寄存器名/算术比较/布尔逻辑）
  校验后受限求值，拒绝 Call/Attribute/Subscript/推导式等一切可执行语法，
  条件长度上限 512 字符。

### 加固 (Hardened)

- **JIT 栈保护补齐**：PUSH 生成代码补栈溢出检查（栈顶与堆区相撞即报错），
  POP 补栈下溢检查，与解释器 / 原生 VM 对齐。
- **汇编器非法数字字面量报错**：`0x_`、`0b__` 等残缺字面量此前静默求值为 0，
  现编译报错。

### 新增 (Added)

#### CIN 语法

- **`enum` 枚举**：`enum Color { RED, GREEN = 5, BLUE }`。成员是**编译期整数常量**，
  未显式赋值时自动递增（首个成员从 `0` 起）；`= <整数常量表达式>` 支持
  `+ - * / % << >> & | ^` 与一元 `-` / `~`，可引用**先前已定义**的成员。
  枚举类型名等价于 `int`（`Color c = BLUE`），成员可用于表达式、全局初始化与 `case` 标签；
  成员只读，赋值报 `Cannot assign to enum member: X (constants are read-only)`。
- **范围 for**：`for (int v : arr)` 遍历定长数组元素（元素可为标量 / `string` / struct），
  支持 `break` / `continue`。被遍历对象必须是定长数组：`int[]` 指针形式报
  `range-for requires a fixed-size array`，多维数组报
  `range-for over multi-dimensional arrays is not supported`（改用下标循环）。
- **`for` 初始化子句支持赋值**：`for (i = 0; i < n; i = i + 1)` 现在与类型声明一样合法。
- **`switch` 增强**：`case 1, 2, 7..9:` —— 逗号分隔的单值与**闭区间**范围可混用（含负数），
  仍是 C 的贯穿语义；范围要求 `lo <= hi`，否则报 `Empty case range: lo..hi`。
- **转义扩展**：`\xH` / `\xHH` 写入**原始字节**（`"\xE4\xB8\xAD"` 即 `"中"` 的 UTF-8 三字节）、
  `\uHHHH` / `\UHHHHHHHH` 按 **Unicode 码点**解析并以 UTF-8 编码写入；新增 `\a \b \f \v`
  （字符字面量同样支持这四个）。`\u` / `\U` 位数不足或码点越界都有明确报错；未知转义保持原样。
- **多参数 `print` / `println`**：`println("a=", a, " b=", b)` 依次输出、**不加分隔符**；
  `println()` 输出空行；单参数行为不变。

#### 宿主 API（36 个，全部 Go 原生实现）

- **路径与文件系统**：`path_join` `path_basename` `path_dirname` `path_abs`（string，路径分隔符随平台）、
  `file_copy` `file_move` `dir_remove`（递归删除）`chdir`（int，`0`/`-1`）、
  `is_dir`（`1`/`0`）、`file_mtime`（Unix 秒 / `-1`）、`temp_dir`（string）。
- **时间与系统**：`time_ms`、`sleep_ms`（单次上限 10 分钟 / 600000 ms）、`cpu_count`、
  `arch_name`、`mem_info`（JSON `{"total_kb":N,"free_kb":M}`，未知平台为 0）、`is_android`。
- **网络**：`http_get` / `http_post`（返回响应体，失败空串；15 秒超时、8 MiB 上限）、
  `download`（`0`/`-1`；非 2xx 算失败，落盘上限 256 MiB）。
- **编码与哈希**：`sha256`（十六进制小写）、`base64_encode`、`base64_decode`（非法输入空串）。
- **桌面集成**（Termux 优先，再按平台分发，命令缺失即优雅失败）：`clipboard_get` / `clipboard_set`、
  `notify`、`open_url`。Windows 用 PowerShell `Get-Clipboard` / `cmd /c clip`、`Wscript.Shell.Popup`
  （10 秒自动消失）、`cmd /c start`；Linux 用 `wl-paste` / `xclip` / `xsel`、`notify-send`、`xdg-open`；
  macOS 用 `pbpaste` / `pbcopy`、`osascript`、`open`；Android/Termux 用 `termux-clipboard-*`、
  `termux-notification`、`termux-open-url`。
- **Android / Termux 扩展**（非 Android 环境一律优雅失败）：`android_intent`（`am start`，Termux 下回退
  `termux-am`）、`termux_call`、`termux_share`、`termux_torch`、`termux_volume`、`termux_brightness`、
  `termux_camera_photo`、`termux_fingerprint`、`termux_sensor`。
- **`os_name()` 说明更新**：除 `"windows"` / `"darwin"` / `"linux"` 外，Android 原生构建返回 `"android"`。

#### 键盘输入监听（SYS 116..118，非阻塞轮询）

- **`key_hit()` / `get_key()` / `key_flush()`**：面向游戏循环 / TUI 的非阻塞键盘轮询，
  核心实现全部由 Go 原生引擎承担（纯标准库，零第三方依赖）。
  - `key_hit()` -> `1` 有待读按键 / `0` 无；
  - `get_key()` -> 取出一个键码，无按键返回 `-1`；`0..255` 为原始字节
    （Ctrl+字母 = 字母 & 0x1F，监听期间 Ctrl+C 不再终止程序），
    方向键 / Home / End / PgUp / PgDn / Ins / Del 映射为 `1001..1010`，
    F1..F10 映射为 `1021..1030`（Unix 转义序列与 Windows 扫描码在引擎内统一解码）；
  - `key_flush()` -> 清空键盘输入缓冲。
- **平台实现**：Windows 用 msvcrt `_kbhit`/`_getch`；Linux / macOS / Termux 用
  termios 原始输入（只关行缓冲 / 回显 / Ctrl+C 信号，保留输出处理，
  `println` 不受影响）；程序退出自动恢复终端设置（幂等，覆盖所有执行出口）。
- **终端缓存兼容**：激活监听时清空控制台输入残留（Windows `FlushConsoleInputBuffer` /
  Unix 非阻塞排空）；Windows 启用前先以 `GetConsoleMode` 校验 stdin 为控制台，
  管道 / 重定向的判定与非 Windows 一致。
- **顺序输出（禁止一股脑输出）**：真实终端下激活监听时，原生引擎先把已缓冲输出
  落到终端，之后逐条直写 stdout 实时可见 —— "提示 → 等按键 → 反馈"顺序正确；
  非终端环境（管道 / 重定向 / 测试捕获）保持"缓冲 + 结束回传"不变。
- **非终端环境优雅失败**：`key_hit` 恒 `0`，`get_key` 恒 `-1`，不阻塞、不报错。
- **`codecin/lib/key.cin` 标准库**：`enum Key` 键码常量（`K_UP`..`K_F10`、
  `K_ESC` `K_ENTER` `K_TAB` `K_BACKSPACE`）+ `k_ctrl`（Ctrl 组合键码）+
  `k_is_special`（扩展键码判定）+ `key_wait`（10ms 轮询阻塞等一键）。
- 三个内建同时注册进 Python 编译器 `HOST_BUILTINS` 表；纯解释路径
  （`--no-native`）调用报 `require the native Go runtime`（与全部宿主 API 一致），
  `--sandbox` 同样拦截；`cpu.py` 宿主能力判定由编号区间改为
  `>= AUDIOPLAY` 下界，未来新增宿主 SYS 不再漏判。

### 文档 (Docs)

- `docs/CIN_GUIDE.md`：新增「enum 枚举」「范围 for」「转义序列」小节，`switch` 增加多值/范围 case，
  `for` 说明 init 赋值，`print`/`println` 改为多参数签名；宿主能力新增 6 个分组的 API 表
  （路径与文件系统 / 时间与系统 / 网络 / 编码与哈希 / 桌面集成，含各平台机制对照表 / Android-Termux 扩展）、
  限制与常见错误同步。
- `docs/language/`：`types.md`（新增 enum 类型）、`control-flow.md`（范围 for、case 范围）、
  `lexical.md`（转义表、关键字、续行运算符 `..`）、`strings.md`、`builtins.md`、`host-abilities.md`
  （网络 / 编码 / 桌面 / Android 分组与能力矩阵）、`errors.md`、`arrays.md`、`variables.md`、`index.md` 同步。
- `docs/beginner/`：`cheatsheet.md`、`ch11-io-host.md`（新增网络、编码与哈希、桌面集成、路径与文件管理、
  时间与系统、Android/Termux 扩展小节）、`ch04-conditions.md`、`ch05-loops.md`、`index.md` 同步。
- `misc/vim/syntax/cin.vim`：`enum` 加入类型高亮，36 个新宿主内建加入 `cinBuiltin`。
- `docs/CIN_GUIDE.md`：新增「宿主能力: 键盘输入监听（非阻塞轮询）」分节
  （键码约定表 + 游戏循环示例 + 平台实现与输出行为说明），官方标准库清单收录 `key.cin`。
- 修正 `input()` 的过时描述（`docs/language/builtins.md`、`beginner/ch02-variables.md`、
  `ch11-io-host.md`、`ch12-debug.md`、`cheatsheet.md`、`projects.md`）：
  自本版起 `input()` 已真实现（读一行标准输入，非法行 / EOF 返回 `0`），
  相关章节与避坑清单同步为实际行为；`cheatsheet.md` 的 `sqrt(-1)` 条目
  同步为"两条路径一致返回 NaN"。
- 本版宿主 API 均为 **Go 原生引擎实现**：纯解释路径（`--no-native`）调用会报
  `host builtins (GUI/audio/system/Termux) require the native Go runtime`；
  它们具备真实文件与网络权限，请只运行可信脚本。

---

## [5.5.3] - 2026-09-26

以「消除静默算错地址」为主线的一次修复发布：两个会**读错/写错内存且不报错**的
代码生成缺陷，配套文档站独立与 CI 适配。

### 修复 (Fixed)

#### 嵌套下标算错基址（静默读写错误内存）
- **`A[B[i]]` 一类的嵌套下标把外层基址弄丢**。编译器约定是"任何跨子表达式存活
  的临时值都存栈"，但 `_gen_index` 把数组/字符串基址暂存在 `x3` 才去求下标；
  内层下标自己也要用 `x3` 存基址，于是外层 `ADD` 用的是**内层数组的基址**：
  `A[B[i]]` 被算成 `&B[0]`，读取静默得到错值、赋值静默写到别的变量内存上
  （不越界、不报错）。实测 11 个用例里 10 个算错。
  现在基址改为入栈（`PUSH`/`POP`），Python 与 Go 两个编译器同步修复。
- **同类缺陷一并修掉**：`_gen_assign` 把待写入的值放在 `x2` 之后才求左值地址
  （`A[f(i)] = v` 会存错值）；`gen_init_2d_literal` 把行指针数组 `x4`、当前行
  `x5` 跨元素表达式存活（`int[][] m = {{g(1), g(2)}, ...}` 元素含函数调用时写错行）。
  两处均改为求值前入栈。

#### 浮点下标被当成字节偏移
- **`G_C[(lo + hi) / 2]` 抛 `address 379800000000000 out of bounds`**
  （issue #1）。`/` 恒为浮点除法，所以下标类型是 float，而 `_gen_index` 是唯一
  漏掉"int 上下文隐式截断"的地方：float 的 IEEE-754 位模式被直接当作字节偏移
  乘 8（249.5 的位模式 × 8 = `0x0379_8000_0000_0000`，正是报告里那个恒定高位
  `0x3798`）。标准 Hoare 快排因此完全无法运行。现在数组与字符串下标都会先按
  与 `int x = 1.9` 一致的规则向零截断，且截断发生在边界检查之前。

### 变更 (Changed)

- **文档站迁至独立仓库** [Code-CIN-Docs](https://github.com/ByUsiStudio/Code-CIN-Docs)：
  本仓库不再内嵌 `docs/` 子模块（`.gitmodules` 不再使用），README 相应改为单独克隆；
  ISA 指令表文档一致性由文档仓库自己保证（`script/gen_isa_docs.py` 保留为生成器）。
- **CI 适配 Node 20 下线**（GitHub 于 2026-09-23 移除 Node 20 运行时）：工作流里
  全部动作升级到 Node 24 版本 —— `checkout@v6`、`setup-python@v7`、`setup-go@v7`、
  `upload-artifact@v7`、`download-artifact@v7`、`softprops/action-gh-release@v3`。
- **修复 `release.yml` 的非法工作流**：4 个 checkout 步骤各写了两个 `with:` 键，
  GitHub 会判 `Invalid workflow file`（发布流程此前根本跑不起来）。同时移除所有
  `submodules: recursive` 与已失效的文档一致性检查步骤。
- **`requirements-dev.txt` 补 `PyYAML`**：`tests/test_workflows.py` 用
  `pytest.importorskip('yaml')`，缺依赖时整块门禁被静默跳过 —— 上面那个重复键
  错误就是这样漏过 CI 的。该文件现在还会检测**同层重复键**（PyYAML 默认静默
  后者覆盖前者）。
- **`.gitignore`/leak-check 排除表**补 `.gotmp`、`.gocache`、`pytest-cache-*`
  （都是记录在案的临时/构建目录）；`MANIFEST.in` 去掉已不存在的 `docs/` 条目。

### 测试 (Tests)
- 新增 `tests/test_nested_subscript_codegen.py`：17 个嵌套下标用例 × 解释器/JIT/
  原生三条路径，另有"写 `A[B[i]]` 不得触碰 `B` 的内存"用例；回退修复后 52 条中
  46 条失败。
- `codecin/native/compiler/compile_test.go` 新增同类 Go 侧用例（编译后直接在
  Go VM 中执行）。

---

## [5.5.0] - 2026-09-24

以「Python 只做 CLI、Go 是唯一实现」为主线的架构收敛，配套标准库打包修复与 AOT 依赖加固。
详见 [第二轮更新建议](docs/SUGGESTIONS_NEXT.md)。

### 新增 (Added)

- **原生库改为"安装时编译"**：PyPI 包**不再携带任何预编译库**（`package-data` 与
  `MANIFEST.in` 都移除了 `*.dll/*.so/*.dylib`）。`setup.py: BuildPyWithNative`
  在构建时调用 `codecin/native/build.*` 用**用户机器的 Go 工具链**现场编译，
  并把产物单独拷进安装目录 —— 所以 `pip install codecin`（sdist）装完即带原生加速。
  `build.sh`/`build.bat` 相应改为**只发布 sdist**：若同时发布 wheel，pip 会优先装
  wheel 而不执行构建，用户就拿不到原生加速。没有 Go 的用户可从 Release 下载预编译库。
- **原生库新增 ARM64 目标**：Release 现在为 **五种平台组合**构建 c-shared 库 ——
  linux/amd64、**linux/arm64**（`ubuntu-24.04-arm`）、darwin/amd64、darwin/arm64、
  windows/amd64。
  资产名带 `平台-架构` 后缀（如 `libcodecin_native-linux-arm64.so`）：
  此前各平台产物同名，`release` 汇总时会互相覆盖，只剩最后一个。
- **产物架构校验**：每个原生库构建后都用 `go version -m` 读出真实的 `GOOS`/`GOARCH`
  并断言与资产名一致，杜绝把错架构的库以 arm64/x64 的名义发出去。
- **原生库查找支持架构专属名**：`codecin/native.py: _lib_candidates` 现在按
  **架构专属名 → 通用名** 的顺序查找，同目录下同时存在两种架构的库时会优先选本机的那个。

### 变更 (Changed)

- **`get_engine` 不再因原生库 ABI/符号不符而中断运行**：此前只捕获 `OSError`，
  旁边放一个旧版或架构不符的库会抛 `AttributeError` 并让整个运行崩掉（哪怕
  `native.py` 承诺过"加载失败自动回退纯 Python"）。现在同时捕获 `AttributeError`，
  逐候选继续尝试，全部失败时记一条 warning 再回退。
- **Go 侧不再提供 CLI**：删除 `codecin/native/cmd/codecin/`（独立 Go CLI）、`codecin/native/tmpdump/`
  与仅供 CLI 调用的 `codecin/native/aot/build.go`。语言实现仍在 Go 侧
  （CIN 编译器、字节码 VM、CROM、AOT stub），但**只以库的形式存在**；
  CI 新增门禁断言 `codecin/native/` 下不存在 `package main`。
- **唯一 CLI 入口是 Python**：`python cpu.py` / 安装后的 `codecin` console script。
- **内置标准库迁入包内**：`lib/` → `codecin/lib/`，并通过
  `[tool.setuptools.package-data]` 与新增的 `MANIFEST.in` 进入 wheel/sdist —— 修复
  「`pip install codecin` 之后所有 `import "lib/*.cin"` 直接编译失败」的问题。
- **CIN import 解析规则 (B3)**：
  - `import "./x.cin"` / `import "../x.cin"` —— 相对**当前 .cin 文件**所在目录；
  - 其余任何形式（`import "x.cin"`、`import "lib/x.cin"`）—— 直接解析到
    **codecin 内置标准库** `codecin/lib/`（`lib/` 前缀保留为兼容写法）。
  仓库内示例与测试已统一为裸名字形式。
- **AOT 依赖检查与嵌入**：`--build-exe` 现在会先解析 import 闭包做依赖完整性检查
  （缺失/循环引用报 `AotError` 而不是等到 `go build` 失败），把依赖清单打印出来，
  并在编译期把依赖库全部展开嵌入产物；数据段越界不再静默丢弃，而是报错并提示
  `--mem-size`。Windows 目标未带 `.exe` 的输出路径会自动补上后缀。
- **发布与 CI**：移除 `release.yml` 的 Go CLI 构建矩阵；原生库资产补上架构维度
  （macOS x64/arm64）并使用与本地一致的静态链接参数；`workflow_dispatch` 现在
  会 checkout 输入 tag；新增 `dist` 作业断言 wheel/sdist 内含 19 个内置标准库模块
  并实际安装后跑一个使用标准库的程序；CI 补 `timeout-minutes` 与 `permissions`，
  覆盖率合并为一次运行并设 `--cov-fail-under=70`。
- **移除旧的安装/打包脚本**：`install.sh` / `install.ps1` / `codecin.spec` /
  `codecin_linux.spec` / `build_win.bat` 已删除，相关文档同步更新为 pip 安装路径。

### 修复 (Fixed)

- `codecin --help` 的首行版本号长期停留在 `Code CIN v5.3`，现直接取
  `codecin.__version__`（此前是全仓唯一残留的版本串）。
- `--build-exe` 在程序文件不存在时抛裸 `FileNotFoundError` traceback，现在与普通路径
  一样给出 `Build Error` 面板。
- `--build-exe` 传给 `build_program` 的显式输出路径在 Windows 上不再产生无法执行的
  无扩展名文件。

---

## [5.4.2] - 2026-09-13

以「消除静默错误 + 工程可信度」为主线的一次修复与加固，详见
[优化建议报告](docs/SUGGESTIONS.md)。测试从 158 项增至 413 项（Python）+ 2 个 Go 测试包。

### 修复 (Fixed)

#### 会静默产生错误结果的缺陷
- **汇编器把十六进制立即数的尾字母 `F` 当类型后缀吃掉**：`#0x1F` 曾被解析成 `1`、
  `#0xABCDEF` 成 `703710`、`#0xFF` 直接抛异常。改为先判进制再剥后缀（`assembler.py`）。
- **Go `genSwitch` 负 case 永远匹配不上**：旧实现用 `-1` 当 default 哨兵并跳过 `raw < 0`，
  于是 `switch(x){case -1:...}` 走 default（Python 侧正确）。改为按无符号位模式比较。
- **Go `genSwitch` 非常量 case 造成标签错位**：旧实现遇到求值失败的 case 只 `continue`
  不补标签，导致后续 case 的标签贴到别人的语句体上（静默错误分派）；现在与 Python 一致报编译错误。
- **`switch` 内 `continue` 泄漏选择器栈槽**：两端都绕过 `ADDI SP,SP,8`，每轮迭代漏 8 字节、
  长循环必然栈堆碰撞。现在 continue 先弹出选择器再跳转。
- **Go 代码生成大面积静默吞错**：`println(foo())` 输出 `0`、`~1.5` 输出 float 位模式、
  `s += "b"` 静默无操作、未定义变量/成员访问/越界下标/浮点取模等都产出静默错误的字节码。
  引入粘性错误通道 (`compiler.err` + `failf`)，在 `Compile` 末尾统一返回编译错误，文案对齐 Python。
- **内置函数缺参数导致崩溃**：`sqrt()`、`substr("a",1)` 在 Go 侧 panic、Python 侧抛裸 `IndexError`；
  两端统一为 `CompilerError`，并新增参数个数表。
- **步数用尽伪装成正常结束**：原生 VM 返回 `StatusDone`、解释器只 warning 后 break，进程仍以 0 退出。
  现在两端都报 `instruction limit reached`，CLI 退出码为 1。
- **数值字面量**：`0xFFu`/`42u`/`1.5f` 在 Python 侧抛裸 `ValueError`（Go 侧十六进制正确、十进制报错）；
  十进制超出 64 位范围时 Python 静默截断、Go 报错。两端现在行为一致，越界一律报错。
- **带 UTF-8 BOM 的源文件 `import` 静默失效**（Windows 编辑器常见），两端均已修复。
- **CROM 解压无上限（zip bomb）**：65KB 的合法文件可解出 64MB+；Python 侧还无条件下按旧版
  裸格式加载任意文件（如 `NOTACROMFILE`）。两端统一上限为 `mem_size + 4MiB` 并校验头部自洽。
- **原生库信任不可信字节码头部**：`count` 直接用作 `make` 容量（13 字节输入可触发 137GB 预分配）、
  版本字节与参数个数从不校验（越界 panic）。现在解码阶段一次性拒绝。
- **VM 输出无上限**：新增 16 MiB 输出上限，超限报错；HTTP 下载与本地资源读取同样加上限。

### 性能 (Performance)

- **原生路径不再逐条记账**：`_apply_native_state` 曾按指令数在 Python 里循环调用
  `record_instruction`（且算出的直方图随即被 `clear()` 丢弃）。改为 O(1) 批量写入：
  62 万条指令的基准从 ~838ms 降到 ~14ms（约 60 倍），吞吐 0.4M → 45M instr/s。
- **解释器快路径**：无断点/单步/JIT/追踪/节流时走紧凑循环，解释执行提速约 1.15x。

### 新增 (Added)

- **AOT 静态编译: 编译成独立可执行文件 (Windows / Linux / macOS)**：
  `codecin program.cin --build-exe app` 或 `codecin build program.cin -o app`，
  支持 `--target OS/ARCH` 交叉编译（windows/amd64|arm64、linux/amd64|arm64、darwin/amd64|arm64）。
  产物内嵌 UCBC 字节码与初始内存镜像，由内置 Go VM 执行，**不依赖 Python、Go 工具链、
  libc 或任何动态库**（`CGO_ENABLED=0`，Linux 产物无 `PT_INTERP`）；入口 shell 模板由
  Go 与 Python 两侧共用（`codecin/native/aot/stub_main.go.txt`）。
- **官方标准库新增 6 个模块**（`lib/`，共 19 个）：
  `bits.cin`（位运算/popcount/clz/ctz/循环移位/位域）、`stat.cin`（顺序统计量：中位数/
  众数/百分位/直方图/方差）、`hash.cin`（djb2/FNV-1a/sdbm/整数混合/桶映射）、
  `validate.cin`（字符类别判定与安全解析：`val_is_int`/`val_is_ident`/`val_parse_int`）、
  `matrix.cin`（行主序方阵：加减乘/转置/迹/对称判定/行列式）、
  `queue.cin`（定长环形队列与栈）。
- **编译器产物级差分**：Go CLI 新增 `--dump-bytecode`；`script/diff_go_python.py` 现在先比对
  编译出的 UCBC 字节、再比对 stdout —— `examples/*.cin` 6 个示例（5.6KB~211KB 字节码）**逐字节一致**。
- **Go 侧测试**：新增 `compiler` 与 `engine` 两个测试包（switch 语义、错误通道、字节码校验、
  CROM 往返与 zip bomb、步数上限），CI 以 `-race` 运行。
- **CI `integration` 作业**：真实编译 Go CLI 与原生库后运行全量测试与差分测试，并断言原生库已加载
  （否则红灯，不再静默 skip 约 20 个原生用例）；另加"被 `.gitignore` 吞掉的源码"守卫与 gofmt 门禁。
- **`release.yml`**：打 tag 时校验 tag 与 `codecin.__version__` 一致，构建 5 平台 Go CLI、
  三平台原生库与 sdist/wheel 并发布到 Release。
- **版本单一真源**：`pyproject.toml` 改为 `dynamic = ["version"]`（源自 `codecin.__version__`），
  Go 侧版本由 `script/gen_native_isa.py` 生成并由 CI `--check` 校验；新增 `codecin --version`；
  原生库不再自报与包版本无关的 `1.0`。
- **打包配置**：新增 `[build-system]`、`[project.scripts]`、`[tool.setuptools]`；
  PyInstaller 两个 spec 补上 `lib/`、`misc/vim` 数据文件与平台原生库。
- **`.gitattributes` / `.editorconfig`**：统一 LF（避免 Windows 下生成物被写成 CRLF 导致
  `gofmt -l` 误报与整文件 diff）。
- **ISA 单一真源守卫**：新增测试校验 `ARG_COUNTS`、`stats.latency`、`jit._JIT_OPS`
  与 `Opcode` 表一致（防拼写/漏项漂移）。

### 变更 (Changed)

- **`.gitignore` 重写**：删除 `*cache*` / `*tmp*` 两个会吞掉真实源码的通配
  （`tests/test_cache.py` 曾因此不在仓库中，现已补回）；补齐 `*.so` / `*.dylib` / `*.dll`
  与各类缓存目录。
- **构建产物不再入库**：`git rm --cached codecin/codecin_native.dll` —— 旧产物由
  `9a3087c`（脏工作树）构建却随源码长期提交，用户拿到的二进制与源码不对应。
- **ruff 规则集扩充**：从 `["E9","F63","F7","F82"]`（基本等价于"能否 import"）
  扩到 `E4/E5/E7/E9/F/I/UP/B/SIM/C4`，并清理全部违规。
- **文档修正**：`go.mod` 改为 `go 1.26` 并与 README/BUILDING/安装脚本统一为「Go 1.26+」；
  删除架构图中的 "C++ 生成"；补 `docs/ISA.md` 到文档索引；纠正 `basic.cin 400 行` 等错误陈述；
  Termux 安装脚本不再编译 Go CLI 的真实情况同步到 README/CHANGELOG。

---

## [5.3.0] - 2026-09-11

项目正式重命名为 **Code CIN**，从 Python 优先架构切换为 **Go 优先** 架构。新增完整的 Go 原生 CIN 编译器与独立 CLI，
扩展 CIN 高级语言语法、官方标准库、跨平台宿主能力（2D 画布 / 联网音频 / 系统交互 / Termux API），
并引入 CROM v3 压缩格式、MMU 分页与远程调试服务。

### 新增 (Added)

#### Go 原生工具链
- **Go 版 CIN 编译器** (`codecin/native/compiler/`)：完整的词法分析、类型系统、语法分析器与代码生成，
  与 Python 编译器产物**逐字节等价**：`script/diff_go_python.py` 先比对 `--dump-bytecode` 导出的
  UCBC 字节，再比对程序 stdout（覆盖 `examples/*.cin` 6 个示例）。
- **独立 Go CLI** (`codecin` 命令)：全 Go 链路执行，无需 Python 依赖。
- **字节码中间表示 IR** (`codecin/native/ir/`)：Go 侧 CIN 编译的中间表示定义。
- **一键安装脚本**：`install.sh`（Linux/macOS/Termux）、`install.ps1`（Windows PowerShell）、
  `script/install_termux.sh`（Termux 克隆 + 依赖 + 编译原生库 + 启动器；Termux 上暂不编译 Go CLI）。

#### CIN 高级语言
- **位运算与复合赋值**：`& | ^ ~ << >>` 及 `&= |= ^= <<= >>=`；`idiv()` 整数除法；`s[i]` 字符串单字节读取。
- **内建函数扩展**：`floor / ceil / round / min / max / atoi / trim / ltrim / rtrim`。
- **类型与字面量**：`char / short / long / unsigned` 类型；`0x / 0b / 0o` 与字符字面量；`++ / --` 自增自减；
  类型转换内建函数。
- **控制流**：`break / continue`、`do-while`、`switch / case`、三目运算符。
- **比较运算符作为值表达式**：比较结果可直接用于赋值与运算。
- **模块化 `import`**：行级 `file:line` 定位，支持 DAG 层层引用。

#### 官方标准库 (`lib/`)
新增 13 个标准库模块，覆盖纯 CIN 与宿主能力两类：

| 库 | 主要能力 |
|----|----------|
| `math.cin` | 浮点/整数绝对值、地板、天花板、四舍五入、最值、clamp |
| `str.cin` | 大小写、包含、前缀/后缀、计数、重复 |
| `array.cin` | 求和、最值、查找、计数、反转、填充、复制、下界查找 |
| `sort.cin` | 冒泡/选择/插入/快速排序、有序判定、二分查找 |
| `conv.cin` | 进制转换、填充、字符/整数/浮点解析 |
| `vec.cin` | 向量求和、均值、方差、标准差、点积、归一化、线性插值 |
| `rand.cin` | 范围随机、布尔、浮点、洗牌、选择、概率 |
| `json.cin` | 扁平 JSON 取值（字符串/整数/浮点/布尔/存在判定） |
| `time.cin` | 时间戳、时分秒、毫秒、时长格式化 |
| `io.cin` | 文件读写追加、存在/大小/删除、目录创建/列表、路径处理 |
| `gui.cin` | 2D 画布：颜色、清屏、矩形、柱状图、折线图、网格、保存、显示 |
| `termux.cin` | Termux API：通知、吐司、剪贴板、震动、TTS、短信、电池、定位、WiFi |
| `test.cin` | 断言框架：整数/字符串/近值/真假判定与汇总报告 |

#### 宿主能力 (Host Capabilities)
- **2D 绘图画布**：`canvas / set_color / fill_rect / fill_circle / draw_line / draw_text`，
  `save_png()` 导出 PNG，`show_canvas()` 弹窗预览（新增 `CANVASSHOW` 系统调用）。
- **联网音频**：`audio_play(url) / audio_stop / audio_volume / audio_wait`（HTTP 下载 + WAV 播放）。
- **跨平台系统交互**：`file_read / file_write / file_append / file_exists / file_delete / file_size`、
  `mkdir / dir_list`、`exec / exec_output`、`getenv / setenv`、
  `os_name / hostname / username / cwd / home_dir`（Windows / Linux / macOS）。
- **Termux API 支持**：通知、吐司、剪贴板、电池、震动、TTS、定位、WiFi、对话框、短信。

#### 运行时与基础设施
- **CROM v3 格式**：zlib 压缩 + CRC32 校验 + 元数据头，Go/Python 双实现。
- **MMU 分页** (`--mmu`)：identity 页表，未映射页触发缺页错误；页表可持久化到 CROM v3。
- **远程调试服务** (`--debug-server <port>`)：TCP 换行文本协议，支持 step / continue / break / regs / mem / history。
- **确定性执行** (`--seed`)：随机种子固定输出。
- **反汇编** (`--disasm`)：.bin / UCBC 反汇编为文本清单。
- **数组越界检查** (`--bounds-check`)：CIN 数组运行时越界检测。

#### 示例与测试
- 新增示例：`control_flow.cin`、`literals_types.cin`、`modules_demo.cin`、`bitwise_builtins.cin`、
  `stdlib_demo.cin`、`system_interaction.cin`、`asm_constants.asm`。
- 新增测试：`tests/test_libs.py`（标准库全覆盖）、CIN 宿主能力测试、Go CLI 集成测试、三路径一致性测试。
- Vim 语法高亮：`misc/vim/` 下 `.cin` / `.asm` 语法与文件类型检测。

### 变更 (Changed)

- **架构切换**：从 Python 优先改为 Go 优先，Go 原生库接管字节码 VM、CROM 与 CIN 编译器；
  Python 保留为 CLI 壳与回退路径（原生库缺失时自动降级纯 Python）。
- **项目重命名**：UCPU → Code CIN，包结构 `codecin/`，版本号升至 5.3.0。
- **原生 VM 指令集扩展**：新增 `ASR`（算术右移，保留符号）等指令的原生实现支持。
- **日志系统统一**：全线日志与错误输出基于 `rich`（彩色表格、面板、traceback），`--debug` 模式提供
  逐指令 / 寄存器 / 内存 / 栈 / 缓存的超详细追踪。
- **CLI 参数管理**：改用 `argparse` 统一管理命令行参数。
- **原生引擎重构**：`codecin/native/engine/` 代码结构与导出接口优化。

### 修复 (Fixed)

- 原生 VM `LW` 指令符号扩展与地址检查。
- 原生 VM 缺失 `ASR` 指令导致算术右移输出截断的问题。
- Go 编译器数值处理逻辑修复。
- `stdlib_demo.cin` 二分查找测试用例预期结果修正。
- 原生运行时错误处理：同步状态并抛出异常。
- 汇编器数据标签在程序编码期间的传递问题。

---

## [5.2.0]

### 新增 (Added)

- 远程驱动式调试功能与 `--debug-server` 服务。
- MMU 分页支持 (`--mmu`) 与 CROM v3 MMU 页表持久化。
- `import` 模块化与行级 `file:line` 定位。
- 字符串原语与 `lib/` 标准库初版。
- `--seed` 确定性执行、`--disasm` 反汇编、CIN `assert` 与越界检查。
- CIN 控制流（break/continue/do-while/switch/case/三目）、运算符、类型系统与内建函数扩展。
- 汇编器 `.equ` 与表达式支持，示例与编辑器语法文件。
- GitHub Actions CI 工作流（多 Python 版本、ruff、Go 原生库编译校验）。
- 指令集文档自动生成脚本 `script/gen_isa_docs.py` 与 `script/gen_native_isa.py`。

### 变更 (Changed)

- 测试/CI/argparse/打包/断点/调试器拆分/自动注册/内存保护/ISA 同步/原生单源等十项审查建议落地。
- 日志与控制台模块迁移至 `rich` 库，新增全链路调试日志与富控制台美化。
- Windows 打包脚本重构，使用 spec 文件并瘦身。

### 修复 (Fixed)

- CIN 标签操作数编码问题。
- Go 结果缓冲区偏移 panic。
- FCMP 指令 mask64 使用问题。
- 未知 SYS 号处理。

---

## [5.1.0] 及更早

- UCPU 模拟器完整工具链初始化（解释执行 / JIT / Go 原生三路径）。
- 模块化 Python 包结构（`codecin/`：硬件层、核心组件、加速工具）。
- Go 原生库（`codecin/native/`）：字节码 VM、CROM 打包解压。
- CROM 压缩格式（zlib）与 .bin 字节码编译。
- CIN / PL / ASM 三语言支持，Base / ARM64 / RISC-V / FP / Vector 指令集。
- LRU 缓存系统、性能分析、交互式调试器。
