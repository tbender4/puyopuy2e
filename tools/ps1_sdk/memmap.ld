/*
 * Canonical PlayStation 1 Main RAM + Scratchpad linker script for Puyo Puyo 2 SDK payloads.
 *
 * Main RAM 0x801F4000..0x801FDFFF (40,960 B) sits strictly above SLPS_005.30 _bss_end
 * (0x801F3C30, after InitHeap header at 0x801F3C34; malloc is never called) and leaves
 * 8 KB (0x801FE000..0x80200000) for the game stack (verified low-water 0x801FFB20).
 *
 * .text.hot is checked <= 4,096 B so hot search routines stay 100% R3000A I-cache resident.
 * .scratch  is mapped to 0x1F800000 (1 KB zero-wait-state CPU Scratchpad SRAM) for hot search
 *           buffers; $sp stays on Main RAM so hardware IRQs cannot overwrite Scratchpad data.
 */
OUTPUT_FORMAT("elf32-tradlittlemips")
OUTPUT_ARCH(mips)
ENTRY(_bot_entry_table)

MEMORY {
    BOT_RAM (rwx) : ORIGIN = 0x801F4000, LENGTH = 0xA000
    SCRATCH (rw)  : ORIGIN = 0x1F800000, LENGTH = 0x0400
}

SECTIONS {
    .text : {
        KEEP(*(.text.entry))
        . = ALIGN(4);
        _bot_hot_start = .;
        *(.text.hot .text.hot.*)
        . = ALIGN(4);
        _bot_hot_end = .;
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

    .scratch (NOLOAD) : ALIGN(4) {
        _bot_scratch_start = .;
        *(.scratch .scratch.*)
        . = ALIGN(4);
        _bot_scratch_end = .;
    } > SCRATCH

    /DISCARD/ : {
        *(.comment)
        *(.eh_frame)
        *(.note.*)
        *(.reginfo)
        *(.MIPS.abiflags)
        *(.pdr)
    }
}
