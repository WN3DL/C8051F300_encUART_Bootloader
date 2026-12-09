# C8051F300_encUART_Bootloader
Bootloader and its companion PC tools for the C8051F300 MCU, supporting encrypted update packages and UART upload (originally for [au_Dual-SIM / UnDual-SIM](https://github.com/WN3DL/UnDual-SIM_Docs)).
## Overview
- **Memory Map**: Bootloader at `0x0000–0x01FF` (512 B); Application at `0x0200–0x1BFF` (max 6,656 B), with write/erase protection against `< 0x0200` and `>= 0x1C00`.
- **Encryption**: 32-bit Xorshift stream cipher supporting dual key slots (`KEY_A` / `KEY_B`) as well as unencrypted (plaintext) mode.
- **Package Header**: 8-byte header containing `'DS'` magic, key slot index, firmware version, payload length, and CRC16-CCITT checksum.
- **UART Flashing**: Pull `P0.7` low on boot to enter flashing mode (`9600 bps`).

## Files & Quick Usage
- **`C8051F300_encUART_Bootloader.c`** — MCU firmware; set `KEY_A` / `KEY_B` seeds before compiling.
- **`update_pkg.py`** — Packs `.hex`/`.bin` firmware into `*_update.bin` (e.g., `python update_pkg.py fw.hex -e 11223344 -m A -v 06`).
- **`uploader.pyw`** — Bilingual (`EN`/`中文`) GUI tool for validating and uploading packages over UART (requires `pyserial`).

## Building

**Keil C51** is recommended for building both the bootloader and target applications.

### 1. Building the Bootloader
Use the default options to build the bootloader.

### 2. Building Applications for the Bootloader
To build an application for this bootloader, you need to include a modified STARTUP.A51 (change `CSEG AT 0` to `CSEG AT 200H`), and set the following options:
1. Target, Off-chip Code memory, Eprom, Start: `0x200`, Size: `0x1E00`
2. C51, tick `Interrupt vectors at address: 0x200`
3. BL51 Locate, untick `Use Memory Layout from Target Dialog`, Code Range: `0x200`
