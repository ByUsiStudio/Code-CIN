package mc

// 机器码后端的宿主信息功能号 (SYS 93-96): cpu_count / arch_name / mem_info /
// is_android。
//
// 以前这四个在**四个目标上都没有实现**, 于是 `--native` 编出来的程序一碰
// `cpu_count()` 就在编译期报「暂不支持指令: SYS 93」。这里先补 Windows:
// 语义与引擎 (engine/system.go) 对齐, 能用真实执行验证。
//
// Linux / AArch64 两个后端仍缺 (见 docs/runtime/targets.md 的功能号矩阵)。
//
// .data 布局: 低区 0x000-0x4FF 是寄存器组/标志/堆顶/stdout/临时槽,
// 0xE000 起是 IR 静态数据。本文件用 0x500-0x5FF 这段空闲区放常量和
// MEMORYSTATUSEX, 由 winImageData 写入初值。

const (
	// winArchNameOff: `arch_name()` 返回的字符串。故意与引擎的 runtime.GOARCH
	// 一致 ("amd64"), 而不是 "x86_64" —— 机器码路径与默认路径必须给出同一个值。
	winArchNameOff = 0x500
	// winMemStatusOff: MEMORYSTATUSEX (64 字节)
	winMemStatusOff = 0x520
	// 拼 mem_info JSON 用的固定片段。
	winMemTotalOff = 0x580 // `{"total_kb":`
	winMemFreeOff  = 0x590 // `,"free_kb":`
	winMemCloseOff = 0x5A0 // `}`
	// 取内存信息失败时的整串返回值 (与引擎的兜底值一致)。
	winMemZeroOff = 0x5B0 // `{"total_kb":0,"free_kb":0}`

	// readline (SYS 131) 的行缓冲状态: 缓冲区指针 / 已读长度 / 当前行起点。
	winLineBufOff = 0x4B0
	winLineLenOff = 0x4B8
	winLinePosOff = 0x4C0

	// winArchNameText 与引擎 runtime.GOARCH 对齐。
	winArchNameText = "amd64"
	winMemZeroText  = `{"total_kb":0,"free_kb":0}`
)

// MEMORYSTATUSEX 里两个需要的字段偏移。
const (
	winMemTotalPhys = 8  // ullTotalPhys
	winMemAvailPhys = 16 // ullAvailPhys
)

// winHostInfoSyscall 分发 SYS 93-96; handled=false 表示不归本文件管。
func (e *Encoder) winHostInfoSyscall(nr int64) (handled bool, err error) {
	switch nr {
	case 93:
		return true, e.winCpuCount()
	case 94:
		return true, e.winArchName()
	case 95:
		return true, e.winMemInfo()
	case 96:
		return true, e.winIsAndroid()
	}
	return false, nil
}

// winCpuCount: SYS 93 -> 逻辑处理器数。
//
// GetActiveProcessorCount(ALL_PROCESSOR_GROUPS) 而不是 GetSystemInfo:
// 后者只报当前处理器组 (最多 64), 64 核以上的机器会被截断。
func (e *Encoder) winCpuCount() error {
	e.raw(0xB9) // mov ecx, ALL_PROCESSOR_GROUPS (0xFFFFFFFF)
	e.imm32(-1)
	if err := e.callIAT("GetActiveProcessorCount"); err != nil {
		return err
	}
	e.raw(0x89, 0xC0) // mov eax, eax (32 位返回值零扩展)
	e.storeReg(0)
	return nil
}

// winArchName: SYS 94 -> 字符串 "amd64" (与引擎 runtime.GOARCH 一致)。
func (e *Encoder) winArchName() error {
	e.winAllocStrFromAbs(winArchNameVA, 8)
	return nil
}

// winIsAndroid: SYS 96 -> 0。Windows 上永远不是 Android。
func (e *Encoder) winIsAndroid() error {
	e.raw(0x48, 0x31, 0xC0) // xor rax, rax
	e.storeReg(0)
	return nil
}

