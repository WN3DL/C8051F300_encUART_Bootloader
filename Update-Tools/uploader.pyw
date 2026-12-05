#
# Project: C8051F300 encUART Bootloader - uploader
# Version: 0.1
#
# Copyright (C) 2026 WN3DL
# SPDX-License-Identifier: MIT
#
# Licensed under the MIT License (no warranty; see LICENSE).
#

import tkinter as tk
from tkinter import filedialog, messagebox, ttk
import serial
import serial.tools.list_ports
import threading
import struct
import time
import os

class UpdateToolApp:
    def __init__(self, root):
        self.root = root
        self.lang = 'en'  # Default language: en / zh
        
        # Multi-language dictionary
        self.texts = {
            'zh': {
                'title': "C8051F300 encUART 上传工具",
                'com_lbl': "COM 口:",
                'btn_test': "测试连接",
                'btn_lang': "Eng",
                'btn_file': "选择升级包",
                'info_def': "版本: --  |  大小: -- Bytes",
                'info_fmt': "版本: {}  |  大小: {} Bytes",
                'btn_upg': "开始上传",
                'err': "错误",
                'err_no_port': "请先选择 COM 口！",
                'log_conn': "[*] 正在连接 {}...",
                'log_test_ok': "[+] 连接成功！(收到 'R')",
                'log_test_fail': "[-] 连接失败，收到未知数据: {}",
                'log_port_fail': "[-] 串口打开失败: {}",
                'err_file': "文件错误",
                'err_magic': "非法升级包！",
                'err_len': "升级包长度不匹配！标称 {}，实际 {}",
                'err_size': "升级包体积超限！最大允许 6656 Bytes，当前 {} Bytes。\n(超出了 0x0200 - 0x1BFF 可用区)",
                'err_crc': "CRC16 校验失败！文件损坏。\n预期: {:04X}, 实际: {:04X}",
                'log_load_ok': "[+] 加载文件成功。长度: {}, 校验: 0x{:04X}",
                'err_no_pkg': "请先选择有效的升级包！",
                'log_start': "[*] 开始上传流程 => {}",
                'err_hs': "握手失败，单片机未回复 'R'",
                'err_erase': "擦除超时或失败，未收到 'G'",
                'err_comm': "通信断开，在偏移 {} 处未收到 'K'",
                'err_done': "升级包发送完毕，但未收到 'S' 确认",
                'log_upg_ok': "[+] 上传成功！",
                'box_upg_ok_title': "成功",
                'box_upg_ok': "上传成功！",
                'log_upg_fail': "\n[-] 上传中断: {}",
                'box_upg_fail': "上传失败"
            },
            'en': {
                'title': "C8051F300 encUART Uploader",
                'com_lbl': "COM Port:",
                'btn_test': "Test Connection",
                'btn_lang': "中文",
                'btn_file': "Select Pkg",
                'info_def': "Version: --  |  Size: -- Bytes",
                'info_fmt': "Version: {}  |  Size: {} Bytes",
                'btn_upg': "Start Upload",
                'err': "Error",
                'err_no_port': "Please select a COM port first!",
                'log_conn': "[*] Connecting to {}...",
                'log_test_ok': "[+] Connected! (Received 'R')",
                'log_test_fail': "[-] Connection failed, unknown data: {}",
                'log_port_fail': "[-] Failed to open port: {}",
                'err_file': "File Error",
                'err_magic': "Invalid package!",
                'err_len': "Length mismatch! Expected {}, Actual {}",
                'err_size': "Update pkg size exceeded! Max 6656 Bytes, Current {} Bytes.\n(Exceeds 0x0200 - 0x1BFF available area)",
                'err_crc': "CRC16 failed! File corrupted.\nExpected: {:04X}, Actual: {:04X}",
                'log_load_ok': "[+] File loaded. Length: {}, CRC: 0x{:04X}",
                'err_no_pkg': "Please select a valid package first!",
                'log_start': "[*] Starting upload process => {}",
                'err_hs': "Handshake failed, no 'R' received.",
                'err_erase': "Erase timeout or failed, no 'G' received.",
                'err_comm': "Communication lost, no 'K' received at offset {}.",
                'err_done': "Update pkg sent, but no 'S' (Success) received.",
                'log_upg_ok': "[+] Upload successful!",
                'box_upg_ok_title': "Success",
                'box_upg_ok': "Upload successful!",
                'log_upg_fail': "\n[-] Upload aborted: {}",
                'box_upg_fail': "Upload Failed"
            }
        }
        
        self.serial_port = None
        self.update_data = None
        self.file_version = None
        self.file_size = 0
        
        self.create_widgets()
        self.refresh_ports()
        self.update_ui_text()

    def t(self, key):
        return self.texts[self.lang][key]

    def create_widgets(self):
        self.root.geometry("450x420")
        self.root.resizable(False, False)

        # 1. Serial port selection section
        frame_port = tk.Frame(self.root)
        frame_port.pack(pady=15, fill=tk.X, padx=20)
        
        self.lbl_com = tk.Label(frame_port)
        self.lbl_com.pack(side=tk.LEFT)
        
        self.cb_ports = ttk.Combobox(frame_port, width=12)
        self.cb_ports.pack(side=tk.LEFT, padx=5)
        
        self.btn_test = tk.Button(frame_port, command=self.test_connection)
        self.btn_test.pack(side=tk.LEFT, padx=5)
        
        self.btn_lang = tk.Button(frame_port, command=self.switch_lang, width=6)
        self.btn_lang.pack(side=tk.RIGHT)

        # 2. File selection section
        frame_file = tk.Frame(self.root)
        frame_file.pack(pady=5, fill=tk.X, padx=20)
        
        self.entry_file = tk.Entry(frame_file, state='readonly')
        self.entry_file.pack(side=tk.LEFT, fill=tk.X, expand=True)
        
        self.btn_file = tk.Button(frame_file, command=self.select_file)
        self.btn_file.pack(side=tk.RIGHT, padx=(5, 0))

        # 3. File info display
        self.lbl_info = tk.Label(self.root, fg="blue")
        self.lbl_info.pack(pady=5)

        # 4. Start upload button
        self.btn_upgrade = tk.Button(self.root, command=self.start_upgrade)
        self.btn_upgrade.pack(pady=5, fill=tk.X, padx=20)

        # 5. Log output box
        self.text_log = tk.Text(self.root, height=12, state=tk.DISABLED, bg="black", fg="lime")
        self.text_log.pack(pady=5, fill=tk.X, padx=20)

        # 6. Progress bar
        self.progress = ttk.Progressbar(self.root, orient=tk.HORIZONTAL, mode='determinate')
        self.progress.pack(pady=10, fill=tk.X, padx=20)

    def update_ui_text(self):
        self.root.title(self.t('title'))
        self.lbl_com.config(text=self.t('com_lbl'))
        self.btn_test.config(text=self.t('btn_test'))
        self.btn_lang.config(text=self.t('btn_lang'))
        self.btn_file.config(text=self.t('btn_file'))
        self.btn_upgrade.config(text=self.t('btn_upg'))
        
        if self.file_size == 0:
            self.lbl_info.config(text=self.t('info_def'))
        else:
            self.lbl_info.config(text=self.t('info_fmt').format(self.file_version, self.file_size))

    def switch_lang(self):
        self.lang = 'en' if self.lang == 'zh' else 'zh'
        self.update_ui_text()

    def log(self, msg):
        self.text_log.config(state=tk.NORMAL)
        self.text_log.insert(tk.END, msg + "\n")
        self.text_log.see(tk.END)
        self.text_log.config(state=tk.DISABLED)

    def log_raw(self, msg):
        self.text_log.config(state=tk.NORMAL)
        self.text_log.insert(tk.END, msg)
        self.text_log.see(tk.END)
        self.text_log.config(state=tk.DISABLED)

    def refresh_ports(self):
        ports = [p.device for p in serial.tools.list_ports.comports()]
        # Smart sort to select the lowest-numbered COM port
        ports.sort(key=lambda x: int(x.replace('COM', '')) if 'COM' in x else x)
        self.cb_ports['values'] = ports
        if ports:
            self.cb_ports.current(0)

    def set_gui_state(self, state):
        self.cb_ports.config(state=state)
        self.btn_test.config(state=state)
        self.btn_file.config(state=state)
        self.btn_upgrade.config(state=state)
        self.btn_lang.config(state=state)

    def crc16_ccitt(self, data):
        crc = 0xFFFF
        for byte in data:
            crc ^= byte << 8
            for _ in range(8):
                if crc & 0x8000: crc = (crc << 1) ^ 0x1021
                else:            crc = (crc << 1)
                crc &= 0xFFFF
        return crc

    def test_connection(self):
        port = self.cb_ports.get()
        if not port: return messagebox.showwarning(self.t('err'), self.t('err_no_port'))
        
        self.set_gui_state(tk.DISABLED)
        self.log(self.t('log_conn').format(port))
        
        def run_test():
            try:
                with serial.Serial(port, 9600, timeout=1.5) as ser:
                    ser.write(b'\r')
                    res = ser.read(1)
                    if res == b'R':
                        self.root.after(0, lambda: self.log(self.t('log_test_ok')))
                    else:
                        self.root.after(0, lambda: self.log(self.t('log_test_fail').format(res)))
            except Exception as e:
                self.root.after(0, lambda: self.log(self.t('log_port_fail').format(str(e))))
            finally:
                self.root.after(0, lambda: self.set_gui_state(tk.NORMAL))
                
        threading.Thread(target=run_test, daemon=True).start()

    def select_file(self):
        filepath = filedialog.askopenfilename(filetypes=[("Bin Packages", "*.bin"), ("All Files", "*.*")])
        if not filepath: return
        
        with open(filepath, 'rb') as f:
            data = f.read()
            
        if len(data) < 8 or data[0:2] != b'DS':
            messagebox.showerror(self.t('err_file'), self.t('err_magic'))
            return
            
        magic, key_idx, ver, payload_len, crc_file = struct.unpack(">2sBBHH", data[0:8])
        payload = data[8:]
        
        # 1. Verify payload length matches header
        if len(payload) != payload_len:
            messagebox.showerror(self.t('err_file'), self.t('err_len').format(payload_len, len(payload)))
            return
            
        # 2. Verify size does not exceed 0x0200 - 0x1BFF available region (6656 Bytes)
        if payload_len > 6656:
            messagebox.showerror(self.t('err_file'), self.t('err_size').format(payload_len))
            return
            
        # 3. Verify CRC16
        crc_calc = self.crc16_ccitt(payload)
        if crc_calc != crc_file:
            messagebox.showerror(self.t('err_file'), self.t('err_crc').format(crc_file, crc_calc))
            return
            
        self.update_data = data
        self.file_size = payload_len
        self.file_version = f"V{ver >> 4}.{ver & 0x0F}" 
        
        self.entry_file.config(state=tk.NORMAL)
        self.entry_file.delete(0, tk.END)
        self.entry_file.insert(0, os.path.basename(filepath))
        self.entry_file.config(state='readonly')
        
        self.lbl_info.config(text=self.t('info_fmt').format(self.file_version, self.file_size))
        self.log(self.t('log_load_ok').format(payload_len, crc_calc))

    def start_upgrade(self):
        if not self.update_data:
            return messagebox.showwarning(self.t('err'), self.t('err_no_pkg'))
            
        port = self.cb_ports.get()
        self.set_gui_state(tk.DISABLED)
        self.progress['value'] = 0
        self.log(self.t('log_start').format(port))
        
        def run_upload():
            try:
                with serial.Serial(port, 9600, timeout=3) as ser:
                    # 1. Handshake
                    ser.write(b'\r')
                    if ser.read(1) != b'R':
                        raise Exception(self.t('err_hs'))
                    self.root.after(0, lambda: self.log_raw("R "))
                    
                    # 2. Send file header (8 Bytes)
                    ser.write(self.update_data[0:8])
                    
                    # 3. Wait for flash erase completion (max 2s timeout)
                    ser.timeout = 2
                    if ser.read(1) != b'G':
                        raise Exception(self.t('err_erase'))
                    self.root.after(0, lambda: self.log_raw("G "))
                    
                    # 4. Send payload (with progress bar and heartbeat)
                    payload = self.update_data[8:]
                    ser.timeout = 1
                    
                    for i, byte in enumerate(payload):
                        ser.write(bytes([byte]))
                        
                        if (i & 0x3F) == 0:
                            if ser.read(1) != b'K':
                                raise Exception(self.t('err_comm').format(i))
                            self.root.after(0, lambda: self.log_raw("K"))
                            
                        if i % 10 == 0:
                            pct = int(i / self.file_size * 100)
                            self.root.after(0, lambda p=pct: self.progress.config(value=p))
                            
                    # 5. Wait for final 'S' confirmation
                    if ser.read(1) != b'S':
                        raise Exception(self.t('err_done'))
                    self.root.after(0, lambda: self.log_raw("S\n"))
                    
                    self.progress['value'] = 100
                    self.root.after(0, lambda: self.log(self.t('log_upg_ok')))
                    self.root.after(0, lambda: messagebox.showinfo(self.t('box_upg_ok_title'), self.t('box_upg_ok')))
                    
            except Exception as e:
                self.root.after(0, lambda: self.log(self.t('log_upg_fail').format(str(e))))
                self.root.after(0, lambda: messagebox.showerror(self.t('box_upg_fail'), str(e)))
            finally:
                self.root.after(0, lambda: self.set_gui_state(tk.NORMAL))

        threading.Thread(target=run_upload, daemon=True).start()

if __name__ == "__main__":
    root = tk.Tk()
    app = UpdateToolApp(root)
    root.mainloop()