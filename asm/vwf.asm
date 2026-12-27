; Engine patch: proportional Latin text, 64-character message lines, word wrap (docs/re/font.md).
; Assembled by tools/exe.py: armips asm/vwf.asm -strequ IN .. -strequ OUT .. -strequ WIDTH_FILE ..
.ps2
.open IN, OUT, 0xFF000

; ---- constants -------------------------------------------------------------------------------------------------
N           equ 64          ; characters per message line (was 36)
MSG         equ 0x1ED108    ; message window: +2 speed, +6 scroll, +8 line, +0xA column, +0x10 colour
MSG_TEXT    equ 0x18        ; char text[2][N+1]   (the original arrays had ruby readings between them)
MSG_COLOR   equ 0x144       ; u32 color[2][N]     (0x138-0x140 stays free: the ruby command still writes there)
LOG         equ 0x1EF808    ; backlog entry being filled; the backlog is an array of these, 0x3F8 bytes each
LOG_SIZE    equ 0x3F8
LOG_COLOR   equ 4           ; u32 color[2][N]
LOG_TEXT    equ 0x204       ; char text[2][N+1]
GLYPH       equ 0x109808    ; (lead, trail or 0) -> glyph pointer
CAVE        equ 0x1C1CE0    ; the name-entry kanji table: that page is switched off
CAVE_END    equ 0x1C2800
LONG_BASE   equ 0x2044C     ; tools/fields.py
BUFFER_SIZE equ 256        ; buffer for one string with its long texts

; names (asm/name_entry.asm)
NAME_SLOT   equ -0x6040     ; gp: slot being typed: 0-5 family, 6-11 given, 12-21 nickname, one past the last = full
NAME_ALONE  equ -0x6018     ; gp: not 0 = the ranking's name, in the buffer RANK_NAME
NAME_ACTOR  equ -0x6014     ; gp: names of the hero: +8 given, +0x10 family, +0x18 nickname
RANK_NAME   equ 0x1ABC90
; Pixels each name may take (tools/width_gate.py reads these): up to the given name, the label "Nickname", the
; panel's edge; the ranking's ten boxes, with room for the cursor behind it; a row of the ranking list.
NAME_FAMILY_PX equ 76
NAME_GIVEN_PX  equ 100
NAME_NICK_PX   equ 148
NAME_RANK_PX   equ 226
NAME_LIST_PX   equ 320
LABEL_PX       equ 86          ; inside the frame of a 102-pixel box
BACKLOG_SIZE   equ 22

; ---- the general text routine 0x109A18(x, y, z, size, string, colour) ----------------------------------------------
.org 0x109ACC
    jal     begin_general       ; was jal 0x179B80 with a0 = 1
.org 0x109F2C                   ; one-byte character, not a newline: a0 = it, t7 = ' ', v0 = 0
    j       general_char
    nop

; ---- the clipped text routine 0x139520, same arguments ---------------------------------------------------------
.org 0x139594
    jal     begin_clipped
.org 0x13996C                   ; one-byte character drawn: t5 = glyph
    j       clipped_char
    nop

; ---- long texts (long_text below) ------------------------------------------------------------------------------
.org 0x1925F8                   ; sprintf(buffer, format, ...)
    j       sprintf_begin
    addiu   sp, sp, -0xA0
.org 0x14C700                   ; put a string in the message window: a0 = it, t4 = MSG
    jal     message_begin
.org 0x14C704
    sh      t7, 6(t4)

; the full name as a form of address: "%s%s%s" of family, given -> given, a space, family (D1: Western order)
.org 0x14419C
    addiu   a2, a2, -0x20F4     ; was -0x2474: the given name
.org 0x1441A8
    addiu   a3, a2, -0x380      ; was +0x380: the family name
.org 0x1D9FC0
    .asciiz "%s %s%s"           ; 8 bytes, as "%s%s%s" with its padding
.org 0x129244                   ; the same in battle messages: s2 = the hero, +8 given, +0x10 family
    addiu   a3, s2, 0x10        ; was +8
.org 0x12924C
    addiu   a2, s2, 8           ; was +0x10
.org 0x1D9828
    .asciiz "%s %s%s"
.org 0x1C84F0                   ; extras, sound: "%s      %.2d" with the six half cells as three whole ones, whose width is
    .byte   0x25, 0x73, 0x81, 0x40, 0x81, 0x40, 0x81, 0x40  ; the same beside English: the number is between its arrows
    .asciiz "%.2d"
.org 0x144108                   ; a form of address (sir, Miss..) for a message, copied to the stack
    jal     copy_long_text
.org 0x1291D4                   ; the same in battle messages
    jal     copy_long_text

; ---- battle: the description of a skill or item, one line across the screen: size 20 instead of 24 ----------------
.org 0x122F38
    addiu   t7, zero, 20
.org 0x122F4C
    addiu   a1, zero, 0x18
    addiu   a3, zero, 20
.org 0x123198
    addiu   t7, zero, 20
