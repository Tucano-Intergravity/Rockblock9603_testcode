import time
from typing import Optional, Tuple
import threading
import queue

import serial
import serial.tools.list_ports
import tkinter as tk
from tkinter import ttk, scrolledtext, messagebox


class RockBLOCK9603:

    def __init__(self, port: str, baudrate: int = 19200, timeout_s: float = 5.0):
        self.port = port
        self.baudrate = baudrate
        self.timeout_s = timeout_s
        self.ser: Optional[serial.Serial] = None
        self.command_logger = None  # 명령어 로깅 콜백 함수

    def open(self) -> None:
        if self.ser and self.ser.is_open:
            return
        # 시리얼 포트 설정: readline()이 한 줄을 읽을 때까지 대기하도록 짧은 타임아웃 사용
        # readline()은 \n이 올 때까지 또는 timeout까지 대기
        self.ser = serial.Serial(
            self.port, 
            self.baudrate, 
            timeout=1.0,  # readline() 타임아웃을 1초로 설정 (너무 길면 응답 지연)
            write_timeout=5.0,
            inter_byte_timeout=None
        )
        # 입력 버퍼 클리어
        self.ser.reset_input_buffer()
        self.ser.reset_output_buffer()
        # Per RockBLOCK guide, echo can be disabled for simpler parsing
        self._write_line("ATE0")
        self._expect_ok()

    def close(self) -> None:
        if self.ser:
            self.ser.close()
            self.ser = None

    def _write_line(self, line: str, clear_buffer: bool = True) -> None:
        if not self.ser:
            raise RuntimeError("Serial not open")
        # 입력 버퍼 클리어 (이전 응답 제거) - 선택적
        if clear_buffer:
            self.ser.reset_input_buffer()
        data = (line + "\r").encode("ascii")
        # 명령어 로깅 (콜백이 설정되어 있으면) - 실제 전송 문자열 표시
        if self.command_logger:
            # 원본 ASCII 문자열 표시 (\r은 표시하되 보기 좋게)
            sent_string = line + "\\r"
            self.command_logger(f">>> {sent_string}")
        self.ser.write(data)
        # 명령 전송 후 짧은 지연 (모듈이 명령을 받을 시간)
        time.sleep(0.05)

    def _read_line(self) -> str:
        if not self.ser:
            raise RuntimeError("Serial not open")
        # readline은 타임아웃까지 대기함 (시리얼 포트의 timeout 설정 사용)
        raw = self.ser.readline()
        # 빈 바이트는 빈 문자열로 변환
        if not raw:
            return ""
        return raw.decode("ascii", errors="ignore").strip()

    def _expect_ok(self) -> None:
        # Consume lines until OK or ERROR
        deadline = time.time() + self.timeout_s
        while time.time() < deadline:
            line = self._read_line()
            if not line:
                continue
            if line == "OK":
                return
            if line.startswith("ERROR"):
                raise RuntimeError(f"Modem ERROR: {line}")
        raise TimeoutError("Timeout waiting for OK")

    def check_module(self) -> str:
        self._write_line("AT")
        self._expect_ok()
        self._write_line("ATI")
        # Read lines until OK, return the last non-empty info line encountered
        info = ""
        deadline = time.time() + self.timeout_s
        while time.time() < deadline:
            line = self._read_line()
            if not line:
                continue
            if line == "OK":
                break
            info = line
        return info

    def get_signal(self) -> int:
        self._write_line("AT+CSQ")
        rssi = -1
        deadline = time.time() + self.timeout_s
        responses = []
        while time.time() < deadline:
            line = self._read_line()
            if not line:
                time.sleep(0.1)
                continue
            responses.append(line)
            if line.startswith("+CSQ:"):
                try:
                    # +CSQ: <rssi> 형식 파싱
                    parts = line.split(":")
                    if len(parts) >= 2:
                        rssi_str = parts[1].strip()
                        rssi = int(rssi_str)
                    else:
                        raise RuntimeError(f"Invalid CSQ format: {line}")
                except (ValueError, IndexError) as exc:
                    raise RuntimeError(f"Failed to parse CSQ: {line}") from exc
            if line == "OK":
                break
            if line.startswith("ERROR"):
                raise RuntimeError(f"CSQ ERROR: {line} (응답: {responses})")
        # 타임아웃되었는데 RSSI를 받지 못한 경우
        if rssi == -1 and responses:
            raise RuntimeError(f"CSQ 응답 파싱 실패: RSSI를 찾을 수 없음 (응답: {responses})")
        elif rssi == -1:
            raise RuntimeError(f"CSQ 타임아웃: 응답 없음 (타임아웃: {self.timeout_s}초)")
        return rssi

    def clear_buffers(self) -> None:
        # Clear MO (outbound) and MT (inbound) buffers
        self._write_line("AT+SBDD0")
        self._expect_ok()

    def write_payload_text(self, text: str, ready_timeout_s: float = 10.0, finalize_timeout_s: float = 20.0) -> None:
        # Simpler path: use SBDWT for ASCII text payload
        # For binary payload use SBDWB and checksum
        self._write_line("AT+SBDWT")
        # Wait for READY
        # READY가 늦게 오는 경우가 있어 여유를 둔다
        deadline = time.time() + max(ready_timeout_s, self.timeout_s)
        got_ready = False
        ready_responses = []
        while time.time() < deadline:
            line = self._read_line()
            if not line:
                continue
            ready_responses.append(line)
            if line == "READY":
                got_ready = True
                break
            if line.startswith("ERROR"):
                raise RuntimeError(f"SBDWT ERROR: {line} (응답: {ready_responses})")
        if not got_ready:
            raise TimeoutError(f"Timeout waiting for READY for SBDWT (받은 응답: {ready_responses})")
        # Send payload then Ctrl+Z (ASCII 26)
        if not self.ser:
            raise RuntimeError("Serial not open")
        # READY 받은 후 약간의 지연
        time.sleep(0.1)
        # 메시지 데이터 전송 (버퍼 클리어하지 않음)
        msg_bytes = text.encode("ascii", errors="ignore")
        if self.command_logger:
            # 메시지 내용 표시 (전체 ASCII 문자열)
            self.command_logger(f">>> [메시지 데이터] {text}")
        self.ser.write(msg_bytes)
        # Ctrl+Z 전송 (ASCII 26 = 0x1A = Hex 1A)
        ctrl_z = bytes([26])
        if self.command_logger:
            self.command_logger(">>> [Ctrl+Z] (\\x1A)")
        self.ser.write(ctrl_z)  # 26 = 0x1A = Ctrl+Z
        # 모듈이 데이터를 처리할 시간을 줌
        time.sleep(0.5)
        # SBDWT 이후에는 결과코드(0~4)가 먼저 나오고 이어서 OK가 온다.
        # 장치/환경에 따라 지연될 수 있으니 충분히 기다린다.
        done_deadline = time.time() + max(finalize_timeout_s, 10.0)
        saw_ok = False
        result_code = None
        finalize_responses = []
        while time.time() < done_deadline:
            line = self._read_line()
            if not line:
                # 짧은 지연 후 다시 시도
                time.sleep(0.1)
                continue
            finalize_responses.append(line)
            if line == "OK":
                saw_ok = True
                break
            # 결과 코드 0(성공)~4(오류) 등은 OK 전에 올 수 있다.
            if line in {"0", "1", "2", "3", "4"}:
                result_code = int(line)
                # 결과 코드 1~4는 오류 코드이므로 즉시 확인
                if result_code == 1:
                    raise RuntimeError(f"SBDWT 오류: 메시지 길이 초과 (최대 340바이트) (응답: {finalize_responses})")
                elif result_code == 2:
                    raise RuntimeError(f"SBDWT 오류: 메시지 형식 오류 (응답: {finalize_responses})")
                elif result_code == 3:
                    raise RuntimeError(f"SBDWT 오류: 체크섬 오류 (응답: {finalize_responses})")
                elif result_code == 4:
                    raise RuntimeError(f"SBDWT 오류: 기타 오류 (응답: {finalize_responses})")
                # 코드 0은 성공이므로 OK를 기다림
                continue
            if line.startswith("ERROR"):
                raise RuntimeError(f"SBDWT ERROR: {line} (응답: {finalize_responses})")
        if not saw_ok:
            if result_code is not None:
                raise TimeoutError(f"Timeout waiting for OK after SBDWT (결과 코드: {result_code}, 받은 응답: {finalize_responses}, 타임아웃: {finalize_timeout_s}초)")
            else:
                raise TimeoutError(f"Timeout waiting for OK after SBDWT (받은 응답: {finalize_responses}, 타임아웃: {finalize_timeout_s}초)")

    def initiate_session(self, max_wait_s: float = 60.0) -> Tuple[int, int]:
        # Start an SBD session (mobile originated and check mobile terminated)
        # Returns (mo_status, mt_status)
        self._write_line("AT+SBDIX")
        mo_status = -1
        mt_status = -1
        deadline = time.time() + max_wait_s
        while time.time() < deadline:
            line = self._read_line()
            if not line:
                continue
            if line.startswith("+SBDIX:"):
                # +SBDIX: mo_status, mo_msn, mt_status, mt_msn, mt_len, mt_queued
                try:
                    fields = [f.strip() for f in line.split(":", 1)[1].split(",")]
                    mo_status = int(fields[0])
                    mt_status = int(fields[2])
                except Exception as exc:
                    raise RuntimeError(f"Failed to parse SBDIX: {line}") from exc
            if line == "OK":
                break
            if line.startswith("ERROR"):
                raise RuntimeError(f"SBDIX ERROR: {line}")
        if mo_status == -1 and mt_status == -1:
            raise TimeoutError("Timeout waiting for SBDIX result")
        return mo_status, mt_status

    def read_mt_message_text(self) -> Optional[str]:
        # Read mobile-terminated message (if any) as text
        self._write_line("AT+SBDRT")
        payload = None
        deadline = time.time() + self.timeout_s
        while time.time() < deadline:
            line = self._read_line()
            if not line:
                continue
            if line.startswith("+SBDRT:"):
                # Next line after +SBDRT: is payload
                payload = self._read_line()
            if line == "OK":
                break
            if line.startswith("ERROR"):
                raise RuntimeError(f"SBDRT ERROR: {line}")
        return payload


