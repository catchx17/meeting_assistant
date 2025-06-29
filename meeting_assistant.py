import tkinter as tk
from tkinter import ttk, scrolledtext, filedialog, messagebox
import json
import os
import threading
import time
import sounddevice as sd
import numpy as np
from datetime import datetime
import wave
import websocket
import time
import asyncio
import ssl
import aiohttp
import uuid
import docx
import logging
import soundfile as sf

# 设置日志记录
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Constants
SAMPLE_RATE = 16000  # Audio sample rate in Hz
CHUNK_SIZE = 16000   # Audio chunk size (1 second of audio)
WINDOW_SIZE = "800x600"  # Default window size
VERSION = "v1.0.0"  # 版本号
AUTHOR = "合肥格力信息技术科"  # 作者信息

# Default prompts
DEFAULT_FUNASR_URL = "wss://www.funasr.com:10096"

# Dify Workflow Configuration
DEFAULT_DIFY_API_URL = "https://api.dify.ai/v1"  # Dify API地址
DEFAULT_DIFY_API_KEY = "app-CFcjT1jG9v0Nqa7Ru6W8tq4F"  # Dify Workflow API密钥

# Department list with template files
DEPARTMENTS = [
    "生产计划部",
    "总经办",
    "物流部"
]

# Template placeholders
TEMPLATE_PLACEHOLDERS = {
    "会议内容": "{{meeting_content}}",
    "会议时间": "{{meeting_date}}"
}

class LoadingWindow:
    def __init__(self, parent, title="处理中"):
        self.window = tk.Toplevel(parent)
        self.window.title(title)
        # 设置窗口大小和位置
        window_width = 300
        window_height = 150
        screen_width = self.window.winfo_screenwidth()
        screen_height = self.window.winfo_screenheight()
        x = (screen_width - window_width) // 2
        y = (screen_height - window_height) // 2
        self.window.geometry(f"{window_width}x{window_height}+{x}+{y}")
        self.window.resizable(False, False)
        
        # 设置窗口始终置顶
        self.window.attributes('-topmost', True)
        
        # 移除标题栏的最小化和最大化按钮
        self.window.attributes('-toolwindow', True)
        
        # 创建加载动画
        self.canvas = tk.Canvas(self.window, width=50, height=50, bg='white')
        self.canvas.pack(pady=10)
        
        # 创建进度文本
        self.progress_label = ttk.Label(self.window, text="正在生成会议纪要...", font=('Arial', 10))
        self.progress_label.pack(pady=5)
        
        # 创建详细进度文本
        self.detail_label = ttk.Label(self.window, text="", font=('Arial', 9))
        self.detail_label.pack(pady=5)
        
        # 初始化加载动画
        self.angle = 0
        self.draw_loading_circle()
        
    def draw_loading_circle(self):
        self.canvas.delete("all")
        # 绘制圆弧
        self.canvas.create_arc(10, 10, 40, 40, 
                             start=self.angle, 
                             extent=30,
                             fill='blue')
        self.angle = (self.angle + 10) % 360
        self.window.after(50, self.draw_loading_circle)
        
    def update_progress(self, text, detail=""):
        self.progress_label.config(text=text)
        self.detail_label.config(text=detail)
        
    def close(self):
        self.window.destroy()