.org 0x1231AC
    addiu   a1, zero, 0x18
    addiu   a3, zero, 20
.org 0x1233E8
    addiu   t7, zero, 20
.org 0x1233FC
    addiu   a1, zero, 0x18
    addiu   a3, zero, 20

; ---- wrapped descriptions: break at spaces instead of every N bytes ------------------------------------------------
.org 0x1392EC                   ; 0x1392E8(x, y, z, size, line gap, bytes per line, string): room for narrow letters
    sll     t7, t1, 2
.org 0x139354
    move    a0, s4
    move    a1, s1
    jal     wrap_line
    lw      a2, 4(fp)
    b       0x1393BC
    move    s1, v0
.org 0x15165C                   ; the shop's box: four lines of size 22 instead of three of 26
    addiu   a3, zero, 22
.org 0x151664
    addiu   t0, zero, 4
.org 0x15166C
    addiu   t1, zero, 18
.org 0x151A90                   ; the shop's exchange page: 48 pixels more for the name of the item it takes
    addiu   a0, zero, 0x198
.org 0x151A9C
    addiu   a3, zero, 0xD8
.org 0x151AB4
    addiu   a0, zero, 0x1A0
.org 0x132C94                   ; 0x132C90(x, y, bytes per line, string)
    sll     t7, a2, 2
.org 0x132CF0
    move    a0, s4
    move    a1, s1
    jal     wrap_line
    move    a2, s6
    b       0x132D64
    move    s1, v0
.org 0x132D74                   ; five lines of size 22 instead of four of 24
    addiu   a3, zero, 22
.org 0x132D8C
    addiu   s3, s3, 24

; ---- message window: reader ------------------------------------------------------------------------------------
.org 0x140694
    slti    t7, t7, N
.org 0x1406A4
    addiu   s1, zero, N+1
.org 0x1406C8
    sb      s2, MSG_TEXT(s0)
    addiu   s0, s0, MSG_TEXT-8
.org 0x1406F8
    sb      zero, MSG_TEXT(t7)
.org 0x140730
    slti    t7, t7, N
.org 0x140750
    addiu   t5, zero, N+1
.org 0x140780
    sb      s2, MSG_TEXT(t4)

; a second reader, for text the game composes
.org 0x14C878
    slti    t7, t7, N
.org 0x14C8C0
    addiu   t5, zero, N+1
.org 0x14C8F4
    sb      zero, MSG_TEXT(t6)
.org 0x14C910
    addiu   t7, zero, N+1
.org 0x14C940
    sb      t3, MSG_TEXT(t6)
.org 0x14C950
    sb      t7, MSG_TEXT+1(t6)
.org 0x14C954
    slti    t7, t7, N
.org 0x14C99C
    addiu   t6, zero, N+1
.org 0x14C9CC
    sb      t6, MSG_TEXT(t7)
.org 0x14C9E8
    addiu   t7, zero, N+1
.org 0x14CA10
    sb      zero, MSG_TEXT(t7)

; the colour of the character just read; ruby readings are dropped
.org 0x14D134
    addiu   t7, zero, N
.org 0x14D158
    b       0x14D1A8
    sw      t5, MSG_COLOR(t7)
.org 0x14CA48                   ; set the reading of one character
    jr      ra
    nop

; ---- message window: drawing -----------------------------------------------------------------------------------
.org 0x14BAE4                   ; no ruby pass
    b       0x14BDBC
    nop
.org 0x14BF50
    addiu   t7, zero, N+1
.org 0x14BF70
    lbu     t7, MSG_TEXT(t4)
.org 0x14BF7C
    addiu   t7, zero, N
.org 0x14BFCC
    addiu   s2, s1, MSG_TEXT-9
.org 0x14BFDC
    lw      s3, MSG_COLOR(t7)
.org 0x14BFF0
    lbu     a1, MSG_TEXT+1(s1)
.org 0x14C0FC
    addiu   t7, zero, N+1
.org 0x14C10C
    lbu     t6, MSG_TEXT(t7)
.org 0x14C1F0
    addiu   t7, zero, N+1
.org 0x14C208
    lbu     t6, MSG_TEXT(t7)
.org 0x14C35C
    lbu     a0, MSG_TEXT(t7)
.org 0x14C378                   ; one-byte character: s0 = glyph, s1 + MSG_TEXT = it, t5 = x
    j       message_char
    addiu   s5, s5, 1

; ---- message window: moving lines ------------------------------------------------------------------------------
.org 0x14C434                   ; flush: line s0 to entry line a0
    move    a1, a0
    move    a2, s0
    la      a0, LOG
    jal     copy_to_log
    nop
    j       0x14C4F8
    addiu   s0, s0, 1
.org 0x14C530
    addiu   s0, s0, LOG_TEXT
.org 0x14C554
    addiu   s0, s0, N+1