class RockBLOCK9603GUI:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("RockBLOCK 9603 GUI")
        self.root.geometry("800x600")
        
        self.modem = None
        self.is_connected = False
        
        self.setup_gui()
        self.refresh_com_ports()
        
    def setup_gui(self):
        # 메인 프레임
        main_frame = ttk.Frame(self.root, padding="10")
        main_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        # COM 포트 설정 프레임
        com_frame = ttk.LabelFrame(main_frame, text="연결 설정", padding="5")
        com_frame.grid(row=0, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=(0, 10))
        
        # 첫 번째 행: COM 포트와 새로고침
        ttk.Label(com_frame, text="COM 포트:").grid(row=0, column=0, padx=(0, 5))
        self.com_port_var = tk.StringVar()
        self.com_port_combo = ttk.Combobox(com_frame, textvariable=self.com_port_var, width=15)
        self.com_port_combo.grid(row=0, column=1, padx=(0, 10))
        
        ttk.Button(com_frame, text="새로고침", command=self.refresh_com_ports).grid(row=0, column=2, padx=(0, 10))
        
        # 두 번째 행: 보드레이트와 타임아웃 설정
        ttk.Label(com_frame, text="보드레이트:").grid(row=1, column=0, padx=(0, 5), pady=(5, 0))
        self.baudrate_var = tk.StringVar(value="19200")
        baudrate_combo = ttk.Combobox(com_frame, textvariable=self.baudrate_var, width=10)
        baudrate_combo['values'] = ('9600', '19200', '38400', '57600', '115200')
        baudrate_combo.grid(row=1, column=1, padx=(0, 10), pady=(5, 0))
        
        ttk.Label(com_frame, text="타임아웃(초):").grid(row=1, column=2, padx=(0, 5), pady=(5, 0))
        self.timeout_var = tk.StringVar(value="5.0")
        timeout_entry = ttk.Entry(com_frame, textvariable=self.timeout_var, width=8)
        timeout_entry.grid(row=1, column=3, padx=(0, 10), pady=(5, 0))
        
        # 세 번째 행: 연결 버튼과 상태
        self.connect_btn = ttk.Button(com_frame, text="연결", command=self.toggle_connection)
        self.connect_btn.grid(row=2, column=0, pady=(10, 0))
        
        # 상태 표시
        self.status_var = tk.StringVar(value="연결 안됨")
        ttk.Label(com_frame, text="상태:").grid(row=2, column=1, padx=(20, 5), pady=(10, 0))
        ttk.Label(com_frame, textvariable=self.status_var).grid(row=2, column=2, pady=(10, 0))
        
        # 기능 프레임 (신호 품질, 메시지 전송)
        func_frame = ttk.LabelFrame(main_frame, text="기능", padding="5")
        func_frame.grid(row=1, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=(0, 10))
        
        # 신호 품질 모니터링
        ttk.Label(func_frame, text="신호 품질:").grid(row=0, column=0, padx=(0, 5))
        self.signal_var = tk.StringVar(value="알 수 없음")
        ttk.Label(func_frame, textvariable=self.signal_var, width=15).grid(row=0, column=1, padx=(0, 10))
        ttk.Button(func_frame, text="신호 확인", command=self.check_signal).grid(row=0, column=2, padx=(0, 10))
        ttk.Button(func_frame, text="연속 모니터링", command=self.toggle_signal_monitoring).grid(row=0, column=3)
        
        # 메시지 전송
        ttk.Label(func_frame, text="메시지:").grid(row=1, column=0, padx=(0, 5), pady=(5, 0))
        self.message_var = tk.StringVar()
        message_entry = ttk.Entry(func_frame, textvariable=self.message_var, width=40)
        message_entry.grid(row=1, column=1, columnspan=2, padx=(0, 10), pady=(5, 0))
        ttk.Button(func_frame, text="메시지 전송", command=self.send_message).grid(row=1, column=3, pady=(5, 0))
        
        # AT 명령 프레임
        at_frame = ttk.LabelFrame(main_frame, text="AT 명령", padding="5")
        at_frame.grid(row=2, column=0, columnspan=2, sticky=(tk.W, tk.E, tk.N, tk.S), pady=(0, 10))
        
        # AT 명령 입력
        ttk.Label(at_frame, text="AT 명령:").grid(row=0, column=0, sticky=tk.W, pady=(0, 5))
        self.at_command_var = tk.StringVar()
        self.at_command_entry = ttk.Entry(at_frame, textvariable=self.at_command_var, width=50)
        self.at_command_entry.grid(row=1, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=(0, 5))
        self.at_command_entry.bind('<Return>', lambda e: self.send_at_command())
        
        # 전송 버튼
        ttk.Button(at_frame, text="전송", command=self.send_at_command).grid(row=1, column=2, padx=(10, 0))
        
        # 응답 표시
        ttk.Label(at_frame, text="응답:").grid(row=2, column=0, sticky=tk.W, pady=(10, 5))
        self.response_text = scrolledtext.ScrolledText(at_frame, height=12, width=70)
        self.response_text.grid(row=3, column=0, columnspan=3, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        # 클리어 버튼
        ttk.Button(at_frame, text="화면 지우기", command=self.clear_response).grid(row=4, column=0, pady=(5, 0))
        
        # 그리드 가중치 설정
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)
        main_frame.columnconfigure(0, weight=1)
        main_frame.rowconfigure(2, weight=1)
        at_frame.columnconfigure(0, weight=1)
        at_frame.rowconfigure(3, weight=1)
        
        # 신호 모니터링 관련 변수
        self.monitoring = False
        self.monitor_thread = None
        
    def refresh_com_ports(self):
        """COM 포트 목록 새로고침"""
        ports = [port.device for port in serial.tools.list_ports.comports()]
        self.com_port_combo['values'] = ports
        if ports and not self.com_port_var.get():
            self.com_port_var.set(ports[0])
            
    def toggle_connection(self):
        """연결/해제 토글"""
        if not self.is_connected:
            self.connect()
        else:
            self.disconnect()
            
    def connect(self):
        """모뎀 연결"""
        port = self.com_port_var.get()
        if not port:
            messagebox.showerror("오류", "COM 포트를 선택해주세요.")
            return
            
        try:
            # 사용자 설정값 가져오기
            baudrate = int(self.baudrate_var.get())
            timeout = float(self.timeout_var.get())
            
            self.modem = RockBLOCK9603(port, baudrate=baudrate, timeout_s=timeout)
            # 명령어 로깅 콜백 설정
            self.modem.command_logger = lambda cmd: self.append_response(cmd)
            self.modem.open()
            self.is_connected = True
            
            self.connect_btn.config(text="해제")
            self.status_var.set("연결됨")
            self.com_port_combo.config(state="disabled")
            
            # 연결 확인
            self.append_response(f"연결됨 - 포트: {port}, 보드레이트: {baudrate}, 타임아웃: {timeout}초")
            self.append_response("모듈 확인 중...")
            try:
                info = self.modem.check_module()
                self.append_response(f"모듈 정보: {info}")
            except Exception as e:
                self.append_response(f"모듈 확인 오류: {e}")
                
        except ValueError as e:
            messagebox.showerror("설정 오류", f"잘못된 설정값: {e}")
        except Exception as e:
            messagebox.showerror("연결 오류", f"연결 실패: {e}")
            if self.modem:
                self.modem.close()
                self.modem = None
                
    def disconnect(self):
        """모뎀 해제"""
        # 신호 모니터링 중지
        if self.monitoring:
            self.stop_signal_monitoring()
            
        if self.modem:
            try:
                self.modem.close()
            except:
                pass
            self.modem = None
            
        self.is_connected = False
        self.connect_btn.config(text="연결")
        self.status_var.set("연결 안됨")
        self.signal_var.set("알 수 없음")
        self.com_port_combo.config(state="normal")
        self.append_response("연결 해제됨")
        
    def send_at_command(self):
        """AT 명령 전송"""
        if not self.is_connected or not self.modem:
            messagebox.showerror("오류", "먼저 연결해주세요.")
            return
            
        command = self.at_command_var.get().strip()
        if not command:
            return
            
        self.append_response(f"> {command}")
        
        try:
            # 명령 전송
            self.modem._write_line(command)
            
            # 응답 읽기
            deadline = time.time() + 5.0
            response_lines = []
            
            while time.time() < deadline:
                line = self.modem._read_line()
                if line:
                    response_lines.append(line)
                    if line in ("OK", "ERROR") or line.startswith("ERROR"):
                        break
                else:
                    time.sleep(0.1)
                    
            # 응답 표시
            for line in response_lines:
                self.append_response(f"< {line}")
                
        except Exception as e:
            self.append_response(f"오류: {e}")
            
        # 명령 입력창 초기화
        self.at_command_var.set("")
        
    def append_response(self, text):
        """응답 텍스트 추가"""
        self.response_text.insert(tk.END, f"{text}\n")
        self.response_text.see(tk.END)
        
    def clear_response(self):
        """응답 화면 지우기"""
        self.response_text.delete(1.0, tk.END)
        
    def check_signal(self):
        """신호 품질 확인"""
        if not self.is_connected or not self.modem:
            messagebox.showerror("오류", "먼저 연결해주세요.")
            return
            
        try:
            rssi = self.modem.get_signal()
            self.signal_var.set(f"RSSI: {rssi}")
            self.append_response(f"신호 품질: RSSI = {rssi}")
        except Exception as e:
            self.signal_var.set("오류")
            self.append_response(f"신호 확인 오류: {e}")
            
    def toggle_signal_monitoring(self):
        """신호 모니터링 토글"""
        if not self.is_connected or not self.modem:
            messagebox.showerror("오류", "먼저 연결해주세요.")
            return
            
        if not self.monitoring:
            self.start_signal_monitoring()
        else:
            self.stop_signal_monitoring()
            
    def start_signal_monitoring(self):
        """신호 모니터링 시작"""
        self.monitoring = True
        self.monitor_thread = threading.Thread(target=self._monitor_signal, daemon=True)
        self.monitor_thread.start()
        self.append_response("신호 모니터링 시작됨")
        
    def stop_signal_monitoring(self):
        """신호 모니터링 중지"""
        self.monitoring = False
        if self.monitor_thread:
            self.monitor_thread.join(timeout=1)
        self.append_response("신호 모니터링 중지됨")
        
    def _get_mo_status_message(self, mo_status: int) -> str:
        """MO status 코드를 의미있는 메시지로 변환"""
        status_map = {
            0: "성공적으로 전송됨",
            1: "성공적으로 전송됨 (MT 메시지 수신 대기 중)",
            2: "성공적으로 전송됨 (MT 메시지 큐에 있음)",
            32: "네트워크 오류 (타임아웃)",
            33: "네트워크 오류 (잘못된 응답)",
            34: "네트워크 오류 (잘못된 시퀀스)",
            35: "네트워크 오류 (무효한 CID)",
        }
        return status_map.get(mo_status, f"알 수 없는 상태 코드: {mo_status}")
    
    def _monitor_signal(self):
        """신호 모니터링 스레드"""
        while self.monitoring:
            try:
                rssi = self.modem.get_signal()
                now = time.strftime("%H:%M:%S")
                self.root.after(0, lambda r=rssi: self.signal_var.set(f"RSSI: {r}"))
                self.root.after(0, lambda t=now, r=rssi: self.append_response(f"[{t}] RSSI: {r}"))
            except Exception as e:
                self.root.after(0, lambda err=e: self.append_response(f"모니터링 오류: {err}"))
            time.sleep(2)
            
    def send_message(self):
        """메시지 전송"""
        if not self.is_connected or not self.modem:
            messagebox.showerror("오류", "먼저 연결해주세요.")
            return
            
        message = self.message_var.get().strip()
        if not message:
            messagebox.showerror("오류", "메시지를 입력해주세요.")
            return
            
        # 별도 스레드에서 메시지 전송
        def send_thread():
            try:
                self.root.after(0, lambda msg=message: self.append_response(f"메시지 전송 시작: {msg}"))
                
                # 신호 품질 확인 (전송 전) - 재시도 로직 포함
                rssi = -1
                max_retries = 3
                for retry in range(max_retries):
                    try:
                        rssi = self.modem.get_signal()
                        self.root.after(0, lambda r=rssi, attempt=retry+1: self.append_response(f"전송 전 신호 품질: RSSI = {r} (시도 {attempt}/{max_retries})"))
                        break
                    except Exception as e:
                        if retry < max_retries - 1:
                            self.root.after(0, lambda err=e, attempt=retry+1: self.append_response(f"⚠️ 신호 품질 확인 실패 (시도 {attempt}/{max_retries}): {err}"))
                            self.root.after(0, lambda: self.append_response("   → 재시도 중..."))
                            time.sleep(0.5)
                        else:
                            self.root.after(0, lambda err=e: self.append_response(f"⚠️ 신호 품질 확인 최종 실패: {err}"))
                            self.root.after(0, lambda: self.append_response("   → 계속 진행하지만 실패 가능성이 높습니다"))
                
                if rssi >= 0:
                    if rssi < 2:
                        self.root.after(0, lambda: self.append_response("⚠️ 경고: 신호 품질이 낮습니다 (RSSI < 2)"))
                        self.root.after(0, lambda: self.append_response("   → 전송 실패 가능성이 높습니다. 야외에서 시도하세요."))
                    elif rssi >= 2:
                        self.root.after(0, lambda: self.append_response(f"✅ 신호 품질 양호 (RSSI >= 2)"))
                
                # 버퍼 클리어
                try:
                    self.modem.clear_buffers()
                    self.root.after(0, lambda: self.append_response("버퍼 클리어 완료"))
                except Exception as e:
                    self.root.after(0, lambda err=e: self.append_response(f"⚠️ 버퍼 클리어 실패: {err}"))
                    # 버퍼 클리어 실패해도 계속 진행
                
                # 메시지 전송 (타임아웃을 더 길게 설정)
                try:
                    self.root.after(0, lambda: self.append_response("메시지 작성 중..."))
                    self.root.after(0, lambda: self.append_response("  → AT+SBDWT 명령 전송 중..."))
                    # write_payload_text는 내부적으로 READY를 기다리고 메시지를 전송함
                    self.modem.write_payload_text(message, ready_timeout_s=30.0, finalize_timeout_s=30.0)
                    self.root.after(0, lambda: self.append_response("  → READY 수신 완료, 메시지 데이터 전송 완료"))
                    self.root.after(0, lambda: self.append_response("  → OK 응답 대기 중..."))
                    self.root.after(0, lambda: self.append_response("메시지 작성 완료 (OK 수신)"))
                except RuntimeError as e:
                    error_msg = str(e)
                    self.root.after(0, lambda err=error_msg: self.append_response(f"❌ 메시지 작성 오류: {err}"))
                    if "메시지 길이 초과" in error_msg:
                        self.root.after(0, lambda: self.append_response("💡 해결 방법: 메시지를 340바이트 이하로 줄이세요"))
                    elif "메시지 형식 오류" in error_msg:
                        self.root.after(0, lambda: self.append_response("💡 해결 방법: 메시지 형식을 확인하세요"))
                    raise
                except TimeoutError as e:
                    error_msg = str(e)
                    self.root.after(0, lambda err=error_msg: self.append_response(f"❌ 메시지 작성 타임아웃: {err}"))
                    self.root.after(0, lambda: self.append_response("💡 가능한 원인:"))
                    self.root.after(0, lambda: self.append_response("  1. 모듈이 응답하지 않음 (재연결 필요)"))
                    self.root.after(0, lambda: self.append_response("  2. 시리얼 통신 버퍼 문제"))
                    self.root.after(0, lambda: self.append_response("  3. 모듈이 다른 작업 중"))
                    raise
                except Exception as e:
                    self.root.after(0, lambda err=e: self.append_response(f"메시지 작성 단계 오류: {err}"))
                    raise
                
                # 세션 시작 (타임아웃을 더 길게 설정)
                try:
                    self.root.after(0, lambda: self.append_response("세션 시작 중... (최대 120초 대기)"))
                    mo, mt = self.modem.initiate_session(max_wait_s=120.0)
                    
                    # MO status 코드 분석
                    mo_status_msg = self._get_mo_status_message(mo)
                    self.root.after(0, lambda mo_val=mo, mt_val=mt, msg=mo_status_msg: self.append_response(f"세션 결과 - MO: {mo_val} ({msg}), MT: {mt_val}"))
                    
                    # 전송 실패 확인
                    if mo >= 32:
                        error_msg = f"전송 실패! 오류 코드: {mo} - {mo_status_msg}"
                        self.root.after(0, lambda m=error_msg: self.append_response(f"❌ {m}"))
                        self.root.after(0, lambda: self.append_response("💡 해결 방법:"))
                        self.root.after(0, lambda: self.append_response("  1. 신호 품질(RSSI) 확인 (2 이상 권장)"))
                        self.root.after(0, lambda: self.append_response("  2. 야외에서 시도 (실내에서는 신호 약함)"))
                        self.root.after(0, lambda: self.append_response("  3. 전원 공급 상태 확인"))
                        self.root.after(0, lambda: self.append_response("  4. 20초 후 재시도"))
                        raise RuntimeError(error_msg)
                    elif mo in [0, 1, 2]:
                        self.root.after(0, lambda: self.append_response(f"✅ 전송 성공! (MO 상태: {mo})"))
                    else:
                        self.root.after(0, lambda: self.append_response(f"⚠️ 알 수 없는 상태 코드: {mo}"))
                        
                except Exception as e:
                    self.root.after(0, lambda err=e: self.append_response(f"세션 시작 단계 오류: {err}"))
                    raise
                
                # 수신 메시지 확인
                mt_text = self.modem.read_mt_message_text()
                if mt_text:
                    self.root.after(0, lambda txt=mt_text: self.append_response(f"수신 메시지: {txt}"))
                else:
                    self.root.after(0, lambda: self.append_response("수신 메시지 없음"))
                    
            except Exception as e:
                self.root.after(0, lambda err=e: self.append_response(f"메시지 전송 오류: {err}"))
                
        threading.Thread(target=send_thread, daemon=True).start()
        
    def run(self):
        """GUI 실행"""
        self.root.mainloop()