// winMemInfo: SYS 95 -> `{"total_kb":N,"free_kb":M}`。
//
// 单位与引擎一致 (KB), 取 GlobalMemoryStatusEx 的物理内存总量/可用量。
// 拼串用的是 emitITOA (R0 整数 → 十进制串) + 两段常量; 结果放在 VM 堆上。
func (e *Encoder) winMemInfo() error {
	// dwLength = sizeof(MEMORYSTATUSEX)
	e.raw(0xC7, 0x04, 0x25) // mov dword [abs32], imm32
	e.imm32(winMemStatusVA)
	e.imm32(64)

	e.raw(0x48, 0xC7, 0xC1) // mov rcx, &ms
	e.imm32(winMemStatusVA)
	if err := e.callIAT("GlobalMemoryStatusEx"); err != nil {
		return err
	}

	e.raw(0x85, 0xC0) // test eax, eax
	e.raw(0x0F, 0x84) // je 失败分支
	jZero := e.imm32Pos()

	// 结果缓冲: 64 位数字最长 20 位, 两个数字 + 固定片段远小于 128 字节。
	e.raw(0x48, 0xC7, 0xC0) // mov rax, 128
	e.imm32(128)
	e.storeReg(0)
	e.emitMalloc()
	e.loadReg(0)
	e.storeReg(14) // R14 = 结果 (VM 地址)

	// rdi = r15 + R14 (结果缓冲区的宿主指针, 之后一直作为写游标)
	e.raw(0x4C, 0x89, 0xFF) // mov rdi, r15
	e.loadReg(14)
	e.raw(0x48, 0x01, 0xC7) // add rdi, rax

	e.winCopyAbsStr(winMemTotalVA)
	e.winAppendMemKB(winMemTotalPhys)
	e.winCopyAbsStr(winMemFreeVA)
	e.winAppendMemKB(winMemAvailPhys)
	e.winCopyAbsStr(winMemCloseVA)

	e.loadReg(14)
	e.storeReg(0)
	e.raw(0xE9) // jmp 结束
	jDone := e.imm32Pos()

	// 失败: 返回引擎同款兜底串
	e.patchRel(jZero, len(e.code))
	e.winAllocStrFromAbs(winMemZeroVA, 32)

	e.patchRel(jDone, len(e.code))
	return nil
}

// winCopyAbsStr 把 .data 里的 NUL 结尾常量串追加到 rdi (写游标)。
//
// emitStrCopy 只接受 VM 地址 (内部会再加 r15), 而这里的源是 .data 的绝对
// 地址, 所以单独写一个循环。结束时 rdi 停在写入的 NUL 上, 下一次追加会覆盖它。
func (e *Encoder) winCopyAbsStr(srcVA int32) {
	e.raw(0x48, 0xC7, 0xC1) // mov rcx, imm32 (源地址)
	e.imm32(srcVA)
	loop := len(e.code)
	e.raw(0x8A, 0x11) // mov dl, [rcx]
	e.raw(0x88, 0x17) // mov [rdi], dl
	e.raw(0x84, 0xD2) // test dl, dl
	e.raw(0x0F, 0x84) // jz 结束
	jzPos := e.imm32Pos()
	e.raw(0x48, 0xFF, 0xC1) // inc rcx
	e.raw(0x48, 0xFF, 0xC7) // inc rdi
	e.raw(0xE9)             // jmp loop
	e.imm32(int32(loop - (len(e.code) + 4)))
	e.patchRel(jzPos, len(e.code))
}

// winAppendMemKB 把 MEMORYSTATUSEX 里的字节数换算成 KB 的十进制串, 追加到 rdi。
func (e *Encoder) winAppendMemKB(field int32) {
	e.raw(0x48, 0x8B, 0x04, 0x25) // mov rax, [abs32]
	e.imm32(winMemStatusVA + field)
	e.raw(0x48, 0x31, 0xD2) // xor rdx, rdx (div 的高位)
	e.raw(0x48, 0xC7, 0xC1) // mov rcx, 1024
	e.imm32(1024)
	e.raw(0x48, 0xF7, 0xF1) // div rcx -> rax = KB
	e.storeReg(0)
	e.emitITOA() // R0 = 十进制串 (VM 地址)
	e.loadReg(0)
	e.emitStrCopy() // 追加到 rdi (rdi 停在 NUL)
}

// winAllocStrFromAbs: 把 .data 里的常量串复制到 VM 堆, 结果 VM 地址写进 R0。
//
// 为什么不能直接把 .data 的绝对地址返回给 CIN: **CIN 侧看到的字符串一律是
// VM 偏移**, 宿主地址 = r15 + 偏移。PRINT_STR / strlen 等 SYS 会自己再加一次
// r15, 直接给绝对地址会被当成偏移再加一遍, 表现就是打印出空串。
// (机器码里的文件路径走的是另一套约定 —— 那些 SYS 直接拿宿主指针调 Win32 API。)
func (e *Encoder) winAllocStrFromAbs(srcVA int32, size int32) {
	e.raw(0x48, 0xC7, 0xC0) // mov rax, size
	e.imm32(size)
	e.storeReg(0)
	e.emitMalloc()
	e.loadReg(0)
	e.storeReg(14) // R14 = 结果 (VM 地址)

	e.raw(0x4C, 0x89, 0xFF) // mov rdi, r15
	e.loadReg(14)
	e.raw(0x48, 0x01, 0xC7) // add rdi, rax -> rdi = 结果宿主指针

	e.winCopyAbsStr(srcVA)

	e.loadReg(14)
	e.storeReg(0)
}