.org 0x14C57C                   ; both lines to an entry on the stack
    move    a0, sp
    move    a1, s1
    jal     copy_to_log
    move    a2, s1
    addiu   s1, s1, 1
    slti    t7, s1, 2
    bnez    t7, 0x14C57C
    nop
    b       0x14C638
    nop
.org 0x14C644                   ; empty the window
    addiu   t7, t6, lo(MSG)
    sh      zero, 0xA(t7)
    sh      zero, 8(t7)
    sb      zero, MSG_TEXT(t7)
    sb      zero, MSG_TEXT+N+1(t7)
    lw      t4, 0x10(t7)
    addiu   t5, zero, 2*N-1
@@color:
    sw      t4, MSG_COLOR(t7)
    addiu   t5, t5, -1
    nop
    nop
    bgez    t5, @@color
    addiu   t7, t7, 4
    b       0x14C6A4
    nop

.org 0x14CB88                   ; scroll up one line
    la      t7, MSG
    addiu   t5, zero, N-1
    lw      t4, 0x10(t7)
    move    t6, t7
@@colors:
    lw      t3, MSG_COLOR+4*N(t6)
    sw      t4, MSG_COLOR+4*N(t6)
    sw      t3, MSG_COLOR(t6)
    addiu   t5, t5, -1
    bgez    t5, @@colors
    addiu   t6, t6, 4
    addiu   t5, zero, N
    move    t6, t7
@@text:
    lbu     t3, MSG_TEXT+N+1(t6)
    sb      t3, MSG_TEXT(t6)
    addiu   t5, t5, -1
    nop
    bgez    t5, @@text
    addiu   t6, t6, 1
    sb      zero, MSG_TEXT+N+1(t7)
    jr      ra
    sw      zero, 0xC(t7)

.org 0x14CD10                   ; new line: line a1 to entry line v0
    move    a2, a1
    move    a1, v0
    la      a0, LOG
    jal     copy_to_log
    nop
    lw      v0, -0x5F90(gp)
    addiu   v0, v0, 1
    slti    t7, v0, 2
    bnez    t7, @@scroll
    sw      v0, -0x5F90(gp)
    la      a0, LOG
    jal     0x14CE30
    nop
    la      t7, LOG
    sb      zero, LOG_TEXT(t7)
    sb      zero, LOG_TEXT+N+1(t7)
    sw      zero, -0x5F90(gp)
@@scroll:
    la      t7, MSG
    addiu   t6, zero, 1
    sw      t6, 0xC(t7)
    addiu   t5, zero, 4
    sw      t5, -0x6010(gp)
    b       0x14CCDC
    sh      zero, 6(t7)

.org 0x14CE6C                   ; backlog full: drop the oldest entry
    lw      t7, -0x5F94(gp)
    addiu   t5, zero, 0x27*LOG_SIZE/8
@@shift:
    ld      t6, LOG_SIZE(t7)
    addiu   t5, t5, -1
    sd      t6, 0(t7)
    nop
    bnez    t5, @@shift
    addiu   t7, t7, 8
    b       0x14CF84
    nop
.org 0x14CFC8                   ; entry s4 to the last place, keeping the speaker byte set above
    lw      t6, -0x5F9C(gp)
    addiu   t7, zero, LOG_SIZE
    mult    t6, t6, t7
    lw      t7, -0x5F94(gp)
    addu    t6, t6, t7
    addiu   t5, zero, LOG_SIZE/4-1
@@entry:
    lw      t4, 4(s4)
    addiu   t5, t5, -1
    sw      t4, 4(t6)
    addiu   s4, s4, 4
    bgtz    t5, @@entry
    addiu   t6, t6, 4
    b       0x14D0DC
    nop

.org 0x13F860                   ; start of a scene: empty entry
    sb      zero, LOG_TEXT+N+1(t7)
.org 0x13F86C
    sb      zero, LOG_TEXT(t7)

; ---- backlog screen --------------------------------------------------------------------------------------------
.org 0x147AD4
    addiu   t7, zero, N+1
.org 0x147AEC
    lbu     t7, LOG_TEXT(t6)
.org 0x147B00
    addiu   t6, zero, N
.org 0x147B74
    lbu     a0, LOG_TEXT(t7)
.org 0x147B8C
    lbu     a1, LOG_TEXT+1(t7)
.org 0x147B9C
    lbu     a0, LOG_TEXT(t7)
.org 0x147C64
    lbu     t6, LOG_TEXT(t7)
.org 0x147E48                   ; no ruby pass
    b       0x148068
.org 0x148180
    lbu     a0, LOG_TEXT(t7)
.org 0x14819C                   ; one-byte character: t7 = x
    j       backlog_char
    addiu   s5, s5, 1
; size 22 (was 26 in steps of 24): the widest row, 520 units from x = 128, ends before the scroll bar at 592
.org 0x147B28
    addiu   t6, s4, BACKLOG_SIZE*8  ; lower edge: 16ths of a line of a field
.org 0x147BA0
    addiu   t3, t3, BACKLOG_SIZE
