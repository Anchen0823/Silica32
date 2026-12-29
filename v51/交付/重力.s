lw x1, 32(x0)
beq x1, x0, -4
addi x2, x2, 1
andi x2, x2, 127
ori x3, x2, 128
sw x3, 36(x0)
sw x2, 36(x0)
beq x0, x0, -28
