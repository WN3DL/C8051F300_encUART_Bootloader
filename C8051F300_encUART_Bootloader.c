/*
 * Project: C8051F300 encUART Bootloader
 * Version: 0.1
 *
 * Copyright (C) 2026 WN3DL
 * SPDX-License-Identifier: MIT
 *
 * Licensed under the MIT License (no warranty; see LICENSE).
 */

#include <C8051F300.h>

#define APP_START_ADDR 0x0200 

// ==========================================
// 32-bit Key Seeds
// ==========================================
const unsigned long code KEY_A = <Replace_With_Key_A_e.g.,_0x11223344>;
const unsigned long code KEY_B = <Replace_With_Key_B_e.g.,_0x55667788>;

// ==========================================
// Flash Operation Macros
// ==========================================
#define FLASH_ERASE(addr) do { FLKEY = 0xA5; FLKEY = 0xF1; PSCTL = 0x03; *(unsigned char xdata *)(addr) = 0x00; PSCTL = 0x00; } while(0)
#define FLASH_WRITE(addr, dat) do { FLKEY = 0xA5; FLKEY = 0xF1; PSCTL = 0x01; *(unsigned char xdata *)(addr) = (dat); PSCTL = 0x00; } while(0)

// ==========================================
// 32-bit Xorshift Stream Cipher Engine
// ==========================================
unsigned long cipher_state;

unsigned char Xorshift32_NextByte(void) {
    cipher_state ^= cipher_state << 13;
    cipher_state ^= cipher_state >> 17;
    cipher_state ^= cipher_state << 5;
    return (unsigned char)cipher_state; // Return lowest 8 bits
}

// ==========================================
// Minimalist UART Tx/Rx
// ==========================================
void UART_Send(unsigned char dat) {
    while (!TI0);
    TI0 = 0;
    SBUF0 = dat;
}

unsigned char UART_Receive(void) {
    while (!RI0);
    RI0 = 0;
    return SBUF0;
}

// ==========================================
// Bootloader Main Loop
// ==========================================
void main(void) {
    unsigned char key_index, dat, cmd;
    unsigned int payload_len, i;
    unsigned int current_addr = APP_START_ADDR;

    PCA0MD &= ~0x40; 
    OSCICN  = 0x07;  
    
    // 1. Check P0.7 on boot
    P0MDIN  |= 0x80;  
    P0MDOUT &= ~0x80; 
    XBR2     = 0x40;  
    
    // If not pulled low, clean up peripherals and jump directly to application
    if ((P0 & 0x80) != 0) {
        XBR0 = 0; XBR1 = 0; XBR2 = 0; TR1 = 0; 
        ((void (code *)(void))APP_START_ADDR)(); 
    }

    // 2. Initialize firmware update mode
    XBR0    = 0x00;     
    XBR1    = 0x03;     
    P0MDOUT |= 0x10;    
    SCON0   = 0x10;     
    TMOD   &= ~0xF0;  
    TMOD   |= 0x20;     
    CKCON  &= ~0x13;    
    TH1     = 0x96;     
    TR1     = 1;        
    TI0     = 1;        

    // 3. Command interaction loop
    while (1) {
        cmd = UART_Receive();
        
        // Reply immediately with 'R' upon receiving CR or LF
        if (cmd == '\r' || cmd == '\n') {
            UART_Send('R');
        }
        // Received magic byte 'D'
        else if (cmd == 'D') {
            // Must be immediately followed by 'S'
            if (UART_Receive() == 'S') {
                
                key_index   = UART_Receive();
				UART_Receive(); // Discard Version
                payload_len = (UART_Receive() << 8) | UART_Receive(); 
                UART_Receive(); // Discard CRC High byte
                UART_Receive(); // Discard CRC Low byte
                
                // Load 32-bit key seed
                if (key_index == 0x01) {
                    cipher_state = KEY_A;
                } else if (key_index == 0x02) {
                    cipher_state = KEY_B;
                }
                
                // ==========================================
                // Safe erase bounds: erase only 0x0200 to 0x1BFF, avoiding 0x1C00
                // ==========================================
                for (i = APP_START_ADDR; i < 0x1C00; i += 512) {
                    FLASH_ERASE(i);
                }
                
                UART_Send('G'); // Send 'G'
                
                // Pipelined byte-by-byte decryption and Flash programming
                for (i = 0; i < payload_len; i++) {
                    dat = UART_Receive(); 
                    
                    if (key_index != 0x00) {
                        dat ^= Xorshift32_NextByte(); 
                    }
                    
                    // ==========================================
                    // Write-protection guard: prevent out-of-bounds writes at or above 0x1C00
                    // ==========================================
                    if (current_addr < 0x1C00) {
                        FLASH_WRITE(current_addr++, dat); 
                    }
                    
                    // Flow-control heartbeat to prevent UART buffer overflow
                    if ((i & 0x3F) == 0) {
                        UART_Send('K'); 
                    }
                }
                
                UART_Send('S'); // Update success
                while(1);       // Halt and wait for power cycle
            }
        }
    }
}