.org 0x147C04
    addiu   t6, s3, BACKLOG_SIZE*16 ; right edge
; the speaker, from x = 32, at the plate's size
.org 0x147590
    addiu   a1, s2, 3
.org 0x14759C
    addiu   a3, zero, 18

; ---- battle messages: a colour run starts where the text before it ends ------------------------------------------
.org 0x12B28C                   ; s1 = first character of the run
    jal     battle_run
    nop
    lw      a1, 0x88(sp)

; ---- centred text: strlen() * half cell ------------------------------------------------------------------------
.macro cells, addr
    .org addr
    jal     vwf_cells
.endmacro
    cells   0x111D40
    cells   0x111DA0
    cells   0x111F3C
    cells   0x111FEC
    cells   0x112044
    cells   0x112080
    cells   0x1120B8
    cells   0x1120F8
    cells   0x11212C
    cells   0x112494
    cells   0x1124DC
    cells   0x112544
    cells   0x112578
    cells   0x1125B4
    cells   0x112620
    cells   0x122F30
    cells   0x123190
    cells   0x1233E0
    cells   0x123EC4
    cells   0x123F04
    cells   0x1275F4
    cells   0x127C18
    cells   0x127FA0
    cells   0x12B488
    cells   0x12B580
    cells   0x12B594
    cells   0x12E0A4
    cells   0x132AC8
    cells   0x13E368
    cells   0x146974
    cells   0x14728C
    cells   0x151530
    cells   0x1518C8
    cells   0x1526D4
    cells   0x152C4C
    cells   0x152DD4
    cells   0x1537E4
    cells   0x1564E0
    cells   0x157EF8
    cells   0x159938
    cells   0x15DEEC
    cells   0x15E080
    cells   0x160C3C
    cells   0x16123C

.org 0x132A88                   ; "go to battle?"
    jal     centred_general
.org 0x13E318                   ; "is this name all right?"
    jal     centred_clipped
.org 0x1598C8                   ; "back to the title screen": two lines
    jal     centred_clipped
.org 0x1598F0
    jal     centred_clipped

; ---- place name plate: size 20 instead of 26; the plate is wider than the 182 pixels the name is centred in ------
.org 0x147294
    addiu   t7, zero, 20
.org 0x1472B8
    sra     t7, t7, 1               ; was srl: half of the room left, below 0 for a wider name
.org 0x1472D8
    addiu   a1, a1, 0x22
.org 0x1472E8
    addiu   a3, zero, 20
.org 0x147310
    addiu   a1, zero, 0x22

; ---- speaker name plate: size 18 instead of 26, in the middle of the wood; v0 = half cells, 9 pixels each --------
.org 0x14697C
    sll     t7, v0, 3
    addu    t7, t7, v0
    sra     t7, t7, 1
    addiu   t6, zero, 41            ; the original centres on 39; the wood goes on to the right
    subu    t7, t6, t7
.org 0x146998
    nop
.org 0x146A3C                       ; a window that shakes
    addiu   a1, a1, 0x119
    addiu   a3, zero, 18
.org 0x146B24                       ; one that stands still
    addiu   a1, zero, 0x119
.org 0x146B34
    addiu   a3, zero, 18

; ---- character names: room for a surname of 146 units in battle (size 20), the shop (20), the party menu (17) -----
.org 0x12B490
    addiu   t7, zero, 10            ; pixels per half cell
    addiu   a0, zero, 0x60          ; was 0x48: a long name's first letter lay on the ring of the plate
.org 0x12B4A4
    addiu   a1, zero, 0x119
.org 0x12B4B0
    addiu   a3, zero, 20
.org 0x12B4C0
    sra     a0, a0, 1               ; a name may be wider than the 72 pixels it is centred on
.org 0x1537EC
    addiu   t6, zero, 20
.org 0x15382C
    addiu   a1, zero, 0x18D
.org 0x153838
    addiu   a3, zero, 20
.org 0x13067C
    addiu   a3, zero, 17
.org 0x130684
    addiu   a0, zero, 12
.org 0x13068C
    addiu   a1, zero, 0xE4

; ---- labels in a box 102 pixels wide: (102 - width) >> 1 was unsigned, so a wider text went off the screen ----------
.org 0x151564                       ; the shop's options
    jal     shop_label
.org 0x15190C                       ; the title of its pages: buying, selling and trading; characters; tamagami
    jal     shop_label
.org 0x152718
    jal     shop_label
.org 0x152E18
    jal     shop_label
.org 0x152C9C                       ; the character's name: tamagami page
    jal     name_label
.org 0x156560                       ; affinity reading (a tail call)
    j       name_label

; ---- new code --------------------------------------------------------------------------------------------------
.org CAVE
.area CAVE_END-CAVE

widths:                         ; 128 bytes, 26 = one full-width cell (tools/font.py)
    .incbin WIDTH_FILE
proportional:                   ; 0 while the string being drawn has no Latin letter: number columns keep the
    .word   0                   ; original half-cell advance, spaces included