class MeetingAssistant:
    def __init__(self, root):
        """Initialize the Meeting Assistant application"""
        self.root = root
        self.root.title("会议纪要小助手")
        self.root.geometry(WINDOW_SIZE)
        
        # Initialize variables
        self.is_recording = False
        self.audio_data = []
        self.current_text = ""
        
        # Load configuration
        self.load_configuration()
        
        # Setup UI
        self.setup_ui()
        
    def load_configuration(self):
        """Initialize default configuration"""
        self.language = 'cn'
        self.funasr_url = DEFAULT_FUNASR_URL
        self.dify_api_url = DEFAULT_DIFY_API_URL
        self.dify_api_key = DEFAULT_DIFY_API_KEY

    def setup_ui(self):
        """Setup the main user interface"""
        # Create main frame
        self.main_frame = ttk.Frame(self.root)
        self.main_frame.pack(fill='both', expand=True)
        
        # Create notebook for tabs
        self.notebook = ttk.Notebook(self.main_frame)
        self.notebook.pack(expand=True, fill='both', padx=5, pady=5)
        
        # Create tabs
        self.realtime_tab = ttk.Frame(self.notebook)
        self.settings_tab = ttk.Frame(self.notebook)
        
        self.notebook.add(self.realtime_tab, text="会议实时转录")
        self.notebook.add(self.settings_tab, text="设置")
        
        # Create status bar
        self.setup_status_bar()
        
        # Setup tab contents
        self.setup_realtime_tab()
        self.setup_settings_tab()
        
        # 启动时检查一次服务状态
        threading.Thread(target=self._check_funasr, daemon=True).start()

    def setup_status_bar(self):
        """Setup the status bar"""
        self.status_frame = ttk.Frame(self.main_frame)
        self.status_frame.pack(fill='x', side='bottom', padx=5, pady=2)
        
        # 左侧 - FunASR status
        self.funasr_status = ttk.Label(self.status_frame, text="FunASR: 检查中...", font=('Arial', 9))
        self.funasr_status.pack(side='left', padx=5)
        
        # 右侧 - 版本号和作者信息
        version_info = f"{VERSION} - {AUTHOR}"
        self.version_label = ttk.Label(self.status_frame, text=version_info, font=('Arial', 9))
        self.version_label.pack(side='right', padx=5)

    def setup_realtime_tab(self):
        """Setup the transcription tab"""
        # Control frame
        control_frame = ttk.Frame(self.realtime_tab)
        control_frame.pack(fill='x', padx=5, pady=5)
        
        # Recording controls
        self.start_button = ttk.Button(control_frame, text="开始录音", command=self.start_recording)
        self.start_button.pack(side='left', padx=5)
        
        self.stop_button = ttk.Button(control_frame, text="停止录音", command=self.stop_recording, state='disabled')
        self.stop_button.pack(side='left', padx=5)
        
        # Export button
        self.export_button = ttk.Button(control_frame, text="导出音频", command=self.export_audio, state='disabled')
        self.export_button.pack(side='left', padx=5)
        
        # Export text button
        self.export_text_button = ttk.Button(control_frame, text="导出文本", command=self.export_text, state='disabled')
        self.export_text_button.pack(side='left', padx=5)
        
        # Summary button
        self.summary_button = ttk.Button(control_frame, text="生成纪要", command=self.generate_summary, state='disabled')
        self.summary_button.pack(side='left', padx=5)

        # Frame for real-time recognition
        realtime_frame = ttk.LabelFrame(self.realtime_tab, text="实时识别结果")
        realtime_frame.pack(fill='x', padx=5, pady=5)
        
        self.realtime_text = scrolledtext.ScrolledText(realtime_frame, wrap=tk.WORD, height=3)
        self.realtime_text.pack(fill='x', padx=5, pady=5)
        
        # Frame for final transcription
        transcription_frame = ttk.LabelFrame(self.realtime_tab, text="最终转录结果")
        transcription_frame.pack(fill='both', expand=True, padx=5, pady=5)
        
        self.transcription_text = scrolledtext.ScrolledText(transcription_frame, wrap=tk.WORD, height=15)
        self.transcription_text.pack(fill='both', expand=True, padx=5, pady=5)
        
        # 添加状态标签
        self.status_label = ttk.Label(self.realtime_tab, text="", foreground="blue")
        self.status_label.pack(side='left', padx=5)
        
        # 添加进度条
        self.progress_frame = ttk.Frame(self.realtime_tab)
        self.progress_frame.pack(fill='x', padx=5, pady=5)
        self.progress_bar = ttk.Progressbar(self.progress_frame, mode='determinate', length=300)
        self.progress_bar.pack(fill='x', padx=5, pady=5)
        self.progress_bar.pack_forget()  # 初始时隐藏进度条

    def setup_settings_tab(self):
        settings_frame = ttk.Frame(self.settings_tab)
        settings_frame.pack(fill='both', expand=True, padx=5, pady=5)
        
        # FunASR settings
        ttk.Label(settings_frame, text="FunASR服务地址:").grid(row=0, column=0, sticky='w', padx=5, pady=5)
        self.funasr_url_entry = ttk.Entry(settings_frame, width=50)
        self.funasr_url_entry.insert(0, self.funasr_url)
        self.funasr_url_entry.grid(row=0, column=1, padx=5, pady=5)
        
        # Dify settings
        ttk.Label(settings_frame, text="Dify API Key:").grid(row=1, column=0, sticky='w', padx=5, pady=5)
        self.dify_api_key_entry = ttk.Entry(settings_frame, width=50, show="*")
        self.dify_api_key_entry.insert(0, getattr(self, "dify_api_key", ""))
        self.dify_api_key_entry.grid(row=1, column=1, padx=5, pady=5)

        ttk.Label(settings_frame, text="Dify API 地址:").grid(row=2, column=0, sticky='w', padx=5, pady=5)
        self.dify_api_url_entry = ttk.Entry(settings_frame, width=50)
        self.dify_api_url_entry.insert(0, getattr(self, "dify_api_url", "https://api.dify.ai/v1"))
        self.dify_api_url_entry.grid(row=2, column=1, padx=5, pady=5)
        
        # Save button
        self.save_settings_button = ttk.Button(settings_frame, text="保存设置", command=self.save_settings)
        self.save_settings_button.grid(row=8, column=0, columnspan=2, pady=20)
        
    def on_message(self, ws, message):
        """Handle incoming WebSocket messages"""
        try:
            msg_json = json.loads(message)
            if 'text' not in msg_json:
                return
                
            text = msg_json['text'].strip()
            if not text:
                return
                
            # If it's a final offline result
            if msg_json.get('mode') == '2pass-offline':
                self.handle_final_transcription(text)
            else:
                self.handle_realtime_transcription(text)
                
        except Exception as e:
            print(f"Error processing message: {e}")
            print(f"Message content: {repr(message)}")

    def handle_final_transcription(self, text):
        """Handle final transcription result"""
        if not text:
            return
            
        # 使用after方法确保在主线程中更新UI
        self.root.after(0, lambda: self._update_final_transcription(text))
        
    def handle_realtime_transcription(self, text):
        """Handle real-time transcription result"""
        if not text:
            return
            
        # 使用after方法确保在主线程中更新UI
        self.root.after(0, lambda: self._update_realtime_transcription(text))
        
    def _update_final_transcription(self, text):
        """Update final transcription text in the main thread"""
        try:
            self.transcription_text.insert(tk.END, text + '\n')
            self.transcription_text.see(tk.END)
            self.realtime_text.delete('1.0', tk.END)
            
            # 启用相关按钮
            self.export_text_button.config(state='normal')
            self.summary_button.config(state='normal')
            
            # 记录日志
            logger.info(f"已添加最终转录结果: {text[:100]}...")
        except Exception as e:
            logger.error(f"更新最终转录文本时出错: {str(e)}")

    def _update_realtime_transcription(self, text):
        """Update real-time transcription text in the main thread"""
        try:
            self.realtime_text.delete('1.0', tk.END)
            self.realtime_text.insert(tk.END, text)
            self.realtime_text.see(tk.END)
        except Exception as e:
            logger.error(f"更新实时转录文本时出错: {str(e)}")

    def on_error(self, ws, error):
        """Handle WebSocket errors"""
        print(f"WebSocket error: {error}")
        messagebox.showerror("错误", f"WebSocket错误: {str(error)}")
        
    def on_close(self, ws, close_status_code, close_msg):
        """Handle WebSocket connection closure"""
        print("WebSocket connection closed")
        
    def on_open(self, ws):
        """Handle WebSocket connection opening"""
        print("WebSocket connection opened")
        # Send initial configuration
        config = {
            "chunk_size": [5, 10, 5],
            "wav_name": "python_client",
            "is_speaking": True,
            "chunk_interval": 10,
            "itn": True,
            "mode": "2pass"
        }
        ws.send(json.dumps(config))

    def start_recording(self):
        """Start audio recording and real-time transcription"""
        try:
            self.is_recording = True
            self.audio_data = []
            self.update_button_states(recording=True)
            
            # Connect to WebSocket
            websocket.enableTrace(False)
            self.ws = websocket.WebSocketApp(
                self.funasr_url,
                on_message=self.on_message,
                on_error=self.on_error,
                on_close=self.on_close,
                on_open=self.on_open
            )
            # Start WebSocket connection in a separate thread
            self.ws_thread = threading.Thread(target=lambda: self.ws.run_forever(sslopt={"cert_reqs": ssl.CERT_NONE}))
            self.ws_thread.daemon = True
            self.ws_thread.start()
            
            # Start audio recording
            def record_audio():
                try:
                    with sd.InputStream(callback=self.audio_callback, 
                                     channels=1, 
                                     samplerate=SAMPLE_RATE):
                        while self.is_recording:
                            sd.sleep(100)
                except Exception as e:
                    print(f"Error in audio recording: {e}")
                    self.stop_recording()
                    messagebox.showerror("错误", f"录音出错：{str(e)}")
            
            self.record_thread = threading.Thread(target=record_audio)
            self.record_thread.start()
            
        except Exception as e:
            self.is_recording = False
            messagebox.showerror("错误", f"启动录音时出错：{str(e)}")
            self.update_button_states()

    def update_button_states(self, recording=False):
        """Update button states based on recording status"""
        if recording:
            self.start_button.config(state='disabled')
            self.stop_button.config(state='normal')
            self.export_button.config(state='disabled')
            self.export_text_button.config(state='disabled')
            self.summary_button.config(state='disabled')
        else:
            self.start_button.config(state='normal')
            self.stop_button.config(state='disabled')
            # Only enable export buttons if there is audio data
            has_audio = len(self.audio_data) > 0 if hasattr(self, 'audio_data') else False
            has_text = len(self.transcription_text.get('1.0', tk.END).strip()) > 0
            self.export_button.config(state='normal' if has_audio else 'disabled')
            self.export_text_button.config(state='normal' if has_text else 'disabled')
            self.summary_button.config(state='normal' if has_text else 'disabled')

    def audio_callback(self, indata, frames, time, status):
        """Callback function for audio recording"""
        if status:
            print(f"Audio callback status: {status}")
        if self.is_recording:
            try:
                # Add audio data to buffer
                self.audio_data.extend(indata.flatten())
                # Send audio data if WebSocket is connected
                if self.ws and self.ws.sock and self.ws.sock.connected:
                    audio_bytes = (indata * 32767).astype(np.int16).tobytes()
                    self.ws.send(audio_bytes, websocket.ABNF.OPCODE_BINARY)
            except Exception as e:
                print(f"Error in audio callback: {e}")

    def pause_recording(self):
        self.is_recording = False
        self.start_button.config(state='normal')
        
    def stop_recording(self):
        self.is_recording = False
        self.start_button.config(state='normal')
        self.stop_button.config(state='disabled')
        self.export_button.config(state='normal')
        
        # Close WebSocket connection
        if self.ws:
            try:
                self.ws.close()
            except Exception as e:
                print(f"Error closing WebSocket: {e}")
            
        # Convert audio data to numpy array
        audio_array = np.array(self.audio_data)
        
    def _update_transcription_text(self, text):
        self.transcription_text.insert(tk.END, text + '\n')
        self.transcription_text.see(tk.END)
        # Enable optimize button
        self.summary_button.config(state='normal')

    def _handle_transcription_error(self, error, window):
        window.destroy()
        messagebox.showerror("错误", f"转录错误: {str(error)}")

    def _update_widget_safely(self, widget, method, **kwargs):
        """Safely update a widget by checking if it still exists"""
        try:
            if widget.winfo_exists():
                getattr(widget, method)(**kwargs)
        except Exception as e:
            print(f"Error updating widget: {e}")

    def _close_progress_window(self, window):
        """Safely close the progress window"""
        try:
            if window.winfo_exists():
                window.destroy()
        except Exception as e:
            print(f"Error closing window: {e}")
        
    def transcribe_audio(self, audio_file):
        try:
            # Create a progress window
            progress_window = tk.Toplevel(self.root)
            progress_window.title("转录进度")
            progress_window.geometry("300x150")
            
            # Add progress information
            status_label = ttk.Label(progress_window, text="状态：准备连接...")
            status_label.pack(pady=10)
            
            progress_label = ttk.Label(progress_window, text="正在转录音频...")
            progress_label.pack(pady=10)
            
            # Add a progress bar
            progress_bar = ttk.Progressbar(progress_window, mode='indeterminate')
            progress_bar.pack(pady=10, padx=20, fill='x')
            progress_bar.start()
            
            # Create an event to signal when the connection is ready
            connection_ready = threading.Event()
            
            # Connect to WebSocket for transcription
            def on_transcription_message(ws, message):
                try:
                    msg_json = json.loads(message)
                    if 'text' in msg_json:
                        text = msg_json['text'].strip()
                        if text:
                            # Update UI in the main thread
                            self.root.after(0, lambda: self._update_transcription_text(text))
                except Exception as e:
                    print(f"Error processing transcription message: {e}")

            def on_transcription_error(ws, error):
                print(f"Transcription WebSocket error: {error}")
                connection_ready.set()  # Ensure the event is set in case of error
                self.root.after(0, lambda: self._handle_transcription_error(error, progress_window))

            def on_transcription_close(ws, close_status_code, close_msg):
                print("Transcription WebSocket connection closed")
                connection_ready.set()  # Ensure the event is set when connection closes
                self.root.after(0, lambda: self._close_progress_window(progress_window))

            def on_transcription_open(ws):
                print("Transcription WebSocket connection opened")
                # Update status in main thread
                self.root.after(0, lambda: self._update_widget_safely(
                    status_label, 'config', text="状态：已连接"))
                
                # Send initial configuration
                try:
                    config = {
                        "wav_name": os.path.basename(audio_file),
                        "is_speaking": False,
                        "itn": True,
                        "mode": "2pass"
                    }
                    ws.send(json.dumps(config))
                    connection_ready.set()  # Signal that the connection is ready
                except Exception as e:
                    print(f"Error sending config: {e}")
                    ws.close()
                    self.root.after(0, lambda: self._handle_transcription_error(e, progress_window))

            # Clear existing text
            self.transcription_text.delete('1.0', tk.END)
            
            # Create WebSocket connection
            ws = websocket.WebSocketApp(
                self.funasr_url,
                on_message=on_transcription_message,
                on_error=on_transcription_error,
                on_close=on_transcription_close,
                on_open=on_transcription_open
            )
            # Start WebSocket connection in a separate thread
            ws_thread = threading.Thread(target=lambda: ws.run_forever(sslopt={"cert_reqs": ssl.CERT_NONE}))
            ws_thread.daemon = True
            ws_thread.start()
            
            # Wait for connection to be ready (with timeout)
            if not connection_ready.wait(timeout=10):  # 10 seconds timeout
                self.root.after(0, lambda: self._handle_transcription_error("连接超时", progress_window))
                return
                
            # Update status
            self.root.after(0, lambda: self._update_widget_safely(
                status_label, 'config', text="状态：正在发送音频..."))
                
            # Function to send audio data
            def send_audio_data():
                try:
                    with wave.open(audio_file, 'rb') as wav_file:
                        chunk_size = 16000  # 1 second of audio at 16kHz
                        total_frames = wav_file.getnframes()
                        frames_sent = 0
                        
                        while True:
                            if not ws.sock:  # Check if connection is still alive
                                raise Exception("WebSocket connection lost")
                            
                            audio_chunk = wav_file.readframes(chunk_size)
                            if not audio_chunk:
                                break
                                
                            if ws.sock:  # Double check before sending
                                ws.send(audio_chunk, websocket.ABNF.OPCODE_BINARY)
                                frames_sent += len(audio_chunk)
                                # Update progress in main thread
                                progress = min(100, int(frames_sent * 100 / total_frames))
                                self.root.after(0, lambda p=progress: self._update_widget_safely(
                                    progress_label, 'config', text=f"正在转录音频...{p}%"))
                                time.sleep(0.01)  # Add small delay to prevent overwhelming the server
                    
                    # Update status
                    self.root.after(0, lambda: self._update_widget_safely(
                        status_label, 'config', text="状态：正在完成转录..."))
                    
                    # Wait a moment before closing to ensure all data is processed
                    time.sleep(2)
                    if ws.sock:
                        ws.close()
                except Exception as e:
                    print(f"Error sending audio data: {e}")
                    if ws.sock:
                        ws.close()
                    self.root.after(0, lambda: self._handle_transcription_error(e, progress_window))
            
            # Start sending audio data in a separate thread
            audio_thread = threading.Thread(target=send_audio_data)
            audio_thread.daemon = True
            audio_thread.start()
            
        except Exception as e:
            self.root.after(0, lambda: self._handle_transcription_error(e, progress_window))
            
    def export_audio(self):
        """Export recorded audio to a WAV file"""
        if not self.audio_data:
            messagebox.showwarning("警告", "没有可导出的音频数据")
            return
            
        try:
            # Convert audio data to numpy array
            audio_array = np.array(self.audio_data)
            
            # Open file save dialog
            file_path = filedialog.asksaveasfilename(
                defaultextension=".wav",
                filetypes=[("WAV files", "*.wav")],
                initialfile=f"会议录音_{datetime.now().strftime('%Y%m%d_%H%M%S')}.wav"
            )
            
            if file_path:
                # Save audio file using soundfile
                sf.write(file_path, audio_array, SAMPLE_RATE)
                messagebox.showinfo("成功", "音频导出成功")
        except Exception as e:
            print(f"Error exporting audio: {e}")
            messagebox.showerror("错误", f"导出音频时出错：{str(e)}")

    def process_template(self, template, text=""):
        """Process template string by replacing placeholders with actual content"""
        result = template
        
        # Replace text placeholder
        if "{{text}}" in result:
            result = result.replace("{{text}}", text)
            
        return result

    def add_optimization_buttons(self, window, button_frame, optimized_text):
        """Add buttons to the optimization window"""
        def apply_optimization():
            self.transcription_text.delete("1.0", tk.END)
            self.transcription_text.insert("1.0", optimized_text)
            window.destroy()
        
        apply_button = ttk.Button(button_frame, text="应用优化", command=apply_optimization)
        apply_button.pack(side='left', padx=5)
        
        cancel_button = ttk.Button(button_frame, text="取消", command=window.destroy)
        cancel_button.pack(side='left', padx=5)

    def generate_summary(self):
        """Generate meeting summary"""
        # 如果正在录音，先停止录音
        if self.is_recording:
            self.stop_recording()
        
        # 获取转写文本
        text = self.transcription_text.get('1.0', tk.END).strip()
        
        if not text:
            messagebox.showwarning("警告", "没有可总结的文本")
            return
            
        # 显示进度条
        self.progress_bar.pack(fill='x', padx=5, pady=5)
        self.progress_bar['value'] = 0
        
        # 禁用生成按钮
        self.summary_button.config(state='disabled')
        
        # 开始生成过程
        self.generate_summary_with_template(text)

    def generate_summary_with_template(self, text):
        """Generate summary and fill it into the template"""
        try:
            # 创建加载窗口
            loading_window = LoadingWindow(self.root, "生成会议纪要")
            
            async def process():
                try:
                    # 准备请求数据
                    headers = {
                        "Authorization": f"Bearer {DEFAULT_DIFY_API_KEY}",
                        "Content-Type": "application/json"
                    }
                    
                    data = {
                        "inputs": {
                            "content": text
                        },
                        "response_mode": "blocking",
                        "user": str(uuid.uuid4())
                    }
                    
                    # 更新加载窗口状态
                    self.root.after(0, lambda: loading_window.update_progress(
                        "正在分析会议内容...",
                        "正在连接服务器"
                    ))
                    
                    # 创建SSL上下文
                    ssl_context = ssl.create_default_context()
                    ssl_context.check_hostname = False
                    ssl_context.verify_mode = ssl.CERT_NONE
                    
                    # 配置连接器
                    connector = aiohttp.TCPConnector(ssl=ssl_context)
                    
                    # 设置超时时间
                    timeout = aiohttp.ClientTimeout(total=300)  # 5分钟超时
                    
                    async with aiohttp.ClientSession(connector=connector, timeout=timeout) as session:
                        # 更新加载窗口状态
                        self.root.after(0, lambda: loading_window.update_progress(
                            "正在生成会议纪要...",
                            "请耐心等待，这可能需要一些时间"
                        ))
                        
                        async with session.post(
                            f"{DEFAULT_DIFY_API_URL}/workflows/run",
                            headers=headers,
                            json=data,
                            raise_for_status=True
                        ) as response:
                            response_text = await response.text()
                            
                            try:
                                result = json.loads(response_text)
                            except json.JSONDecodeError as e:
                                raise Exception(f"解析响应失败: {str(e)}")
                            
                            # 检查响应结构
                            if "data" not in result:
                                raise Exception(f"API响应格式错误: {json.dumps(result, ensure_ascii=False)}")
                            
                            # 检查工作流执行状态
                            workflow_status = result["data"].get("status")
                            if workflow_status != "succeeded":
                                error_msg = result["data"].get("error", "未知错误")
                                raise Exception(f"工作流执行失败: {error_msg}")
                            
                            # 获取输出内容
                            outputs = result["data"].get("outputs", {})
                            if not outputs:
                                raise Exception("API返回的输出内容为空")
                            
                            # 更新加载窗口状态
                            self.root.after(0, lambda: loading_window.update_progress(
                                "正在处理结果...",
                                "即将完成"
                            ))
                            
                            # 解析输出内容
                            try:
                                output = outputs.get("output", {})
                                title = output.get("title", "")
                                meeting_content = output.get("meeting_content", "")
                                meeting_summary = output.get("meeting_summary", "")
                                
                                # 检查所有必需字段是否存在且非空
                                if not all([title, meeting_content, meeting_summary]):
                                    missing_fields = []
                                    if not title: missing_fields.append("title")
                                    if not meeting_content: missing_fields.append("meeting_content")
                                    if not meeting_summary: missing_fields.append("meeting_summary")
                                    raise Exception(f"输出内容不完整，缺少字段: {', '.join(missing_fields)}")
                                    
                            except Exception as e:
                                raise Exception(f"解析输出失败: {str(e)}")
                            
                            # 创建预览窗口
                            content_dict = {
                                "title": title,
                                "meeting_content": meeting_content,
                                "meeting_summary": meeting_summary
                            }
                            
                            # 关闭加载窗口并显示预览
                            self.root.after(0, lambda: [
                                loading_window.close(),
                                self.create_preview_window("预览会议纪要", content_dict)
                            ])
                            
                except aiohttp.ClientError as e:
                    error_msg = str(e)
                    if "Cannot connect to host" in error_msg:
                        error_msg = "无法连接到API服务器，请检查网络连接"
                    raise Exception(f"API调用失败: {error_msg}")
                    
                except Exception as e:
                    logger.error(f"处理工作流时出错: {str(e)}", exc_info=True)
                    error_msg = str(e)
                    # 关闭加载窗口并显示错误
                    self.root.after(0, lambda: [
                        loading_window.close(),
                        messagebox.showerror("错误", error_msg)
                    ])
                finally:
                    # 恢复按钮状态
                    self.root.after(0, lambda: self.summary_button.config(state='normal'))
            
            # 在新线程中运行异步任务
            def run_async():
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
                loop.run_until_complete(process())
                loop.close()
            
            # 启动后台线程
            threading.Thread(target=run_async, daemon=True).start()
            
        except Exception as e:
            logger.error(f"生成会议纪要时出错: {str(e)}")
            if 'loading_window' in locals():
                loading_window.close()
            messagebox.showerror("错误", f"生成会议纪要时出错：{str(e)}")
            # 恢复按钮状态
            self.summary_button.config(state='normal')

    def create_preview_window(self, title, content_dict):
        """Create a preview window for the generated summary"""
        preview_window = tk.Toplevel(self.root)
        preview_window.title("预览会议纪要")
        preview_window.geometry("800x600")
        
        # 创建主框架
        main_frame = ttk.Frame(preview_window)
        main_frame.pack(fill='both', expand=True, padx=10, pady=10)
        
        # 标题
        title_frame = ttk.Frame(main_frame)
        title_frame.pack(fill='x', pady=(0, 10))
        ttk.Label(title_frame, text="标题：", font=('Arial', 12, 'bold')).pack(side='left')
        ttk.Label(title_frame, text=content_dict.get("title", ""), font=('Arial', 12)).pack(side='left', fill='x', expand=True)
        
        # 会议内容
        content_frame = ttk.LabelFrame(main_frame, text="会议内容")
        content_frame.pack(fill='both', expand=True, pady=(0, 10))
        content_text = scrolledtext.ScrolledText(content_frame, wrap=tk.WORD, height=10)
        content_text.pack(fill='both', expand=True, padx=5, pady=5)
        content_text.insert('1.0', content_dict.get("meeting_content", ""))
        content_text.config(state='disabled')
        
        # 会议总结
        summary_frame = ttk.LabelFrame(main_frame, text="会议总结")
        summary_frame.pack(fill='both', expand=True, pady=(0, 10))
        summary_text = scrolledtext.ScrolledText(summary_frame, wrap=tk.WORD, height=5)
        summary_text.pack(fill='both', expand=True, padx=5, pady=5)
        summary_text.insert('1.0', content_dict.get("meeting_summary", ""))
        summary_text.config(state='disabled')
        
        # 按钮框架
        button_frame = ttk.Frame(main_frame)
        button_frame.pack(fill='x', pady=(10, 0))
        
        # 保存按钮
        save_button = ttk.Button(button_frame, text="导出word版本", command=lambda: self.save_preview(preview_window, content_dict))
        save_button.pack(side='left', padx=5)
        
        # 重新生成按钮
        regenerate_button = ttk.Button(button_frame, text="重新生成", command=lambda: self.regenerate_summary(preview_window))
        regenerate_button.pack(side='left', padx=5)
        
        # 取消按钮
        cancel_button = ttk.Button(button_frame, text="取消", command=preview_window.destroy)
        cancel_button.pack(side='right', padx=5)
        
        return preview_window

    def save_preview(self, preview_window, content_dict):
        """Save the preview content to a Word document"""
        try:
            # 创建保存对话框窗口
            save_dialog = tk.Toplevel(preview_window)
            save_dialog.title("保存会议纪要")
            save_dialog.geometry("400x200")
            
            # 创建部门选择框架
            dept_frame = ttk.Frame(save_dialog)
            dept_frame.pack(fill='x', padx=10, pady=10)
            ttk.Label(dept_frame, text="选择部门：").pack(side='left')
            dept_var = tk.StringVar(value=DEPARTMENTS[0])
            dept_combo = ttk.Combobox(
                dept_frame,
                textvariable=dept_var,
                values=DEPARTMENTS,
                state="readonly",
                width=15
            )
            dept_combo.pack(side='left', padx=5)
            
            # 创建按钮框架
            button_frame = ttk.Frame(save_dialog)
            button_frame.pack(fill='x', padx=10, pady=10)
            
            def do_save():
                department = dept_var.get()
                # 生成保存文件名
                current_time = datetime.now().strftime("%Y%m%d_%H%M%S")
                save_path = filedialog.asksaveasfilename(
                    title="保存会议纪要",
                    initialfile=f"{department}会议纪要_{current_time}.docx",
                    defaultextension=".docx",
                    filetypes=[("Word文档", "*.docx")]
                )
                
                if save_path:
                    # 直接使用选择的保存路径
                    self.fill_template_and_save_direct(content_dict, department, save_path)
                    save_dialog.destroy()
                    preview_window.destroy()
            
            # 保存按钮
            save_button = ttk.Button(button_frame, text="保存", command=do_save)
            save_button.pack(side='left', padx=5)
            
            # 取消按钮
            cancel_button = ttk.Button(button_frame, text="取消", command=save_dialog.destroy)
            cancel_button.pack(side='right', padx=5)
            
        except Exception as e:
            logger.error(f"保存预览内容时出错: {str(e)}")
            messagebox.showerror("错误", f"保存预览内容时出错：{str(e)}")

    def fill_template_and_save_direct(self, content_dict, department, save_path):
        """Fill the template with summary and save directly to the specified path"""
        try:
            # 准备替换内容
            title = content_dict.get("title", "").strip()
            meeting_content = content_dict.get("meeting_content", "").strip()
            meeting_summary = content_dict.get("meeting_summary", "").strip()
            meeting_date = datetime.now().strftime("%Y年%m月%d日")
            
            # 检查模板文件
            template_path = os.path.abspath(os.path.join("templates", f"{department}.docx"))
            
            if not os.path.exists(template_path):
                raise FileNotFoundError(f"找不到模板文件: {template_path}")
            
            try:
                # 加载文档
                doc = docx.Document(template_path)
                
                # 替换占位符
                for para in doc.paragraphs:
                    if "title" in para.text:
                        for run in para.runs:
                            if "title" in run.text:
                                run.text = run.text.replace("title", title)
                    
                    if "meeting_content" in para.text:
                        for run in para.runs:
                            if "meeting_content" in run.text:
                                run.text = run.text.replace("meeting_content", meeting_content)
                    
                    if "meeting_summary" in para.text:
                        for run in para.runs:
                            if "meeting_summary" in run.text:
                                run.text = run.text.replace("meeting_summary", meeting_summary)
                    
                    if "meeting_date" in para.text:
                        for run in para.runs:
                            if "meeting_date" in run.text:
                                run.text = run.text.replace("meeting_date", meeting_date)
                
                # 保存文档
                doc.save(save_path)
                messagebox.showinfo("成功", "会议纪要已保存！")
                
            except Exception as e:
                raise
            
        except Exception as e:
            error_msg = str(e)
            if "no relationship of type" in error_msg:
                error_msg = "模板文件格式不正确。请确保使用 Microsoft Word 保存为标准的 .docx 格式（不要使用严格的 Open XML 格式）。"
            logger.error(f"保存会议纪要时出错: {error_msg}", exc_info=True)
            messagebox.showerror("错误", f"保存会议纪要时出错：{error_msg}")

    def regenerate_summary(self, preview_window):
        """Regenerate the summary"""
        preview_window.destroy()
        self.generate_summary()

    def update_progress(self, value, status_text):
        """Update progress bar and status label"""
        self.progress_bar['value'] = value
        self.status_label['text'] = status_text
        self.root.update_idletasks()

    def save_settings(self):
        """Save settings to instance variables"""
        self.funasr_url = self.funasr_url_entry.get().strip()
        self.dify_api_key = self.dify_api_key_entry.get().strip()
        self.dify_api_url = self.dify_api_url_entry.get().strip()

        # 保存设置后重新检查服务状态
        threading.Thread(target=self._check_funasr, daemon=True).start()
        messagebox.showinfo("成功", "设置已保存并立即生效")

    def _check_funasr(self):
        """Check FunASR service status"""
        try:
            # 设置检查中状态
            self.root.after(0, lambda: self._update_service_status(self.funasr_status, None))
            
            logger.info("开始检查FunASR服务状态...")
            
            # 设置WebSocket连接的header
            headers = {
                "Origin": "https://www.funasr.com",
                "Cache-Control": "no-cache",
                "Accept-Language": "zh-CN,zh;q=0.9,en-US;q=0.8,en;q=0.7",
                "Pragma": "no-cache",
                "User-Agent": "Mozilla/5.0 (Linux; Android 6.0; Nexus 5 Build/MRA58N) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/137.0.0.0 Mobile Safari/537.36"
            }
            
            logger.info(f"尝试连接FunASR服务: {self.funasr_url}")
            
            # 尝试建立WebSocket连接
            ws = websocket.create_connection(
                self.funasr_url,
                timeout=5,
                header=headers,
                sslopt={"cert_reqs": ssl.CERT_NONE}
            )
            
            logger.info("FunASR服务连接成功")
            
            # 如果能建立连接就认为服务正常
            self.root.after(0, lambda: self._update_service_status(self.funasr_status, True))
            
            # 关闭连接
            ws.close()
            
        except Exception as e:
            logger.error(f"FunASR连接错误: {str(e)}")
            # 更新状态为未连接
            self.root.after(0, lambda: self._update_service_status(self.funasr_status, False))

    def _update_service_status(self, label, is_connected):
        """Update service status display"""
        try:
            if is_connected is None:
                label.config(text="FunASR: 检查中...", foreground='blue')
            elif is_connected:
                label.config(text="FunASR: 已连接", foreground='green')
            else:
                label.config(text="FunASR: 未连接", foreground='red')
        except Exception as e:
            logger.error(f"Error updating service status: {e}")

    def export_text(self):
        """Export transcription text to file"""
        try:
            file_path = filedialog.asksaveasfilename(
                title="保存转写文本",
                defaultextension=".txt",
                filetypes=[("文本文件", "*.txt")],
                initialfile=f"会议文本_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
            )
            
            if file_path:
                text = self.transcription_text.get('1.0', tk.END)
                with open(file_path, 'w', encoding='utf-8') as f:
                    f.write(text)
                messagebox.showinfo("成功", "文本导出成功！")
                
        except Exception as e:
            logger.error(f"导出文本时出错: {str(e)}")
            messagebox.showerror("错误", f"导出文本时出错: {str(e)}")

    def export_docx(self):
        """Export transcription to Word document"""
        try:
            # 获取转写文本
            text = self.transcription_text.get('1.0', tk.END).strip()
            if not text:
                messagebox.showwarning("警告", "没有可导出的文本内容！")
                return

            # 创建保存文件对话框
            file_path = filedialog.asksaveasfilename(
                title="保存Word文档",
                defaultextension=".docx",
                filetypes=[("Word文档", "*.docx")],
                initialfile=f"会议记录_{datetime.now().strftime('%Y%m%d_%H%M%S')}.docx"
            )
            
            if not file_path:
                return

            # 创建文档
            doc = docx.Document()
            
            # 添加标题
            doc.add_heading("会议记录", level=1)
            
            # 添加会议时间
            doc.add_paragraph(f"会议时间：{datetime.now().strftime('%Y年%m月%d日')}")
            
            # 添加会议内容
            doc.add_heading("会议内容", level=2)
            doc.add_paragraph(text)
            
            # 保存文档
            doc.save(file_path)
            messagebox.showinfo("成功", "Word文档导出成功！")
            
        except Exception as e:
            logger.error(f"导出Word文档时出错: {str(e)}")
            messagebox.showerror("错误", f"导出Word文档时出错: {str(e)}")

if __name__ == "__main__":
    root = tk.Tk()
    app = MeetingAssistant(root)
    root.mainloop()