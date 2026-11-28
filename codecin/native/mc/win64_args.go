package mc

// 机器码后端的命令行与标准输入 (SYS 129/130/131):
// arg_count / arg(i) / readline。
//
// 以前这三个在**四个目标上都没有实现**, 于是 `--native` 编出来的程序既拿不到
// 命令行参数, 也没有可用的 readline —— `gostd.cin` 里的 `go_os_args_len` /
// `go_os_args_get` 正是这两条, 所以整个库在 Windows 上编不过。
//
// Windows 侧取命令行用 `GetCommandLineA`, 然后在一段机器码里做**最小分词**:
//
//   * 分隔符是空格与制表符;
//   * 双引号内整体算一个参数, 引号本身不保留;
//   * **不做** 反斜杠转义 (`"a\"b"` 这种 CRT 风格的转义这里不解析)。
//
// 这套规则覆盖了绝大多数真实用法; 做不到的部分宁可行为可预期, 也不要为了
// 少见写法在这里堆一个完整 CRT 分词器。readline 走
// GetStdHandle(STD_INPUT_HANDLE) + ReadFile, 与引擎一样只取一行并去掉行尾。

// winCmdLine: 调用 GetCommandLineA, 结果 (宿主指针) 放进 rcx。
func (e *Encoder) winCmdLine() error {
	if err := e.callIAT("GetCommandLineA"); err != nil {
		return err
	}
	e.raw(0x48, 0x89, 0xC1) // mov rcx, rax
	return nil
}

// winSkipWs: rcx 跳过连续的空格/制表符。
func (e *Encoder) winSkipWs() {
	loop := len(e.code)
	e.raw(0x8A, 0x01) // mov al, [rcx]
	e.raw(0x3C, 0x20) // cmp al, ' '
	e.raw(0x0F, 0x84) // je 前进
	jSpace := e.imm32Pos()
	e.raw(0x3C, 0x09) // cmp al, '\t'
	e.raw(0x0F, 0x85) // jne 结束
	jDone := e.imm32Pos()
	e.patchRel(jSpace, len(e.code))
	e.raw(0x48, 0xFF, 0xC1) // inc rcx
	e.raw(0xE9)             // jmp loop
	e.imm32(int32(loop - (len(e.code) + 4)))
	e.patchRel(jDone, len(e.code))
}

// winSkipToken: rcx 跳过一个参数 (引号内的空格不算分隔符), 结束时指向其后。
func (e *Encoder) winSkipToken() {
	e.raw(0x8A, 0x01) // mov al, [rcx]
	e.raw(0x3C, 0x22) // cmp al, '"'
	e.raw(0x0F, 0x85) // jne 未加引号分支
	jUnquoted := e.imm32Pos()

	// ---- 带引号: 跳到闭合引号之后 ----
	e.raw(0x48, 0xFF, 0xC1) // inc rcx (跳过开引号)
	qLoop := len(e.code)
	e.raw(0x8A, 0x01) // mov al, [rcx]
	e.raw(0x84, 0xC0) // test al, al
	e.raw(0x0F, 0x84) // jz 结束
	qDone := e.imm32Pos()
	e.raw(0x3C, 0x22) // cmp al, '"'
	e.raw(0x0F, 0x84) // je 跳过闭引号
	qClose := e.imm32Pos()
	e.raw(0x48, 0xFF, 0xC1) // inc rcx
	e.raw(0xE9)             // jmp qLoop
	e.imm32(int32(qLoop - (len(e.code) + 4)))

	e.patchRel(qClose, len(e.code))
	e.raw(0x48, 0xFF, 0xC1) // inc rcx (跳过闭引号)
	e.raw(0xE9)             // jmp 结束
	qSkip := e.imm32Pos()
	e.patchRel(qDone, len(e.code))

	// ---- 不带引号: 跳到空格/制表符/NUL 为止 ----
	e.patchRel(jUnquoted, len(e.code))
	uLoop := len(e.code)
	e.raw(0x8A, 0x01) // mov al, [rcx]
	e.raw(0x84, 0xC0) // test al, al
	e.raw(0x0F, 0x84) // jz 结束
	uDone := e.imm32Pos()
	e.raw(0x3C, 0x20) // cmp al, ' '
	e.raw(0x0F, 0x84) // je 结束
	uSpace := e.imm32Pos()
	e.raw(0x3C, 0x09) // cmp al, '\t'
	e.raw(0x0F, 0x84) // je 结束
	uTab := e.imm32Pos()
	e.raw(0x48, 0xFF, 0xC1) // inc rcx
	e.raw(0xE9)             // jmp uLoop
	e.imm32(int32(uLoop - (len(e.code) + 4)))

	e.patchRel(uDone, len(e.code))
	e.patchRel(uSpace, len(e.code))
	e.patchRel(uTab, len(e.code))

	e.patchRel(qSkip, len(e.code))
}