def poll_signal(modem: RockBLOCK9603, interval_s: float = 1.0, max_count: Optional[int] = None) -> None:
    count = 0
    while True:
        try:
            rssi = modem.get_signal()
            now = time.strftime("%H:%M:%S")
            print(f"[{now}] CSQ: {rssi}")
        except Exception as exc:
            print(f"CSQ read error: {exc}")
        count += 1
        if max_count is not None and count >= max_count:
            break
        time.sleep(max(0.1, interval_s))


def serial_terminal(port: str, baudrate: int = 19200) -> None:
    """Interactive serial terminal for direct AT command input"""
    modem = RockBLOCK9603(port, baudrate=baudrate)
    try:
        modem.open()
        print(f"Serial terminal opened on {port} at {baudrate} baud")
        print("Type AT commands (or 'quit' to exit):")
        print("-" * 50)
        
        while True:
            try:
                cmd = input("AT> ").strip()
                if cmd.lower() in ('quit', 'exit', 'q'):
                    break
                if not cmd:
                    continue
                    
                # Send command
                modem._write_line(cmd)
                
                # Read response with timeout
                deadline = time.time() + 5.0
                while time.time() < deadline:
                    line = modem._read_line()
                    if line:
                        print(f"< {line}")
                        if line in ("OK", "ERROR") or line.startswith("ERROR"):
                            break
                    else:
                        time.sleep(0.1)
                        
            except KeyboardInterrupt:
                print("\nTerminal interrupted")
                break
            except Exception as exc:
                print(f"Error: {exc}")
                
    finally:
        modem.close()
        print("Terminal closed")


