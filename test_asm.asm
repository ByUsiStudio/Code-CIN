; Code CIN 汇编回归样例
;
; 用途: tests/test_aot.py::test_build_asm_native 与 docs/BUILDING.md 里
;       `codecin test_asm.asm` 的验收基准 —— 输出文本被用例断言, 改动前先看那两处。
; 运行: codecin test_asm.asm
; 预期输出:
;   Sum 1..10 = 55
;   155
;
; 覆盖点: .equ 常量与立即数表达式、循环 + CMP 条件跳转 (INC/DEC 不改标志位,
;         所以循环条件必须用 CMP 重新设定标志)、.data 里的 ASCIZ 字符串、
;         SYS 24 PRINT_STR 与 OUT 两种输出方式。

.equ N, 10

.text
main:
    mov x0, 0                  ; x0 = sum
    mov x1, 1                  ; x1 = i
.Lsum:
    add x0, x1                 ; sum += i
    inc x1                     ; i++
    cmp x1, N+1                ; i 与 11 比较 (N 是 .equ 常量)
    b.ne .Lsum                 ; 不等则继续累加
    mov x2, x0                 ; 保住 55 (下面 x0 要复用成字符串地址)

    mov x0, msg
    sys 24                     ; PRINT_STR: 打印 "Sum 1..10 = "
    out x2                     ; 55
    out 10                     ; 换行

    addi x3, x2, 100           ; 155
    out x3
    out 10
    halt

.data
msg: ASCIZ "Sum 1..10 = "
