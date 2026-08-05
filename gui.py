"""
Graphical User Interface (GUI) module using Tkinter & ttk.
Designed for modern aesthetics, low RAM footprint, and responsive user interaction.
"""

import os
import sys
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from typing import Optional

from config import (
    WINDOW_TITLE,
    WINDOW_MIN_WIDTH,
    WINDOW_MIN_HEIGHT,
    FILE_DIALOG_TYPES,
    COLOR_BG_DARK,
    COLOR_CARD_DARK,
    COLOR_ACCENT,
    COLOR_ACCENT_HOVER,
    COLOR_TEXT_PRIMARY,
    COLOR_TEXT_SECONDARY,
    COLOR_SUCCESS,
    COLOR_WARNING,
    COLOR_ERROR,
    COLOR_BORDER
)
from ffmpeg_utils import get_ffmpeg_path, parse_time_to_seconds, format_seconds_to_ffmpeg_time, get_video_duration
from splitter import VideoSplitter


class ApplicationGUI(tk.Tk):
    def __init__(self):
        super().__init__()

        self.title(WINDOW_TITLE)
        self.geometry(f"{WINDOW_MIN_WIDTH}x{WINDOW_MIN_HEIGHT}")
        self.minsize(WINDOW_MIN_WIDTH, WINDOW_MIN_HEIGHT)
        self.configure(bg=COLOR_BG_DARK)

        # State Variables
        self.video_path_var = tk.StringVar()
        self.output_dir_var = tk.StringVar()
        self.mode_var = tk.StringVar(value="parts")  # "parts" or "duration"
        self.parts_val_var = tk.StringVar(value="2")
        self.duration_val_var = tk.StringVar(value="00:05:00")
        self.custom_ffmpeg_dir_var = tk.StringVar()
        self.status_var = tk.StringVar(value="Pronto para iniciar")

        self.splitter: Optional[VideoSplitter] = None
        self.is_processing = False
        self.video_duration_sec = 0.0

        self._configure_styles()
        self._build_ui()
        self._check_ffmpeg_initial()

    def _configure_styles(self):
        """Customizes ttk styles for modern dark aesthetic."""
        style = ttk.Style(self)
        style.theme_use("clam")

        # Configure frame styles
        style.configure("TFrame", background=COLOR_BG_DARK)
        style.configure("Card.TFrame", background=COLOR_CARD_DARK, relief="flat")
        
        # Configure Label styles
        style.configure("TLabel", background=COLOR_BG_DARK, foreground=COLOR_TEXT_PRIMARY, font=("Segoe UI", 10))
        style.configure("Card.TLabel", background=COLOR_CARD_DARK, foreground=COLOR_TEXT_PRIMARY, font=("Segoe UI", 10))
        style.configure("Header.TLabel", background=COLOR_BG_DARK, foreground=COLOR_TEXT_PRIMARY, font=("Segoe UI", 16, "bold"))
        style.configure("SubHeader.TLabel", background=COLOR_BG_DARK, foreground=COLOR_TEXT_SECONDARY, font=("Segoe UI", 9))
        style.configure("Status.TLabel", background=COLOR_CARD_DARK, foreground=COLOR_TEXT_SECONDARY, font=("Segoe UI", 9, "italic"))
        style.configure("Error.TLabel", background=COLOR_CARD_DARK, foreground=COLOR_ERROR, font=("Segoe UI", 9, "bold"))

        # Configure Entry styles
        style.configure("TEntry", fieldbackground="#383A59", foreground=COLOR_TEXT_PRIMARY, insertcolor=COLOR_TEXT_PRIMARY, borderwidth=1, relief="solid")

        # Configure Radiobutton
        style.configure("TRadiobutton", background=COLOR_CARD_DARK, foreground=COLOR_TEXT_PRIMARY, font=("Segoe UI", 10), indicatorbackground="#383A59", indicatorcolor=COLOR_ACCENT)

        # Configure Buttons
        style.configure("Primary.TButton", font=("Segoe UI", 10, "bold"), background=COLOR_ACCENT, foreground="#FFFFFF", borderwidth=0, padding=8)
        style.map("Primary.TButton", background=[("active", COLOR_ACCENT_HOVER), ("disabled", "#555555")])

        style.configure("Secondary.TButton", font=("Segoe UI", 9), background="#383A59", foreground=COLOR_TEXT_PRIMARY, borderwidth=0, padding=5)
        style.map("Secondary.TButton", background=[("active", "#44475A"), ("disabled", "#222222")])

        # Configure Progressbar
        style.configure("Horizontal.TProgressbar", troughcolor="#383A59", background=COLOR_ACCENT, thickness=12, borderwidth=0)

    def _build_ui(self):
        """Constructs application layout with clean grid and frames."""
        main_container = ttk.Frame(self, padding=20)
        main_container.pack(fill=tk.BOTH, expand=True)

        # Header Title
        title_label = ttk.Label(main_container, text="QuickSplit Video", style="Header.TLabel")
        title_label.pack(anchor="w", pady=(0, 2))

        subtitle_label = ttk.Label(main_container, text="Divida vídeos sem perda de qualidade (FFmpeg Stream Copy)", style="SubHeader.TLabel")
        subtitle_label.pack(anchor="w", pady=(0, 15))

        # Card 1: File Selection
        file_card = ttk.Frame(main_container, style="Card.TFrame", padding=15)
        file_card.pack(fill=tk.X, pady=(0, 15))

        # Video File Selection Row
        lbl_video = ttk.Label(file_card, text="Vídeo de Entrada:", style="Card.TLabel")
        lbl_video.grid(row=0, column=0, sticky="w", pady=4)

        entry_video = ttk.Entry(file_card, textvariable=self.video_path_var, width=50)
        entry_video.grid(row=0, column=1, sticky="ew", padx=10, pady=4)

        btn_browse_video = ttk.Button(file_card, text="Buscar...", style="Secondary.TButton", command=self._browse_video)
        btn_browse_video.grid(row=0, column=2, pady=4)

        # Info row (Duration & info)
        self.lbl_info = ttk.Label(file_card, text="Nenhum vídeo selecionado", style="Status.TLabel")
        self.lbl_info.grid(row=1, column=1, sticky="w", padx=10, pady=(0, 8))

        # Output Folder Row
        lbl_out = ttk.Label(file_card, text="Pasta de Saída:", style="Card.TLabel")
        lbl_out.grid(row=2, column=0, sticky="w", pady=4)

        entry_out = ttk.Entry(file_card, textvariable=self.output_dir_var, width=50)
        entry_out.grid(row=2, column=1, sticky="ew", padx=10, pady=4)

        btn_browse_out = ttk.Button(file_card, text="Buscar...", style="Secondary.TButton", command=self._browse_output_dir)
        btn_browse_out.grid(row=2, column=2, pady=4)

        file_card.columnconfigure(1, weight=1)

        # Card 2: Split Mode Settings
        mode_card = ttk.Frame(main_container, style="Card.TFrame", padding=15)
        mode_card.pack(fill=tk.X, pady=(0, 15))

        lbl_mode_title = ttk.Label(mode_card, text="Modo de Divisão:", style="Card.TLabel")
        lbl_mode_title.grid(row=0, column=0, columnspan=3, sticky="w", pady=(0, 10))

        # Option A: By Number of Parts
        rb_parts = ttk.Radiobutton(
            mode_card,
            text="Dividir por número de partes iguais:",
            variable=self.mode_var,
            value="parts",
            command=self._on_mode_change
        )
        rb_parts.grid(row=1, column=0, sticky="w", pady=4)

        self.entry_parts = ttk.Entry(mode_card, textvariable=self.parts_val_var, width=12)
        self.entry_parts.grid(row=1, column=1, sticky="w", padx=10, pady=4)

        lbl_parts_unit = ttk.Label(mode_card, text="partes", style="Card.TLabel")
        lbl_parts_unit.grid(row=1, column=2, sticky="w", pady=4)

        # Option B: By Segment Duration
        rb_dur = ttk.Radiobutton(
            mode_card,
            text="Dividir por duração máxima por parte:",
            variable=self.mode_var,
            value="duration",
            command=self._on_mode_change
        )
        rb_dur.grid(row=2, column=0, sticky="w", pady=4)

        self.entry_duration = ttk.Entry(mode_card, textvariable=self.duration_val_var, width=12)
        self.entry_duration.grid(row=2, column=1, sticky="w", padx=10, pady=4)

        lbl_dur_help = ttk.Label(mode_card, text="(Ex: 00:05:00 ou 300 segundos)", style="Status.TLabel")
        lbl_dur_help.grid(row=2, column=2, sticky="w", pady=4)

        mode_card.columnconfigure(2, weight=1)

        # Card 3: FFmpeg Binary Status
        ffmpeg_card = ttk.Frame(main_container, style="Card.TFrame", padding=10)
        ffmpeg_card.pack(fill=tk.X, pady=(0, 15))

        self.lbl_ffmpeg_status = ttk.Label(ffmpeg_card, text="Verificando FFmpeg...", style="Status.TLabel")
        self.lbl_ffmpeg_status.pack(side=tk.LEFT, padx=5)

        btn_select_ffmpeg = ttk.Button(ffmpeg_card, text="Localizar ffmpeg.exe", style="Secondary.TButton", command=self._browse_ffmpeg_binary)
        btn_select_ffmpeg.pack(side=tk.RIGHT, padx=5)

        # Progress & Status Card
        progress_card = ttk.Frame(main_container, style="Card.TFrame", padding=15)
        progress_card.pack(fill=tk.X, pady=(0, 15))

        self.progress_bar = ttk.Progressbar(progress_card, orient="horizontal", mode="determinate")
        self.progress_bar.pack(fill=tk.X, pady=(0, 8))

        self.lbl_status = ttk.Label(progress_card, textvariable=self.status_var, style="Status.TLabel")
        self.lbl_status.pack(anchor="w")

        # Action Buttons Row
        actions_frame = ttk.Frame(main_container)
        actions_frame.pack(fill=tk.X, pady=(5, 0))

        self.btn_start = ttk.Button(actions_frame, text="▶ DIVIDIR VÍDEO NOW", style="Primary.TButton", command=self._start_splitting)
        self.btn_start.pack(side=tk.RIGHT, padx=(10, 0))

        self.btn_cancel = ttk.Button(actions_frame, text="Cancelar", style="Secondary.TButton", command=self._cancel_splitting, state="disabled")
        self.btn_cancel.pack(side=tk.RIGHT)

        self._on_mode_change()

    def _check_ffmpeg_initial(self):
        """Checks FFmpeg availability on startup."""
        path = get_ffmpeg_path(self.custom_ffmpeg_dir_var.get() or None)
        if path:
            self.lbl_ffmpeg_status.config(text=f"✓ FFmpeg localizado: {path}", style="Card.TLabel")
        else:
            self.lbl_ffmpeg_status.config(
                text="⚠ FFmpeg não encontrado no PATH! Clique para selecionar a pasta do ffmpeg.exe",
                style="Error.TLabel"
            )

    def _browse_ffmpeg_binary(self):
        """Allows selecting manual directory containing ffmpeg.exe."""
        folder = filedialog.askdirectory(title="Selecione a pasta onde está o ffmpeg.exe")
        if folder:
            self.custom_ffmpeg_dir_var.set(folder)
            self._check_ffmpeg_initial()

    def _browse_video(self):
        """Opens file dialog to select input video."""
        file_path = filedialog.askopenfilename(
            title="Selecione o arquivo de vídeo",
            filetypes=FILE_DIALOG_TYPES
        )
        if file_path:
            self.video_path_var.set(file_path)
            # Default output folder to same folder as video
            if not self.output_dir_var.get():
                self.output_dir_var.set(os.path.dirname(file_path))
            
            # Inspect duration
            self._inspect_selected_video(file_path)

    def _inspect_selected_video(self, file_path: str):
        """Loads and formats video duration metadata."""
        try:
            dur = get_video_duration(file_path, self.custom_ffmpeg_dir_var.get() or None)
            self.video_duration_sec = dur
            formatted_dur = format_seconds_to_ffmpeg_time(dur)
            file_size_mb = os.path.getsize(file_path) / (1024 * 1024)
            self.lbl_info.config(
                text=f"Duração: {formatted_dur} ({dur:.1f}s) | Tamanho: {file_size_mb:.1f} MB",
                style="Card.TLabel"
            )
        except Exception as e:
            self.lbl_info.config(text=f"Não foi possível ler duração: {e}", style="Error.TLabel")

    def _browse_output_dir(self):
        """Opens folder dialog to pick output directory."""
        folder = filedialog.askdirectory(title="Selecione a pasta de saída")
        if folder:
            self.output_dir_var.set(folder)

    def _on_mode_change(self):
        """Enables/disables mode input boxes based on radio selection."""
        if self.mode_var.get() == "parts":
            self.entry_parts.config(state="normal")
            self.entry_duration.config(state="disabled")
        else:
            self.entry_parts.config(state="disabled")
            self.entry_duration.config(state="normal")

    def _start_splitting(self):
        """Validates inputs and spawns background thread for splitting."""
        if self.is_processing:
            return

        video_path = self.video_path_var.get().strip()
        output_dir = self.output_dir_var.get().strip()
        mode = self.mode_var.get()

        # Validation
        if not video_path or not os.path.isfile(video_path):
            messagebox.showerror("Erro de Validação", "Por favor, selecione um arquivo de vídeo válido.")
            return

        if not output_dir:
            messagebox.showerror("Erro de Validação", "Por favor, selecione uma pasta de saída.")
            return

        ffmpeg_path = get_ffmpeg_path(self.custom_ffmpeg_dir_var.get() or None)
        if not ffmpeg_path:
            messagebox.showerror(
                "FFmpeg Ausente",
                "O FFmpeg não foi encontrado!\n\n"
                "Baixe o FFmpeg ou clique em 'Localizar ffmpeg.exe' para indicar onde o arquivo está localizado."
            )
            return

        # Parse mode value
        value: float = 0.0
        if mode == "parts":
            try:
                num_parts = int(self.parts_val_var.get().strip())
                if num_parts <= 0:
                    raise ValueError()
                value = float(num_parts)
            except ValueError:
                messagebox.showerror("Erro de Validação", "Insira um número inteiro válido de partes (maior que 0).")
                return
        else:  # duration mode
            try:
                dur_sec = parse_time_to_seconds(self.duration_val_var.get())
                if dur_sec <= 0:
                    raise ValueError()
                value = dur_sec
            except ValueError as ve:
                messagebox.showerror("Erro de Validação", f"Erro no campo de tempo: {ve}")
                return

        # Disable UI elements during operation
        self.is_processing = True
        self.btn_start.config(state="disabled")
        self.btn_cancel.config(state="normal")
        self.progress_bar["value"] = 0
        self.status_var.set("Iniciando processo de divisão...")

        # Initialize VideoSplitter instance
        self.splitter = VideoSplitter(self.custom_ffmpeg_dir_var.get() or None)

        # Launch background worker thread
        thread = threading.Thread(
            target=self._worker_thread,
            args=(video_path, output_dir, mode, value),
            daemon=True
        )
        thread.start()

    def _cancel_splitting(self):
        """Requests cancellation of splitting process."""
        if self.splitter:
            self.splitter.cancel()
            self.status_var.set("Cancelando...")
            self.btn_cancel.config(state="disabled")

    def _worker_thread(self, video_path: str, output_dir: str, mode: str, value: float):
        """Worker thread function to execute video splitting without locking GUI."""
        def progress_cb(pct: float, msg: str):
            self.after(0, lambda: self._update_progress(pct, msg))

        def status_cb(msg: str):
            self.after(0, lambda: self.status_var.set(msg))

        try:
            generated = self.splitter.split_video(
                input_file=video_path,
                output_dir=output_dir,
                mode=mode,
                value=value,
                progress_callback=progress_cb,
                status_callback=status_cb
            )

            if self.splitter.is_cancelled():
                self.after(0, lambda: messagebox.showwarning("Cancelado", "A divisão do vídeo foi cancelada pelo usuário."))
            else:
                self.after(0, lambda: self._on_success(generated, output_dir))

        except Exception as e:
            err_msg = str(e)
            self.after(0, lambda: self._on_error(err_msg))
        finally:
            self.after(0, self._reset_ui_after_process)

    def _update_progress(self, pct: float, msg: str):
        self.progress_bar["value"] = pct
        self.status_var.set(f"{msg} ({pct:.0f}%)")

    def _on_success(self, files: list, output_dir: str):
        self.progress_bar["value"] = 100
        messagebox.showinfo(
            "Divisão Concluída!",
            f"Processo finalizado com sucesso!\n\n"
            f"Foram gerados {len(files)} partes na pasta:\n{output_dir}"
        )

    def _on_error(self, error_msg: str):
        self.status_var.set("Erro durante o processamento.")
        messagebox.showerror("Erro de Processamento", f"Ocorreu um erro ao dividir o vídeo:\n\n{error_msg}")

    def _reset_ui_after_process(self):
        self.is_processing = False
        self.btn_start.config(state="normal")
        self.btn_cancel.config(state="disabled")


if __name__ == "__main__":
    app = ApplicationGUI()
    app.mainloop()