// winCopyToken: 从 rcx 指向的参数复制到 rdi (不含引号), 末尾写 NUL。
// 结束后 rcx 指向该参数之后, rdi 指向写入的 NUL。
func (e *Encoder) winCopyToken() {
	e.raw(0x8A, 0x01) // mov al, [rcx]
	e.raw(0x3C, 0x22) // cmp al, '"'
	e.raw(0x0F, 0x85) // jne 未加引号分支
	jUnquoted := e.imm32Pos()

	// ---- 带引号 ----
	e.raw(0x48, 0xFF, 0xC1) // inc rcx (跳过开引号)
	qLoop := len(e.code)
	e.raw(0x8A, 0x01) // mov al, [rcx]
	e.raw(0x84, 0xC0) // test al, al
	e.raw(0x0F, 0x84) // jz 收尾
	qEnd := e.imm32Pos()
	e.raw(0x3C, 0x22) // cmp al, '"'
	e.raw(0x0F, 0x84) // je 跳过闭引号后收尾
	qClose := e.imm32Pos()
	e.raw(0x88, 0x07)       // mov [rdi], al
	e.raw(0x48, 0xFF, 0xC1) // inc rcx
	e.raw(0x48, 0xFF, 0xC7) // inc rdi
	e.raw(0xE9)             // jmp qLoop
	e.imm32(int32(qLoop - (len(e.code) + 4)))

	e.patchRel(qClose, len(e.code))
	e.raw(0x48, 0xFF, 0xC1) // inc rcx (跳过闭引号)
	e.raw(0xE9)             // jmp 收尾
	qDone := e.imm32Pos()
	e.patchRel(qEnd, len(e.code))

	// ---- 不带引号 ----
	e.patchRel(jUnquoted, len(e.code))
	uLoop := len(e.code)
	e.raw(0x8A, 0x01) // mov al, [rcx]
	e.raw(0x84, 0xC0) // test al, al
	e.raw(0x0F, 0x84) // jz 收尾
	uEnd := e.imm32Pos()
	e.raw(0x3C, 0x20) // cmp al, ' '
	e.raw(0x0F, 0x84) // je 收尾
	uSpace := e.imm32Pos()
	e.raw(0x3C, 0x09) // cmp al, '\t'
	e.raw(0x0F, 0x84) // je 收尾
	uTab := e.imm32Pos()
	e.raw(0x88, 0x07)       // mov [rdi], al
	e.raw(0x48, 0xFF, 0xC1) // inc rcx
	e.raw(0x48, 0xFF, 0xC7) // inc rdi
	e.raw(0xE9)             // jmp uLoop
	e.imm32(int32(uLoop - (len(e.code) + 4)))

	e.patchRel(uEnd, len(e.code))
	e.patchRel(uSpace, len(e.code))
	e.patchRel(uTab, len(e.code))

	// ---- 收尾: 写 NUL ----
	e.patchRel(qDone, len(e.code))
	e.raw(0xC6, 0x07, 0x00) // mov byte [rdi], 0
}