; a0 = character, a1 = size -> v1 = pixels to advance. Changes only at, v1, a0, hi, lo.
vwf_scale:
    lw      v1, proportional
    beqz    v1, half_cell
    nop
vwf_scale_always:
    sltiu   v1, a0, 0x80
    beqz    v1, half_cell
    nop
    la      v1, widths
    addu    a0, a0, v1
    lbu     a0, 0(a0)
    mult    v1, a0, a1
    addiu   v1, v1, 13
    addiu   a0, zero, 26
    divu    v1, a0
    mflo    v1
    jr      ra
    nop
half_cell:
    jr      ra
    sra     v1, a1, 1

; The two text routines start here, then go on to the routine whose call this replaces. A name too wide for its field
; (vwf_begin's t9) is drawn at three quarters of the size, in the middle of the line.
begin_general:                  ; 0x30(sp) = size, s4 = y
    move    v1, ra
    jal     vwf_begin
    move    t9, zero
    beqz    t9, begin_end
    lw      a3, 0x30(sp)
    sra     t6, a3, 2
    subu    a3, a3, t6
    sw      a3, 0x30(sp)
    sra     t6, t6, 1
    addu    s4, s4, t6
begin_end:
    move    ra, v1
    j       0x179B80
    addiu   a0, zero, 1
begin_clipped:                  ; s5 = size, s3 = y
    move    v1, ra
    jal     vwf_begin
    move    t9, zero
    beqz    t9, begin_end
    sra     t6, s5, 2
    subu    s5, s5, t6
    sra     t6, t6, 1
    b       begin_end
    addu    s3, s3, t6

; s1 = string about to be drawn; with long texts in it, s1 becomes a copy that has them filled in. t9 = 1 when the
; whole string is one long text that starts with the byte 02 (tools/fields.py). Leaves v1 and a3 alone.
vwf_begin:
    move    t0, ra
    move    a2, s1              ; the string to draw
    move    a1, s1
    la      t6, expanded
    addiu   t4, t6, BUFFER_SIZE-2 ; end of the buffer
    move    t3, zero            ; rest of the string after a long text
    move    t2, zero            ; Latin letter seen
@@next:
    lbu     t7, 0(a1)
    beqz    t7, @@end
    addiu   t5, zero, 1
    beq     t7, t5, @@long
    addiu   t5, zero, 2
    beq     t7, t5, @@small
    sltu    t5, t6, t4
    beqz    t5, @@done
    sb      t7, 0(t6)
    addiu   a1, a1, 1
    addiu   t6, t6, 1
    addiu   t5, t7, 0x7F        ; two-byte character (as 0x14F800)?
    andi    t5, t5, 0xFF
    sltiu   t5, t5, 0x1F
    addiu   t1, t7, 0x20
    andi    t1, t1, 0xFF
    sltiu   t1, t1, 0x1D
    or      t5, t5, t1
    bnez    t5, @@second
    ori     t7, t7, 0x20
    addiu   t7, t7, -0x61
    sltiu   t7, t7, 26
    b       @@next
    or      t2, t2, t7
@@second:
    lbu     t7, 0(a1)
    beqz    t7, @@end
    sb      t7, 0(t6)
    addiu   a1, a1, 1
    b       @@next
    addiu   t6, t6, 1
@@long:
    jal     long_text
    addiu   t3, a1, 3
    la      a2, expanded
    b       @@next
    nop
@@small:                        ; dropped when other text stands before or after the name
    la      t5, expanded
    bne     t6, t5, @@next
    addiu   a1, a1, 1
    beqz    t3, @@next
    nop
    lbu     t5, 0(t3)
    b       @@next
    sltiu   t9, t5, 1
@@end:
    move    a1, t3
    bnez    a1, @@next
    move    t3, zero
@@done:
    sb      zero, 0(t6)
    la      t5, proportional
    sw      t2, 0(t5)
    jr      t0
    move    s1, a2

; a1 = string -> a1 = the text it stands for: 01 xx yy in a field too short for the English is an offset into the
; long texts tools/build.py adds to SYSTEM.DAT (gp-0x62E4 = where that file is loaded). Changes only at, t8.
long_text:
    lbu     t8, 0(a1)
    addiu   t8, t8, -1
    bnez    t8, @@return
    nop
    lbu     t8, 1(a1)
    lbu     a1, 2(a1)
    andi    t8, t8, 0x7F
    andi    a1, a1, 0x7F
    sll     a1, a1, 7
    or      a1, a1, t8
    lw      t8, -0x62E4(gp)
    sll     a1, a1, 2
    addu    a1, a1, t8
    li      t8, LONG_BASE
    addu    a1, a1, t8
@@return:
    jr      ra
    nop

sprintf_begin:                  ; the format may be a long text
    move    t9, ra
    jal     long_text
    nop
    move    ra, t9
    j       0x192600
    lui     t7, 0x1C

copy_long_text:                 ; strcpy(a0, a1), a1 may be a long text
    move    t9, ra
    jal     long_text
    nop
    move    ra, t9
    j       0x192B08
    nop

message_begin:                  ; so may a text the game puts in the message window
    move    t9, ra
    move    t6, a1
    lbu     t8, 3(a0)
    bnez    t8, @@set           ; a long name with more behind it ("-san, is it?") is copied out below
    move    a1, a0
    jal     long_text
    nop
@@set:
    sw      a1, 0x414(t4)
    move    t3, a1              ; a name sprintf put in may be one as well: then show a copy with the names written out
    addiu   t2, zero, 1
    addiu   t1, zero, 0xFF
@@scan:
    lbu     t7, 0(t3)
    beqz    t7, @@done
    nop
    beq     t7, t1, @@done      ; a script command: its operands could look like one
    nop
    bne     t7, t2, @@scan
    addiu   t3, t3, 1
    la      t0, message_copy
    sw      t0, 0x414(t4)
    addiu   t1, t0, BUFFER_SIZE-2
    move    t3, zero            ; where to go on after a long text
@@next:
    lbu     t7, 0(a1)
    beq     t7, t2, @@long
    addiu   t8, zero, 2         ; the mark of a wide name: a message has room for it
    beql    t7, t8, @@next
    addiu   a1, a1, 1
    beqz    t7, @@end
    sltu    t8, t0, t1
    beqz    t8, @@stop
    nop
    sb      t7, 0(t0)
    addiu   a1, a1, 1
    b       @@next
    addiu   t0, t0, 1
@@long:
    jal     long_text
    addiu   t3, a1, 3
    b       @@next
    nop
@@end:
    move    a1, t3
    bnez    a1, @@next
    move    t3, zero
@@stop:
    sb      zero, 0(t0)
@@done:
    jr      t9
    move    a1, t6

general_char:
    beq     a0, t7, @@advance
    nop
    jal     GLYPH
    move    a1, zero
@@advance:
    lbu     a0, 0(s2)
    jal     vwf_scale
    lw      a1, 0x30(sp)
    addu    s3, s3, v1
    j       0x109D90
    addiu   s2, s2, 1

clipped_char:
    lbu     a0, 0(s1)
    jal     vwf_scale
    move    a1, s5
    addu    s4, s4, v1
    j       0x13980C
    addiu   s1, s1, 1

message_char:
    lbu     a0, MSG_TEXT(s1)
    jal     vwf_scale_always
    addiu   a1, zero, 24
    lw      t5, 0x50(sp)
    addu    t5, t5, v1
    j       0x14C014
    sw      t5, 0x50(sp)

backlog_char:
    lw      t7, -0x5F94(gp)
    addu    t7, t7, s1
    addu    t7, t7, s2
    addu    t7, t7, s5
    lbu     a0, LOG_TEXT-1(t7)
    jal     vwf_scale_always
    addiu   a1, zero, BACKLOG_SIZE
    lw      t7, 0x38(sp)
    addu    t7, t7, v1
    j       0x147BB0
    sw      t7, 0x38(sp)

; -> s2 = pixels of the s1 bytes before this run (lines of 41-byte text at 0x1E9718, line offset at 0x80(sp)).
battle_run:
    move    t8, ra
    la      t9, 0x1E9718
    lw      t7, 0x80(sp)
    addu    t9, t9, t7
    addu    t6, t9, s1          ; end
    move    s2, zero
@@next:
    sltu    t7, t9, t6
    beqz    t7, @@done
    nop
    lbu     a0, 0(t9)
    addiu   t9, t9, 1
    addiu   t7, a0, -0xA0       ; one-byte kana
    sltiu   t7, t7, 0x40
    bnez    t7, @@half
    sltiu   t7, a0, 0x80
    bnez    t7, @@half
    nop
    addiu   t9, t9, 1
    b       @@next
    addiu   s2, s2, 24
@@half:
    jal     vwf_scale_always
    addiu   a1, zero, 24
    b       @@next
    addu    s2, s2, v1
@@done:
    jr      t8
    nop

; a0 = log entry, a1 = its line, a2 = message line: copy text and colours.
copy_to_log:
    la      a3, MSG
    addiu   t7, zero, N+1
    mult    t6, a1, t7
    mult    t5, a2, t7
    addu    t6, t6, a0
    addu    t5, t5, a3
@@text:
    lbu     t4, MSG_TEXT(t5)
    addiu   t7, t7, -1
    sb      t4, LOG_TEXT(t6)
    addiu   t5, t5, 1
    bnez    t7, @@text
    addiu   t6, t6, 1
    sll     a1, a1, 8           ; 4*N
    sll     a2, a2, 8
    addu    a0, a0, a1
    addu    a3, a3, a2
    addiu   t7, zero, N
@@color:
    lw      t4, MSG_COLOR(a3)
    addiu   t7, t7, -1
    sw      t4, LOG_COLOR(a0)
    addiu   a3, a3, 4
    bnez    t7, @@color
    addiu   a0, a0, 4
    jr      ra
    nop

; Questions the game draws at a fixed x that centres the Japanese: draw them around the middle of the screen.
centred_general:
    li      t8, 0x109A18
    b       centred
    nop
centred_clipped:
    li      t8, 0x139520
centred:                        ; arguments of the text routine t8
    addiu   sp, sp, -0x30
    sd      ra, 0x00(sp)
    sd      a1, 0x08(sp)
    sd      t0, 0x10(sp)
    sd      t1, 0x18(sp)
    sd      t8, 0x20(sp)
    jal     vwf_cells
    move    a0, t0
    mult    v0, a3              ; half cells * size / 2 = width, half of it left of the middle
    mflo    v0
    sra     v0, v0, 2
    addiu   a0, zero, 320
    subu    a0, a0, v0
    ld      ra, 0x00(sp)
    ld      a1, 0x08(sp)
    ld      t0, 0x10(sp)
    ld      t1, 0x18(sp)
    ld      t8, 0x20(sp)
    jr      t8
    addiu   sp, sp, 0x30

; a0 = string -> v0 = its width in half cells, rounded up (strlen for the code that centres text).
vwf_cells:
    move    t0, zero            ; width with every one-byte character half a cell wide
    move    t1, zero            ; proportional width
    move    t2, zero            ; Latin letter seen
    la      t3, widths
    move    t4, zero            ; rest of the string after a long text
    move    t5, zero            ; drawn at three quarters of the size (vwf_begin's t9)
    move    t9, ra
@@next:
    lbu     t7, 0(a0)
    beqz    t7, @@end
    addiu   a0, a0, 1
    addiu   t6, zero, 2
    beq     t7, t6, @@small
    addiu   t6, zero, 1
    beq     t7, t6, @@long
    sltiu   t6, t7, 0x80
    beqz    t6, @@high
    addu    t6, t7, t3
    lbu     t6, 0(t6)
    addu    t1, t1, t6
    addiu   t0, t0, 13
    ori     t7, t7, 0x20
    addiu   t7, t7, -0x61
    sltiu   t7, t7, 26
    b       @@next
    or      t2, t2, t7
@@high:                         ; each byte of a two-byte character is half of a full-width one
    addiu   t0, t0, 13
    addiu   t1, t1, 13
    addiu   t6, t7, -0xA0       ; one-byte kana
    sltiu   t6, t6, 0x40
    bnez    t6, @@next
    nop
    lbu     t7, 0(a0)
    beqz    t7, @@end
    addiu   t0, t0, 13
    addiu   t1, t1, 13
    b       @@next
    addiu   a0, a0, 1
@@long:
    addiu   t4, a0, 2
    jal     long_text
    addiu   a1, a0, -1
    b       @@next
    move    a0, a1
@@small:
    bnez    t0, @@next
    nop
    beqz    t4, @@next
    nop
    lbu     t6, 0(t4)
    b       @@next
    sltiu   t5, t6, 1
@@end:
    move    a0, t4
    bnez    a0, @@next
    move    t4, zero
    move    ra, t9
    movn    t0, t1, t2
    sra     t6, t0, 2
    movz    t6, zero, t5
    subu    t0, t0, t6
    addiu   t0, t0, 12
    addiu   t7, zero, 13
    divu    t0, t7
    mflo    v0
    jr      ra
    nop

; a0 = buffer, a1 = string, a2 = line width in half cells: copy one line, broken at a space (or anywhere when
; there is none, as the original did) -> v0 = the rest of the string.
wrap_line:
    move    t9, ra
    jal     long_text
    nop
    move    ra, t9
    addiu   t0, zero, 13
    mult    t0, a2, t0          ; room left
    la      t1, widths
    move    t2, zero            ; place in the buffer of the last space
    move    t3, zero            ; the string after it
@@next:
    lbu     t7, 0(a1)
    beqz    t7, @@end
    addiu   t6, zero, 0xA
    beq     t7, t6, @@newline
    addiu   t4, zero, 1         ; bytes of this character
    sltiu   t6, t7, 0x80
    beqz    t6, @@high
    addu    t6, t7, t1
    b       @@measured
    lbu     t5, 0(t6)
@@high:
    addiu   t5, zero, 13
    addiu   t6, t7, -0xA0
    sltiu   t6, t6, 0x40
    bnez    t6, @@measured
    nop
    lbu     t6, 1(a1)
    beqz    t6, @@measured
    nop
    addiu   t4, zero, 2
    addiu   t5, zero, 26
@@measured:
    addiu   t6, zero, 0x20
    bne     t7, t6, @@fit
    subu    t0, t0, t5
    move    t2, a0              ; a space may hang over the edge
    b       @@copy
    addiu   t3, a1, 1
@@fit:
    bltz    t0, @@full
    nop
@@copy:
    lbu     t7, 0(a1)
    sb      t7, 0(a0)
    addiu   a1, a1, 1
    addiu   t4, t4, -1
    bnez    t4, @@copy
    addiu   a0, a0, 1
    b       @@next
    nop
@@full:
    beqz    t2, @@end
    nop
    sb      zero, 0(t2)
    jr      ra
    move    v0, t3
@@newline:
    addiu   a1, a1, 1
@@end:
    sb      zero, 0(a0)
    jr      ra
    move    v0, a1

expanded:
    .fill   BUFFER_SIZE, 0
message_copy:
    .fill   BUFFER_SIZE, 0
name_signs:                     ; rows of the name-entry page
    .sjis   "０１２３４５６７８９．－’　　　　　　　"
name_blank:
    .sjis   "　　　　　　　　　　　　　　　　　　　　"
last_label:
    .asciiz "Last"

.align 4
name_cursor:                    ; -> a0 = x of the slot being typed, in the size its name is drawn at. Keeps a3.
    addiu   sp, sp, -0x20
    sd      ra, 0(sp)
    sd      a3, 8(sp)
    jal     name_field
    lw      t0, NAME_SLOT(gp)
    subu    a2, t0, t2          ; letters before the cursor
    addiu   t9, zero, NAME_RANK_PX
    lw      t7, NAME_ALONE(gp)
    bnez    t7, @@fit
    nop
    addiu   t9, zero, NAME_FAMILY_PX
    beqz    t2, @@fit
    nop
    addiu   t9, zero, NAME_GIVEN_PX
    sltiu   t7, t2, 12
    bnez    t7, @@fit
    nop
    addiu   t9, zero, NAME_NICK_PX
@@fit:
    move    t0, t1
    jal     name_fit
    addiu   a3, zero, 24
    lw      t7, NAME_ALONE(gp)
    bnez    t7, @@measure
    move    t4, zero
    li      t4, 0x1C4010        ; x of the boxes: two slots each
    sll     t5, t2, 1
    addu    t4, t4, t5
    lw      t4, 0(t4)
@@measure:
    move    a1, a3
@@next:
    beqz    a2, @@done
    lbu     a0, 0(t1)
    jal     vwf_scale_always
    addiu   t1, t1, 1
    addu    t4, t4, v1
    b       @@next
    addiu   a2, a2, -1
@@done:
    ld      a3, 8(sp)
    ld      ra, 0(sp)
    addiu   sp, sp, 0x20
    jr      ra
    move    a0, t4

; t0 = a name, a3 = a size, t9 = the most pixels it may take -> a3 = the size at which it fits. Changes only at, v1,
; a0, a1, a3, hi, lo and t3 to t8.
.align 4
name_fit:
    move    t8, ra
@@size:
    move    a1, a3
    move    t4, t0
    move    t3, zero
@@next:
    lbu     a0, 0(t4)
    addiu   t4, t4, 1
    beqz    a0, @@measured
    nop
    jal     vwf_scale_always
    nop
    addu    t3, t3, v1
    b       @@next
    nop
@@measured:
    sltu    t5, t9, t3
    beqz    t5, @@fits
    nop
    b       @@size
    addiu   a3, a3, -1
@@fits:
    jr      t8
    nop

; The name draws of name entry and of the ranking list: the arguments of 0x139520 (x, y, z, size, string, colour);
; a name drawn smaller stays in the middle of its line.
name_draw_family:
    b       name_draw
    addiu   t9, zero, NAME_FAMILY_PX
name_draw_given:
    b       name_draw
    addiu   t9, zero, NAME_GIVEN_PX
name_draw_box:                  ; the nickname, or the ranking's name
    lw      t7, NAME_ALONE(gp)
    addiu   t9, zero, NAME_NICK_PX
    addiu   t6, zero, NAME_RANK_PX
    b       name_draw
    movn    t9, t6, t7
name_draw_list:
    addiu   t9, zero, NAME_LIST_PX
name_draw:
    move    t2, ra
    move    t6, a0
    move    t7, a1
    jal     name_fit
    move    v0, a3
    subu    v0, v0, a3
    sra     v0, v0, 1
    addu    a1, t7, v0
    move    a0, t6
    j       0x139520
    move    ra, t2

; The arguments of 0x139520 except x; t0 may be a long text. Drawn in the middle of its box, smaller if it is wider.
shop_label:
    b       box_label
    addiu   t6, zero, 0x20 + 0x33
name_label:
    addiu   t6, zero, 0x10D + 0x33
box_label:
    move    t2, ra
    move    t7, a1
    jal     long_text
    move    a1, t0
    move    t0, a1
    move    v0, a3
    jal     name_fit
    addiu   t9, zero, LABEL_PX
    sra     t3, t3, 1
    subu    a0, t6, t3
    subu    v0, v0, a3
    sra     v0, v0, 1
    addu    a1, t7, v0
    j       0x139520
    move    ra, t2
.endarea

.include "asm/name_entry.asm"
.close
