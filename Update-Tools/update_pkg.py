#
# Project: C8051F300 encUART Bootloader - update_pkg
# Version: 0.1
#
# Copyright (C) 2026 WN3DL
# SPDX-License-Identifier: MIT
#
# Licensed under the MIT License (no warranty; see LICENSE).
#

import argparse
import os
import struct

def crc16_ccitt(data):
    """Calculate CRC16-CCITT (Poly: 0x1021, Init: 0xFFFF)"""
    crc = 0xFFFF
    for byte in data:
        crc ^= byte << 8
        for _ in range(8):
            if crc & 0x8000:
                crc = (crc << 1) ^ 0x1021
            else:
                crc = (crc << 1)
            crc &= 0xFFFF
    return crc

def encrypt_xorshift32(plain_bytes, key_seed):
    """32-bit Xorshift stream cipher engine"""
    cipher_state = key_seed
    cipher_bytes = bytearray()
    for byte in plain_bytes:
        cipher_state ^= (cipher_state << 13) & 0xFFFFFFFF
        cipher_state ^= (cipher_state >> 17) & 0xFFFFFFFF
        cipher_state ^= (cipher_state << 5)  & 0xFFFFFFFF
        xor_key = cipher_state & 0xFF
        cipher_bytes.append(byte ^ xor_key)
    return cipher_bytes

def parse_intel_hex(file_path):
    """Intel HEX parser; automatically handles offsets and memory gaps"""
    bin_data = bytearray([0xFF] * 8192) # Default fill 0xFF (Flash erased state)
    min_addr = 0xFFFF
    max_addr = 0
    with open(file_path, 'r') as f:
        for line in f:
            line = line.strip()
            if not line or line[0] != ':': continue
            length = int(line[1:3], 16)
            addr = int(line[3:7], 16)
            rtype = int(line[7:9], 16)
            if rtype == 0x00: # Data record
                data = bytes.fromhex(line[9:9+length*2])
                for i, b in enumerate(data):
                    current_addr = addr + i
                    
                    # Bounds check: error if below 0x0200
                    if current_addr < 0x0200:
                        print(f"\n[!] Error: Data found below 0x0200 (at 0x{current_addr:04X})!")
                        sys.exit(1)
                        
                    # Bounds check: error if at or above 0x1C00
                    if current_addr >= 0x1C00:
                        print(f"\n[!] Error: Data found at or above 0x1C00 (at 0x{current_addr:04X})!")
                        sys.exit(1)
                        
                    bin_data[current_addr] = b
                    if current_addr < min_addr: min_addr = current_addr
                    if current_addr > max_addr: max_addr = current_addr
    return bin_data[min_addr:max_addr+1]

def main():
    parser = argparse.ArgumentParser(description="C8051F300 encUART Firmware Encryption and Packaging Tool")
    parser.add_argument("input_file", help="Input .hex or .bin firmware file")
    parser.add_argument("-e", "--encrypt", help="32-bit hexadecimal key (e.g., 11223344)", default=None)
    parser.add_argument("-m", "--mode", help="Select key slot: A or B (required if -e is used)", choices=['A', 'B'])
    parser.add_argument("-v", "--version", help="Hexadecimal version number (e.g., 06 for V0.6)", default="00")
    
    args = parser.parse_args()

    # 1. Read or convert firmware data
    if args.input_file.lower().endswith('.hex'):
        print("[+] .hex file detected, converting to binary...")
        payload = parse_intel_hex(args.input_file)
    else:
        with open(args.input_file, 'rb') as f:
            payload = bytearray(f.read())
            
    print(f"[+] Firmware extracted successfully, size: {len(payload)} Bytes")

    # 2. Handle encryption and Key Index
    key_index = 0x00 # Plaintext by default
    if args.encrypt:
        if not args.mode:
            print("[-] Error: Key (-e) provided, but key slot (-m A or -m B) was not specified!")
            return
            
        key_seed = int(args.encrypt, 16)
        key_index = 0x01 if args.mode == 'A' else 0x02
        print(f"[+] Starting Xorshift32 encryption engine (Key: {args.mode}, Seed: 0x{key_seed:08X})...")
        payload = encrypt_xorshift32(payload, key_seed)
    else:
        print("[+] No key specified, generating [Plaintext] update package (Key Index = 0x00)")

    # 3. Calculate CRC16 and Version
    crc16_val = crc16_ccitt(payload)
    version_val = int(args.version, 16)

    # 4. Build 8-byte Header
    # Structure: 'D', 'S', KeyIndex, Version, LenH, LenL, CRCH, CRCL
    header = struct.pack(">BBBBHH", 0x44, 0x53, key_index, version_val, len(payload), crc16_val)
    
    # 5. Combine and save output file
    out_file = os.path.splitext(args.input_file)[0] + "_update.bin"
    with open(out_file, 'wb') as f:
        f.write(header + payload)
        
    print(f"[+] Packaging successful!")
    print(f"    Output File: {out_file}")
    print(f"    Header Info: Magic='DS', KeyIdx=0x{key_index:02X}, Ver=0x{version_val:02X}, Len={len(payload)}, CRC=0x{crc16_val:04X}")

if __name__ == "__main__":
    main()