// winArgCount: SYS 129 -> 除去程序名之后的参数个数。
func (e *Encoder) winArgCount() error {
	if err := e.winCmdLine(); err != nil {
		return err
	}
	e.winSkipToken()        // 丢掉 argv[0]
	e.raw(0x45, 0x31, 0xC0) // xor r8d, r8d (计数)

	loop := len(e.code)
	e.winSkipWs()
	e.raw(0x8A, 0x01) // mov al, [rcx]
	e.raw(0x84, 0xC0) // test al, al
	e.raw(0x0F, 0x84) // jz 结束
	done := e.imm32Pos()
	e.raw(0x49, 0xFF, 0xC0) // inc r8
	e.winSkipToken()
	e.raw(0xE9) // jmp loop
	e.imm32(int32(loop - (len(e.code) + 4)))

	e.patchRel(done, len(e.code))
	e.raw(0x4C, 0x89, 0xC0) // mov rax, r8
	e.storeReg(0)
	return nil
}

// winArgAt: SYS 130 -> 第 i 个参数 (i 从 0 开始, 越界/负数为空串)。
func (e *Encoder) winArgAt() error {
	e.loadReg(0)
	e.storeReg(7) // R7 = i

	// i < 0 -> 空串
	e.raw(0x48, 0x85, 0xC0) // test rax, rax
	e.raw(0x0F, 0x88)       // js 空串
	jNegative := e.imm32Pos()

	if err := e.winCmdLine(); err != nil {
		return err
	}
	e.winSkipToken()        // 丢掉 argv[0]
	e.raw(0x45, 0x31, 0xC0) // xor r8d, r8d (当前下标)

	loop := len(e.code)
	e.winSkipWs()
	e.raw(0x8A, 0x01) // mov al, [rcx]
	e.raw(0x84, 0xC0) // test al, al
	e.raw(0x0F, 0x84) // jz 空串 (越界)
	jExhausted := e.imm32Pos()

	// argv[0] 在上面已经跳过, 所以第 i 个参数就是第 i 个被数到的 token
	// (这里不能 +1: 索引从跳过 argv[0] 之后重新从 0 开始)
	e.raw(0x48, 0x8B, 0x04, 0x25)
	e.imm32(regAddr(7))     // mov rax, [R7]
	e.raw(0x4C, 0x39, 0xC0) // cmp rax, r8
	e.raw(0x0F, 0x84)       // je 复制
	jHit := e.imm32Pos()

	e.raw(0x49, 0xFF, 0xC0) // inc r8
	e.winSkipToken()
	e.raw(0xE9) // jmp loop
	e.imm32(int32(loop - (len(e.code) + 4)))

	// ---- 命中: 复制到 VM 堆 ----
	e.patchRel(jHit, len(e.code))
	// 先把扫描指针存进 R10: emitMalloc 会踩掉 rcx/rdx, 直接分配完再复制就
	// 会拿一个垃圾指针当源地址 (表现为打印空串, 或者直接访问越界崩掉)。
	e.raw(0x48, 0x89, 0xC8) // mov rax, rcx
	e.storeReg(10)

	e.raw(0x48, 0xC7, 0xC0) // mov rax, 4096 (单个参数的上限)
	e.imm32(4096)
	e.storeReg(0)
	e.emitMalloc()
	e.loadReg(0)
	e.storeReg(14)

	e.raw(0x4C, 0x89, 0xFF) // mov rdi, r15
	e.loadReg(14)
	e.raw(0x48, 0x01, 0xC7) // add rdi, rax -> 目标宿主指针
	e.loadReg(10)
	e.raw(0x48, 0x89, 0xC1) // mov rcx, rax -> 恢复源指针
	e.winCopyToken()
	e.loadReg(14)
	e.storeReg(0)
	e.raw(0xE9) // jmp 结束
	jDone := e.imm32Pos()

	// ---- 空串 ----
	e.patchRel(jNegative, len(e.code))
	e.patchRel(jExhausted, len(e.code))
	e.raw(0x48, 0xC7, 0xC0) // mov rax, 1
	e.imm32(1)
	e.storeReg(0)
	e.emitMalloc()
	e.loadReg(0)
	e.storeReg(14)
	e.vmAddr(14, 0)
	e.raw(0xC6, 0x00, 0x00) // mov byte [rax], 0
	e.loadReg(14)
	e.storeReg(0)

	e.patchRel(jDone, len(e.code))
	return nil
}