def quick_send_text(port: str, message: str, csq_wait_s: float = 60.0, ready_timeout_s: float = 20.0, finalize_timeout_s: float = 40.0, session_wait_s: float = 120.0) -> Tuple[int, int, Optional[str]]:
    modem = RockBLOCK9603(port)
    try:
        modem.open()
        _ = modem.check_module()
        # Wait for signal quality to become usable (>= 2 recommended)
        start = time.time()
        rssi = modem.get_signal()
        while rssi < 2 and time.time() - start < csq_wait_s:
            time.sleep(3)
            rssi = modem.get_signal()
        modem.clear_buffers()
        modem.write_payload_text(message, ready_timeout_s=ready_timeout_s, finalize_timeout_s=finalize_timeout_s)
        mo, mt = modem.initiate_session(max_wait_s=session_wait_s)
        mt_text = modem.read_mt_message_text()
        return mo, mt, mt_text
    finally:
        modem.close()


if __name__ == "__main__":
    import argparse
    import sys

    parser = argparse.ArgumentParser(description="RockBLOCK 9603 quick sender")
    parser.add_argument("--port", required=False, help="Serial port (e.g., COM3)")
    parser.add_argument("--msg", required=False, default=None, help="Text message to send")
    parser.add_argument("--csq-wait", type=float, default=60.0, help="Max seconds to wait for RSSI>=2")
    parser.add_argument("--ready-wait", type=float, default=20.0, help="Max seconds to wait for SBDWT READY")
    parser.add_argument("--finalize-wait", type=float, default=40.0, help="Max seconds to wait for SBDWT finalize OK")
    parser.add_argument("--session-wait", type=float, default=120.0, help="Max seconds to wait for SBDIX session result")
    parser.add_argument("--csq-poll", action="store_true", help="Continuously print CSQ and exit without sending")
    parser.add_argument("--csq-interval", type=float, default=1.0, help="Polling interval seconds for CSQ")
    parser.add_argument("--csq-count", type=int, default=None, help="Number of CSQ samples before exit (default: infinite)")
    parser.add_argument("--terminal", action="store_true", help="Open interactive serial terminal")
    parser.add_argument("--baudrate", type=int, default=19200, help="Serial baudrate (default: 19200)")
    parser.add_argument("--gui", action="store_true", help="Open GUI interface")
    args = parser.parse_args()

    # GUI 모드
    if args.gui:
        app = RockBLOCK9603GUI()
        app.run()
    elif args.__dict__["terminal"]:
        if not args.port:
            print("오류: --port가 필요합니다.")
            sys.exit(1)
        serial_terminal(args.port, baudrate=args.__dict__["baudrate"])
    elif args.__dict__["csq_poll"]:
        if not args.port:
            print("오류: --port가 필요합니다.")
            sys.exit(1)
        modem = RockBLOCK9603(args.port)
        try:
            modem.open()
            _ = modem.check_module()
            poll_signal(modem, interval_s=args.__dict__["csq_interval"], max_count=args.__dict__["csq_count"]) 
        finally:
            modem.close()
    else:
        if not args.port:
            print("오류: --port가 필요합니다.")
            sys.exit(1)
        if args.msg is None:
            raise SystemExit("--msg is required when not using --csq-poll")
        mo, mt, mt_text = quick_send_text(
            args.port,
            args.msg,
            csq_wait_s=args.__dict__["csq_wait"],
            ready_timeout_s=args.__dict__["ready_wait"],
            finalize_timeout_s=args.__dict__["finalize_wait"],
            session_wait_s=args.__dict__["session_wait"],
        )
        print(f"MO status: {mo}, MT status: {mt}")
        if mt_text is not None:
            print(f"MT text: {mt_text}")
        else:
            print("No MT message.")


