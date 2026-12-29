/*
 * Canonical Sega Saturn High WRAM linker script for Puyo Puyo 2 SDK payloads.
 * Region 0x060D8030..0x060E2FFF (45,008 B) is verified untouched by /0;1
 * (above SCSP sound work RAM 0x060D6F50 and below SKIT_SCRIPT 0x060E3000).
 * Capped at 0x6FD0 (28,624 B) so 16 KB (0x060DF000..0x060E2FFF) stays reserved
 * for the Slave SH-2 stack (top = 0x060E2FF0).
 */
OUTPUT_FORMAT("elf32-sh")
OUTPUT_ARCH(sh)
ENTRY(__bot_entry_table)

MEMORY {
    BOT_RAM (rwx) : ORIGIN = 0x060D8030, LENGTH = 0x6FD0
}

SECTIONS {
    .text : {
        KEEP(*(.text.entry))
        *(.text .text.*)
        . = ALIGN(4);
    } > BOT_RAM

    .rodata : ALIGN(4) {
        *(.rodata .rodata.*)
        . = ALIGN(4);
    } > BOT_RAM

    .data : ALIGN(4) {
        *(.data .data.*)
        . = ALIGN(4);
    } > BOT_RAM

    _bot_bss_start = ALIGN(4);
    .bss (NOLOAD) : ALIGN(4) {
        *(.bss .bss.*)
        *(COMMON)
        . = ALIGN(4);
    } > BOT_RAM
    _bot_bss_end = ALIGN(4);

    /DISCARD/ : {
        *(.comment)
        *(.eh_frame)
        *(.note.*)
    }
}