// winReadLine: SYS 131 -> 从标准输入读一行 (去掉行尾 \r\n)。
//
// 非交互场景 (管道/重定向) 同样可用; 读到 EOF 时返回空串, 与引擎一致。
// winReadLine: SYS 131 -> 从标准输入读一行 (去掉行尾 \r\n)。
//
// 一次 ReadFile 可能把整个文件都读进来 (管道/重定向时很常见), 所以这里维护
// 一份**行缓冲状态**: 缓冲区指针/已读长度/当前行起点放在 .data 的三个槽位里,
// 每次调用从上次停下的位置继续切一行。这样连续调用 input_str() 才能像引擎那样
// 一行一行地返回, 而不是第一次就把整个文件吐出来、后面全空。
func (e *Encoder) winReadLine() error {
	const bufSize = 4096

	// ---- 缓冲区: 首次调用时分配 ----
	e.raw(0x48, 0x8B, 0x04, 0x25) // mov rax, [bufSlot]
	e.imm32(winLineBufVA)
	e.raw(0x48, 0x85, 0xC0) // test rax, rax
	e.raw(0x0F, 0x85)       // jnz 已有缓冲区
	jHasBuf := e.imm32Pos()

	e.raw(0x48, 0xC7, 0xC0) // mov rax, bufSize
	e.imm32(bufSize)
	e.storeReg(0)
	e.emitMalloc()
	e.loadReg(0)
	e.storeReg(8) // R8 = 缓冲区 VM 地址

	e.raw(0x48, 0x8B, 0x04, 0x25) // mov rax, [R8]
	e.imm32(regAddr(8))
	e.raw(0x48, 0x89, 0x04, 0x25) // mov [bufSlot], rax
	e.imm32(winLineBufVA)
	e.raw(0x48, 0xC7, 0x04, 0x25) // mov qword [lenSlot], 0
	e.imm32(winLineLenVA)
	e.imm32(0)
	e.raw(0x48, 0xC7, 0x04, 0x25) // mov qword [posSlot], 0
	e.imm32(winLinePosVA)
	e.imm32(0)
	e.raw(0xE9) // jmp 缓冲区就绪
	jBufReady := e.imm32Pos()

	// 已有缓冲区: R8 = [bufSlot]
	e.patchRel(jHasBuf, len(e.code))
	e.raw(0x48, 0x8B, 0x04, 0x25)
	e.imm32(winLineBufVA)
	e.storeReg(8)

	e.patchRel(jBufReady, len(e.code))

	// ---- pos < len ? 否则补读 ----
	e.raw(0x48, 0x8B, 0x04, 0x25) // mov rax, [posSlot]
	e.imm32(winLinePosVA)
	e.raw(0x48, 0x8B, 0x14, 0x25) // mov rdx, [lenSlot]
	e.imm32(winLineLenVA)
	e.raw(0x48, 0x39, 0xD0) // cmp rax, rdx
	e.raw(0x0F, 0x82)       // jb 还有未消费的数据
	jHasData := e.imm32Pos()

	// 补读: GetStdHandle(STD_INPUT_HANDLE) + ReadFile
	e.raw(0xB9)
	e.imm32(-10)
	if err := e.callIAT("GetStdHandle"); err != nil {
		return err
	}
	e.raw(0x48, 0x89, 0xC1) // rcx = 句柄
	e.vmAddr(8, 0)
	e.raw(0x48, 0x89, 0xC2) // rdx = 缓冲区
	e.raw(0x41, 0xB8)       // mov r8d, bufSize-1
	e.imm32(bufSize - 1)
	e.raw(0x41, 0xB9) // mov r9d, &bytesRead
	e.imm32(int32(winScratch))
	e.raw(0x48, 0xC7, 0x44, 0x24, 0x20) // mov qword [rsp+0x20], 0
	e.imm32(0)
	if err := e.callIAT("ReadFile"); err != nil {
		return err
	}

	e.raw(0x8B, 0x04, 0x25) // mov eax, bytesRead
	e.imm32(int32(winScratch))
	e.raw(0x48, 0x89, 0x04, 0x25) // mov [lenSlot], rax
	e.imm32(winLineLenVA)
	e.raw(0x48, 0xC7, 0x04, 0x25) // mov qword [posSlot], 0
	e.imm32(winLinePosVA)
	e.imm32(0)
	e.raw(0x48, 0x85, 0xC0) // test rax, rax
	e.raw(0x0F, 0x84)       // jz 读到 EOF -> 空串
	jEof := e.imm32Pos()

	e.patchRel(jHasData, len(e.code))

	// ---- 从 pos 开始找行尾 ----
	e.raw(0x48, 0x8B, 0x04, 0x25) // mov rax, [posSlot]
	e.imm32(winLinePosVA)
	e.storeReg(10)          // R10 = pos
	e.raw(0x48, 0x89, 0xC2) // rdx = rax (扫描下标)

	e.vmAddr(8, 0)
	e.raw(0x48, 0x89, 0xC1) // rcx = 缓冲区宿主指针

	find := len(e.code)
	e.raw(0x48, 0x8B, 0x04, 0x25) // mov rax, [lenSlot]
	e.imm32(winLineLenVA)
	e.raw(0x48, 0x39, 0xC2) // cmp rdx, rax
	e.raw(0x0F, 0x83)       // jae 行尾 (无换行, 取到缓冲区末尾)
	jLineEnd := e.imm32Pos()
	e.raw(0x8A, 0x04, 0x11) // mov al, [rcx+rdx]
	e.raw(0x3C, 0x0A)       // cmp al, '\n'
	e.raw(0x0F, 0x84)       // je 行尾
	jNl := e.imm32Pos()
	e.raw(0x3C, 0x0D) // cmp al, '\r'
	e.raw(0x0F, 0x84) // je 行尾
	jCr := e.imm32Pos()
	e.raw(0x48, 0xFF, 0xC2) // inc rdx
	e.raw(0xE9)             // jmp find
	e.imm32(int32(find - (len(e.code) + 4)))

	// ---- 行尾: 记录下一个位置, 把终止符改成 NUL ----
	e.patchRel(jLineEnd, len(e.code))
	e.patchRel(jNl, len(e.code))
	e.patchRel(jCr, len(e.code))

	e.raw(0x8A, 0x04, 0x11)       // mov al, [rcx+rdx] (终止符)
	e.raw(0xC6, 0x04, 0x11, 0x00) // mov byte [rcx+rdx], 0

	e.raw(0x49, 0x89, 0xD1) // mov r9, rdx
	e.raw(0x49, 0xFF, 0xC1) // inc r9 (下一行的起点)
	e.raw(0x3C, 0x0D)       // cmp al, '\r'
	e.raw(0x0F, 0x85)       // jne 写回 pos
	jNotCr := e.imm32Pos()
	e.raw(0x8A, 0x44, 0x11, 0x01) // mov al, [rcx+rdx+1]
	e.raw(0x3C, 0x0A)             // cmp al, '\n'
	e.raw(0x0F, 0x85)             // jne 写回 pos
	jNotCrLf := e.imm32Pos()
	e.raw(0x49, 0xFF, 0xC1) // inc r9 (CRLF 整体吃掉)
	e.patchRel(jNotCr, len(e.code))
	e.patchRel(jNotCrLf, len(e.code))

	e.raw(0x4C, 0x89, 0x0C, 0x25) // mov [posSlot], r9
	e.imm32(winLinePosVA)

	// ---- 返回 缓冲区 + pos ----
	e.loadReg(8)
	e.raw(0x48, 0x03, 0x04, 0x25) // add rax, [R10]
	e.imm32(regAddr(10))
	e.storeReg(0)
	e.raw(0xE9) // jmp 结束
	jDone := e.imm32Pos()

	// ---- EOF: 空串 ----
	e.patchRel(jEof, len(e.code))
	e.raw(0x48, 0xC7, 0xC0) // mov rax, 1
	e.imm32(1)
	e.storeReg(0)
	e.emitMalloc()
	e.loadReg(0)
	e.storeReg(11)
	e.vmAddr(11, 0)
	e.raw(0xC6, 0x00, 0x00) // mov byte [rax], 0
	e.loadReg(11)
	e.storeReg(0)

	e.patchRel(jDone, len(e.code))
	return nil
}
