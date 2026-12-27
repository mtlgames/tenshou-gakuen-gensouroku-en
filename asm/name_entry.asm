; Name entry in half-width Latin letters (docs/re/font.md): one page of letters, 6 for the family and the given name,
; 10 for the nickname, 20 for the ranking. The fields keep their size; a slot is now one byte.
; Included by vwf.asm. Runs from the root of the repo.

; ---- one page --------------------------------------------------------------------------------------------------
.org 0x1AB6F0                   ; its ten rows
    .word 0x1C1900, 0x1C1930, 0x1C1960, name_signs
    .word name_blank, name_blank, name_blank, name_blank, name_blank, name_blank
.org 0x13D690                   ; L1
    andi    t7, t5, 0
.org 0x13D6FC                   ; R1
    andi    t7, t5, 0
.org 0x13DFA0                   ; no page tabs and L1 / R1 arrows
    b       0x13E044
    nop

; ---- a new game's given name: copied as four bytes and one, "Asuka" needs its end mark too -----------------------
.org 0x13D298                   ; else the sixth letter of the last game's name stays ("Asukay")
    lhu     t4, 4(t6)
.org 0x13D2A8
    sh      t4, 0xC(t2)

; ---- the OK button: on to the next name -------------------------------------------------------------------------
.org 0x13D528
    slti    t7, t6, 6
.org 0x13D548
    addiu   t7, zero, 6
.org 0x13D554
    slti    t7, t6, 12
.org 0x13D578
    addiu   t7, zero, 12

; ---- drawing: a box is a full-width cell, so two letters --------------------------------------------------------
.org 0x13DE94
    jal     name_length
.org 0x13E82C
    jal     name_length
.org 0x13E838
    slti    t7, s0, 11
.org 0x13E864
    jal     name_length
.org 0x13E880
    jal     name_length
.org 0x13E8C4
    slti    t7, s1, 11
.org 0x13DF00                   ; cursor, ranking: a0 = pixels from the first box
    jal     name_cursor
    move    a3, v0
.org 0x13DF0C
    nop
    nop
.org 0x13E8E8                   ; cursor, hero: a0 = x
    jal     name_cursor
    move    a3, v0
    nop
.org 0x13E8F8
    nop
.org 0x13E900
    nop
    nop
.org 0x13E90C
    nop

; ---- typing (over the original routines) ------------------------------------------------------------------------
.org 0x13EC70
.area 0x13EEC0-0x13EC70
name_insert:                    ; a0 = full-width character
    move    t9, ra
    jal     name_field
    lw      t0, NAME_SLOT(gp)
    subu    t4, t0, t2
    slt     t5, t4, t3
    bnez    t5, @@room
    addu    t4, t4, t1
    addiu   t0, t0, -1          ; full: type over the last letter
    addiu   t4, t4, -1
@@room:
    lbu     t5, 0(a0)
    lbu     t6, 1(a0)
    addiu   t5, t5, -0x82
    bnez    t5, @@sign
    sltiu   t7, t6, 0x80
    b       @@store
    addu    t6, t6, t7          ; small letters are 0x20 apart, capitals and digits 0x1F
@@sign:                         ; name_signs has . - ' and the rest is spaces
    move    t5, t6
    addiu   t7, zero, 0x44
    beq     t5, t7, @@store
    addiu   t6, zero, 0x20+0x2E
    addiu   t7, zero, 0x7C
    beq     t5, t7, @@store
    addiu   t6, zero, 0x20+0x2D
    addiu   t7, zero, 0x66
    beq     t5, t7, @@store
    addiu   t6, zero, 0x20+0x27
    addiu   t6, zero, 0x20+0x20
@@store:
    addiu   t6, t6, -0x20
    sb      t6, 0(t4)
    sb      zero, 1(t4)
    addiu   t0, t0, 1
    sw      t0, NAME_SLOT(gp)
    lw      t7, NAME_ALONE(gp)
    addiu   t6, zero, 22
    addiu   t5, zero, 20
    movn    t6, t5, t7
    bne     t0, t6, @@return
    addiu   t7, zero, 18        ; all full: cursor to the OK button
    sw      t7, -0x6038(gp)
    addiu   t7, zero, 9
    sw      t7, -0x6034(gp)
@@return:
    jr      t9
    nop

name_delete:                    ; -> v0 = 0 when there was nothing to delete
    move    t9, ra
    jal     name_field
    lw      t0, NAME_SLOT(gp)
    bne     t0, t2, @@back
    move    v0, zero
    beqz    t0, @@first
    nop
    jal     name_field          ; start of a name: to the end of the one before
    addiu   t0, t0, -1
    addiu   t0, t2, -1
@@end:
    addiu   t0, t0, 1
    addu    t4, t1, t0
    subu    t4, t4, t2
    lbu     t5, 0(t4)
    bnez    t5, @@end
    subu    t4, t0, t2
    bne     t4, t3, @@moved
@@back:
    addiu   t4, t0, -1
    move    t0, t4
    subu    t4, t4, t2
    addu    t4, t4, t1
    sb      zero, 0(t4)
@@moved:
    sw      t0, NAME_SLOT(gp)
    jr      t9
    addiu   v0, zero, 1
@@first:                        ; the default name is there but the slot is the first: drop its first letter
    lbu     v0, 0(t1)
    beqz    v0, @@nothing
    nop
@@shift:
    lbu     t5, 1(t1)
    sb      t5, 0(t1)
    addiu   t1, t1, 1
    nop
    bnez    t5, @@shift
    nop
    addiu   v0, zero, 1
@@nothing:
    jr      t9
    nop

name_field:                     ; t0 = slot -> t1 = its name, t2 = the name's first slot, t3 = its length
    lw      t7, NAME_ALONE(gp)
    li      t1, RANK_NAME
    move    t2, zero
    bnez    t7, @@return
    addiu   t3, zero, 20
    lw      t1, NAME_ACTOR(gp)
    sltiu   t7, t0, 6
    bnez    t7, @@family
    addiu   t3, zero, 6
    sltiu   t7, t0, 12
    bnez    t7, @@given
    addiu   t2, zero, 6
    addiu   t2, zero, 12
    addiu   t3, zero, 10
    jr      ra
    addiu   t1, t1, 0x18
@@given:
    jr      ra
    addiu   t1, t1, 8
@@family:
    addiu   t1, t1, 0x10
@@return:
    jr      ra
    nop

name_length:                    ; a0 = name -> v0 = length + 1, for the half that follows
    move    v0, zero
@@next:
    lbu     t7, 0(a0)
    addiu   v0, v0, 1
    addiu   a0, a0, 1
    nop
    bnez    t7, @@next
    nop
    jr      ra
    nop

.endarea

; ---- a name wider than its field is drawn smaller ----------------------------------------------------------------
.org 0x13E990                   ; name entry: the family name
    jal     name_draw_family
.org 0x13E9B0                   ; the given name
    jal     name_draw_given
.org 0x13DF98                   ; the nickname, or the ranking's name
    jal     name_draw_box
.org 0x15DC70                   ; a name in the ranking list (a tail call)
    j       name_draw_list
.org 0x13E948                   ; the label before both names: the family name comes first ("Name" is the ranking's too)
    lui     t0, hi(last_label)
.org 0x13E950
    addiu   t0, t0, lo(last_label)
.org 0x13E9C4                   ; the nickname's label, 80 pixels before its box: size 20
    addiu   a1, zero, 0x1A
.org 0x13E9D4
    addiu   a3, zero, 20
.org 0x13D4B0
    jal     name_delete
.org 0x13D694
    jal     name_delete
