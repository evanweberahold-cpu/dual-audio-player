import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import sounddevice as sd
import soundfile as sf
import numpy as np
import threading
import os

try:
    from pydub import AudioSegment
    PYDUB_AVAILABLE = True
except ImportError:
    PYDUB_AVAILABLE = False


class DualAudioApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Dual Audio Output Player")
        self.root.geometry("620x500")
        self.root.resizable(False, False)
        self.root.configure(bg="#1e1e2e")

        self.is_playing = False
        self.stop_event = threading.Event()
        self.audio_data = None
        self.samplerate = None
        self.file_path = None
        self.streams = []

        self._build_ui()
        self._load_devices()

    def _build_ui(self):
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("TLabel", background="#1e1e2e", foreground="#cdd6f4", font=("Segoe UI", 10))
        style.configure("TCombobox", font=("Segoe UI", 10))
        style.configure("Header.TLabel", background="#1e1e2e", foreground="#cba6f7", font=("Segoe UI", 15, "bold"))
        style.configure("Sub.TLabel", background="#1e1e2e", foreground="#a6e3a1", font=("Segoe UI", 9))
        style.configure("Status.TLabel", background="#313244", foreground="#89b4fa", font=("Segoe UI", 10, "italic"))

        # Header
        header = tk.Frame(self.root, bg="#313244", pady=14)
        header.pack(fill="x")
        ttk.Label(header, text="🔊  Dual Audio Output Player", style="Header.TLabel").pack()
        ttk.Label(header, text="Play any audio file through two devices simultaneously", style="Sub.TLabel").pack(pady=(2,0))

        # Content
        content = tk.Frame(self.root, bg="#1e1e2e", padx=36, pady=24)
        content.pack(fill="both", expand=True)
        content.columnconfigure(0, weight=1)

        # File picker
        ttk.Label(content, text="Audio File  (WAV, MP3, FLAC, OGG)").grid(row=0, column=0, sticky="w", pady=(0,4))
        file_frame = tk.Frame(content, bg="#1e1e2e")
        file_frame.grid(row=1, column=0, sticky="ew", pady=(0,18))
        file_frame.columnconfigure(0, weight=1)

        self.file_var = tk.StringVar(value="No file selected")
        tk.Label(file_frame, textvariable=self.file_var, bg="#313244", fg="#cdd6f4",
                 font=("Segoe UI", 9), anchor="w", padx=10, pady=7,
                 relief="flat").grid(row=0, column=0, sticky="ew")
        tk.Button(file_frame, text="Browse", bg="#cba6f7", fg="#1e1e2e",
                  font=("Segoe UI", 9, "bold"), relief="flat", padx=14, pady=7,
                  cursor="hand2", command=self._browse_file).grid(row=0, column=1, padx=(8,0))

        # Device 1
        ttk.Label(content, text="Output Device 1").grid(row=2, column=0, sticky="w", pady=(0,4))
        self.device1_var = tk.StringVar()
        self.device1_combo = ttk.Combobox(content, textvariable=self.device1_var, state="readonly")
        self.device1_combo.grid(row=3, column=0, sticky="ew", pady=(0,18))

        # Device 2
        ttk.Label(content, text="Output Device 2").grid(row=4, column=0, sticky="w", pady=(0,4))
        self.device2_var = tk.StringVar()
        self.device2_combo = ttk.Combobox(content, textvariable=self.device2_var, state="readonly")
        self.device2_combo.grid(row=5, column=0, sticky="ew", pady=(0,20))

        # Volume
        ttk.Label(content, text="Volume").grid(row=6, column=0, sticky="w", pady=(0,4))
        vol_frame = tk.Frame(content, bg="#1e1e2e")
        vol_frame.grid(row=7, column=0, sticky="ew", pady=(0,22))
        self.volume_var = tk.DoubleVar(value=1.0)
        tk.Scale(vol_frame, from_=0.0, to=1.0, resolution=0.01, orient="horizontal",
                 variable=self.volume_var, bg="#1e1e2e", fg="#cdd6f4",
                 troughcolor="#313244", highlightbackground="#1e1e2e",
                 length=450, showvalue=False).pack(side="left")
        self.vol_pct = tk.Label(vol_frame, text="100%", bg="#1e1e2e", fg="#cba6f7",
                                font=("Segoe UI", 10, "bold"), width=5)
        self.vol_pct.pack(side="left", padx=(8,0))
        self.volume_var.trace_add("write", self._update_vol_label)

        # Buttons
        btn_frame = tk.Frame(content, bg="#1e1e2e")
        btn_frame.grid(row=8, column=0)

        self.play_btn = tk.Button(btn_frame, text="▶  Play", bg="#a6e3a1", fg="#1e1e2e",
                                  font=("Segoe UI", 11, "bold"), relief="flat", padx=26, pady=9,
                                  cursor="hand2", command=self._play)
        self.play_btn.pack(side="left", padx=(0,10))

        self.stop_btn = tk.Button(btn_frame, text="■  Stop", bg="#f38ba8", fg="#1e1e2e",
                                  font=("Segoe UI", 11, "bold"), relief="flat", padx=26, pady=9,
                                  cursor="hand2", command=self._stop, state="disabled")
        self.stop_btn.pack(side="left")

        tk.Button(btn_frame, text="↻  Refresh Devices", bg="#45475a", fg="#cdd6f4",
                  font=("Segoe UI", 9), relief="flat", padx=14, pady=9,
                  cursor="hand2", command=self._load_devices).pack(side="left", padx=(20,0))

        # Status bar
        self.status_var = tk.StringVar(value="Ready — select a file and two output devices.")
        status_bar = tk.Frame(self.root, bg="#313244", pady=8)
        status_bar.pack(fill="x", side="bottom")
        ttk.Label(status_bar, textvariable=self.status_var, style="Status.TLabel").pack(padx=16)

    def _update_vol_label(self, *_):
        self.vol_pct.config(text=f"{int(self.volume_var.get() * 100)}%")

    def _load_devices(self):
        devices = sd.query_devices()
        output_devices = [f"{i}: {d['name']}" for i, d in enumerate(devices) if d["max_output_channels"] > 0]
        self.device1_combo["values"] = output_devices
        self.device2_combo["values"] = output_devices
        if len(output_devices) >= 1:
            self.device1_combo.current(0)
        if len(output_devices) >= 2:
            self.device2_combo.current(1)
        self.status_var.set(f"Found {len(output_devices)} output device(s). Ready.")

    def _get_device_index(self, selection):
        return int(selection.split(":")[0])

    def _browse_file(self):
        path = filedialog.askopenfilename(
            title="Select Audio File",
            filetypes=[("Audio Files", "*.wav *.mp3 *.flac *.ogg *.aiff"), ("All Files", "*.*")]
        )
        if path:
            self.file_path = path
            self.file_var.set(os.path.basename(path))
            self._load_audio(path)

    def _load_audio(self, path):
        try:
            ext = os.path.splitext(path)[1].lower()
            if ext == ".mp3":
                if not PYDUB_AVAILABLE:
                    messagebox.showerror("Error", "pydub not available for MP3 support.")
                    return
                audio = AudioSegment.from_mp3(path).set_channels(2)
                samples = np.array(audio.get_array_of_samples(), dtype=np.float32)
                samples = samples.reshape((-1, 2)) / (2 ** (audio.sample_width * 8 - 1))
                self.audio_data = samples
                self.samplerate = audio.frame_rate
            else:
                data, sr = sf.read(path, always_2d=True)
                self.audio_data = data.astype(np.float32)
                self.samplerate = sr
            dur = len(self.audio_data) / self.samplerate
            self.status_var.set(f"Loaded: {os.path.basename(path)}  ({dur:.1f}s  |  {self.samplerate} Hz)")
        except Exception as e:
            messagebox.showerror("Load Error", f"Could not load file:\n{e}")
            self.audio_data = None

    def _play(self):
        if self.audio_data is None:
            messagebox.showwarning("No File", "Please select an audio file first.")
            return
        if not self.device1_var.get() or not self.device2_var.get():
            messagebox.showwarning("No Device", "Please select both output devices.")
            return
        self._stop()
        self.stop_event.clear()
        self.play_btn.config(state="disabled")
        self.stop_btn.config(state="normal")
        self.status_var.set("Playing on both devices...")
        threading.Thread(target=self._playback_thread, daemon=True).start()

    def _playback_thread(self):
        try:
            dev1 = self._get_device_index(self.device1_var.get())
            dev2 = self._get_device_index(self.device2_var.get())
            data = self.audio_data.copy()
            sr = self.samplerate

            def get_ch(dev_idx):
                return min(data.shape[1], sd.query_devices(dev_idx)["max_output_channels"])

            ch1, ch2 = get_ch(dev1), get_ch(dev2)
            done1, done2 = threading.Event(), threading.Event()

            def make_cb(done_evt, channels):
                pos = [0]
                def cb(outdata, frames, time, status):
                    vol = self.volume_var.get()
                    chunk = data[pos[0]:pos[0]+frames, :channels]
                    if len(chunk) < frames:
                        outdata[:len(chunk)] = chunk * vol
                        outdata[len(chunk):] = 0
                        done_evt.set()
                        raise sd.CallbackStop()
                    outdata[:] = chunk * vol
                    pos[0] += frames
                    if self.stop_event.is_set():
                        done_evt.set()
                        raise sd.CallbackStop()
                return cb

            s1 = sd.OutputStream(samplerate=sr, device=dev1, channels=ch1,
                                  callback=make_cb(done1, ch1), dtype="float32")
            s2 = sd.OutputStream(samplerate=sr, device=dev2, channels=ch2,
                                  callback=make_cb(done2, ch2), dtype="float32")
            self.streams = [s1, s2]

            with s1, s2:
                s1.start()
                s2.start()
                while not done1.is_set() and not done2.is_set():
                    if self.stop_event.is_set():
                        break
                    threading.Event().wait(0.05)

        except Exception as e:
            self.root.after(0, lambda: messagebox.showerror("Playback Error", str(e)))
        finally:
            self.root.after(0, self._on_done)

    def _on_done(self):
        self.is_playing = False
        self.play_btn.config(state="normal")
        self.stop_btn.config(state="disabled")
        self.status_var.set("Playback finished. Ready.")

    def _stop(self):
        self.stop_event.set()
        for s in self.streams:
            try: s.stop()
            except: pass
        self.streams = []


if __name__ == "__main__":
    root = tk.Tk()
    DualAudioApp(root)
    root.mainloop()
