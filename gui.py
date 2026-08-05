"""
Graphical User Interface (GUI) module v0.2.0 using Tkinter & ttk.
Features:
- Windows Native Drag & Drop support (via windnd)
- Multi-video Queue Manager (Treeview table)
- Auto-saving & restoring user preferences (settings.json)
- Dual Progress Bars (Queue Progress + Video Segment Progress)
- Fault-tolerant batch processing and error notifications
"""

import os
import sys
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from typing import Optional, List, Dict, Tuple

# Try importing windnd for native Windows Drag and Drop
try:
    import windnd
    WINDND_AVAILABLE = True
except ImportError:
    WINDND_AVAILABLE = False

from config import (
    WINDOW_TITLE,
    WINDOW_MIN_WIDTH,
    WINDOW_MIN_HEIGHT,
    FILE_DIALOG_TYPES,
    SUPPORTED_EXTENSIONS,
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
from settings_manager import load_settings, save_settings
from ffmpeg_utils import (
    get_ffmpeg_path,
    parse_time_to_seconds,
    format_seconds_to_ffmpeg_time,
    get_video_duration
)
from splitter import VideoSplitter


class ApplicationGUI(tk.Tk):
    def __init__(self):
        super().__init__()

        self.title(WINDOW_TITLE)
        self.geometry(f"{WINDOW_MIN_WIDTH}x{WINDOW_MIN_HEIGHT}")
        self.minsize(WINDOW_MIN_WIDTH, WINDOW_MIN_HEIGHT)
        self.configure(bg=COLOR_BG_DARK)

        # Load persisted settings
        self.settings = load_settings()

        # State Variables
        self.output_dir_var = tk.StringVar(value=self.settings.get("output_dir", ""))
        self.mode_var = tk.StringVar(value=self.settings.get("mode", "parts"))
        self.parts_val_var = tk.StringVar(value=self.settings.get("parts_val", "2"))
        self.duration_val_var = tk.StringVar(value=self.settings.get("duration_val", "00:05:00"))
        self.custom_ffmpeg_dir_var = tk.StringVar(value=self.settings.get("custom_ffmpeg_dir", ""))
        self.status_var = tk.StringVar(value="Pronto. Adicione vídeos à fila para iniciar.")

        # Queue storing dict: file_path -> {"duration": float, "size_mb": float, "status": str, "info": str}
        self.video_queue: List[str] = []
        self.queue_data: Dict[str, Dict[str, str]] = {}

        self.splitter: Optional[VideoSplitter] = None
        self.is_processing = False

        self._configure_styles()
        self._build_ui()
        self._setup_drag_and_drop()
        self._check_ffmpeg_initial()

        # Save settings on close
        self.protocol("WM_DELETE_WINDOW", self._on_close)

    def _configure_styles(self):
        """Configures ttk styles with modern dark theme tokens."""
        style = ttk.Style(self)
        style.theme_use("clam")

        style.configure("TFrame", background=COLOR_BG_DARK)
        style.configure("Card.TFrame", background=COLOR_CARD_DARK, relief="flat")

        style.configure("TLabel", background=COLOR_BG_DARK, foreground=COLOR_TEXT_PRIMARY, font=("Segoe UI", 10))
        style.configure("Card.TLabel", background=COLOR_CARD_DARK, foreground=COLOR_TEXT_PRIMARY, font=("Segoe UI", 10))
        style.configure("Header.TLabel", background=COLOR_BG_DARK, foreground=COLOR_TEXT_PRIMARY, font=("Segoe UI", 16, "bold"))
        style.configure("SubHeader.TLabel", background=COLOR_BG_DARK, foreground=COLOR_TEXT_SECONDARY, font=("Segoe UI", 9))
        style.configure("Status.TLabel", background=COLOR_CARD_DARK, foreground=COLOR_TEXT_SECONDARY, font=("Segoe UI", 9, "italic"))
        style.configure("Error.TLabel", background=COLOR_CARD_DARK, foreground=COLOR_ERROR, font=("Segoe UI", 9, "bold"))

        style.configure("TEntry", fieldbackground="#383A59", foreground=COLOR_TEXT_PRIMARY, insertcolor=COLOR_TEXT_PRIMARY, borderwidth=1, relief="solid")
        style.configure("TRadiobutton", background=COLOR_CARD_DARK, foreground=COLOR_TEXT_PRIMARY, font=("Segoe UI", 10), indicatorbackground="#383A59", indicatorcolor=COLOR_ACCENT)

        style.configure("Primary.TButton", font=("Segoe UI", 10, "bold"), background=COLOR_ACCENT, foreground="#FFFFFF", borderwidth=0, padding=8)
        style.map("Primary.TButton", background=[("active", COLOR_ACCENT_HOVER), ("disabled", "#555555")])

        style.configure("Secondary.TButton", font=("Segoe UI", 9), background="#383A59", foreground=COLOR_TEXT_PRIMARY, borderwidth=0, padding=5)
        style.map("Secondary.TButton", background=[("active", "#44475A"), ("disabled", "#222222")])

        style.configure("Danger.TButton", font=("Segoe UI", 9), background="#FF5555", foreground="#FFFFFF", borderwidth=0, padding=5)
        style.map("Danger.TButton", background=[("active", "#FF6E6E"), ("disabled", "#555555")])

        style.configure("Horizontal.TProgressbar", troughcolor="#383A59", background=COLOR_ACCENT, thickness=10, borderwidth=0)

        # Configure Treeview table
        style.configure(
            "Treeview",
            background="#21222C",
            fieldbackground="#21222C",
            foreground=COLOR_TEXT_PRIMARY,
            rowheight=26,
            font=("Segoe UI", 9),
            borderwidth=0
        )
        style.configure(
            "Treeview.Heading",
            background="#383A59",
            foreground=COLOR_TEXT_PRIMARY,
            font=("Segoe UI", 9, "bold"),
            relief="flat"
        )
        style.map("Treeview", background=[("selected", COLOR_ACCENT)])

    def _build_ui(self):
        """Constructs layout."""
        main_container = ttk.Frame(self, padding=15)
        main_container.pack(fill=tk.BOTH, expand=True)

        # Header Title
        title_frame = ttk.Frame(main_container)
        title_frame.pack(fill=tk.X, pady=(0, 10))

        title_label = ttk.Label(title_frame, text="Smart Video Splitter v2", style="Header.TLabel")
        title_label.pack(anchor="w")

        dnd_hint = " 💡 Arraste e solte arquivos de vídeo em qualquer lugar desta janela!" if WINDND_AVAILABLE else ""
        subtitle_label = ttk.Label(
            title_frame,
            text=f"Divisão de vídeo em lote em alta velocidade via FFmpeg Stream Copy.{dnd_hint}",
            style="SubHeader.TLabel"
        )
        subtitle_label.pack(anchor="w")

        # Card 1: Video Queue Table & Controls
        queue_card = ttk.Frame(main_container, style="Card.TFrame", padding=10)
        queue_card.pack(fill=tk.BOTH, expand=True, pady=(0, 10))

        lbl_queue_title = ttk.Label(queue_card, text="Fila de Vídeos para Processar:", style="Card.TLabel")
        lbl_queue_title.pack(anchor="w", pady=(0, 5))

        # Treeview Table
        tree_frame = ttk.Frame(queue_card, style="Card.TFrame")
        tree_frame.pack(fill=tk.BOTH, expand=True, pady=(0, 8))

        columns = ("name", "duration", "size", "status")
        self.queue_tree = ttk.Treeview(tree_frame, columns=columns, show="headings", selectmode="extended")
        
        self.queue_tree.heading("name", text="Nome do Arquivo")
        self.queue_tree.heading("duration", text="Duração")
        self.queue_tree.heading("size", text="Tamanho")
        self.queue_tree.heading("status", text="Status")

        self.queue_tree.column("name", width=300, anchor="w")
        self.queue_tree.column("duration", width=90, anchor="center")
        self.queue_tree.column("size", width=90, anchor="center")
        self.queue_tree.column("status", width=150, anchor="w")

        scrollbar = ttk.Scrollbar(tree_frame, orient="vertical", command=self.queue_tree.yview)
        self.queue_tree.configure(yscrollcommand=scrollbar.set)

        self.queue_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        # Queue Action Buttons Row
        queue_btn_frame = ttk.Frame(queue_card, style="Card.TFrame")
        queue_btn_frame.pack(fill=tk.X)

        btn_add_files = ttk.Button(queue_btn_frame, text="+ Adicionar Vídeo(s)...", style="Secondary.TButton", command=self._browse_add_videos)
        btn_add_files.pack(side=tk.LEFT, padx=(0, 5))

        btn_add_folder = ttk.Button(queue_btn_frame, text="+ Adicionar Pasta...", style="Secondary.TButton", command=self._browse_add_folder)
        btn_add_folder.pack(side=tk.LEFT, padx=(0, 5))

        btn_remove_sel = ttk.Button(queue_btn_frame, text="❌ Remover Selecionado", style="Secondary.TButton", command=self._remove_selected_queue)
        btn_remove_sel.pack(side=tk.LEFT, padx=(0, 5))

        btn_clear_queue = ttk.Button(queue_btn_frame, text="🧹 Limpar Fila", style="Danger.TButton", command=self._clear_queue)
        btn_clear_queue.pack(side=tk.RIGHT)

        # Card 2: Settings & Output Folder
        settings_card = ttk.Frame(main_container, style="Card.TFrame", padding=10)
        settings_card.pack(fill=tk.X, pady=(0, 10))

        # Output folder row
        lbl_out = ttk.Label(settings_card, text="Pasta de Saída:", style="Card.TLabel")
        lbl_out.grid(row=0, column=0, sticky="w", pady=4)

        entry_out = ttk.Entry(settings_card, textvariable=self.output_dir_var, width=45)
        entry_out.grid(row=0, column=1, sticky="ew", padx=8, pady=4)

        btn_browse_out = ttk.Button(settings_card, text="Buscar...", style="Secondary.TButton", command=self._browse_output_dir)
        btn_browse_out.grid(row=0, column=2, pady=4)

        # Mode Selection Row
        lbl_mode_title = ttk.Label(settings_card, text="Modo de Divisão:", style="Card.TLabel")
        lbl_mode_title.grid(row=1, column=0, sticky="w", pady=(8, 4))

        mode_opts_frame = ttk.Frame(settings_card, style="Card.TFrame")
        mode_opts_frame.grid(row=1, column=1, columnspan=2, sticky="w", pady=(8, 4))

        rb_parts = ttk.Radiobutton(
            mode_opts_frame,
            text="Por número de partes:",
            variable=self.mode_var,
            value="parts",
            command=self._on_mode_change
        )
        rb_parts.pack(side=tk.LEFT, padx=(0, 5))

        self.entry_parts = ttk.Entry(mode_opts_frame, textvariable=self.parts_val_var, width=6)
        self.entry_parts.pack(side=tk.LEFT, padx=(0, 15))

        rb_dur = ttk.Radiobutton(
            mode_opts_frame,
            text="Por duração por parte:",
            variable=self.mode_var,
            value="duration",
            command=self._on_mode_change
        )
        rb_dur.pack(side=tk.LEFT, padx=(0, 5))

        self.entry_duration = ttk.Entry(mode_opts_frame, textvariable=self.duration_val_var, width=10)
        self.entry_duration.pack(side=tk.LEFT)

        settings_card.columnconfigure(1, weight=1)

        # Card 3: Dual Progress Bars & Status
        progress_card = ttk.Frame(main_container, style="Card.TFrame", padding=10)
        progress_card.pack(fill=tk.X, pady=(0, 10))

        # Overall Queue Progress
        lbl_q_prog = ttk.Label(progress_card, text="Progresso Geral da Fila:", style="Card.TLabel")
        lbl_q_prog.pack(anchor="w")

        self.queue_progress_bar = ttk.Progressbar(progress_card, orient="horizontal", mode="determinate")
        self.queue_progress_bar.pack(fill=tk.X, pady=(2, 6))

        # Current Video Progress
        lbl_v_prog = ttk.Label(progress_card, text="Progresso do Vídeo Atual:", style="Card.TLabel")
        lbl_v_prog.pack(anchor="w")

        self.video_progress_bar = ttk.Progressbar(progress_card, orient="horizontal", mode="determinate")
        self.video_progress_bar.pack(fill=tk.X, pady=(2, 6))

        # Status text
        self.lbl_status = ttk.Label(progress_card, textvariable=self.status_var, style="Status.TLabel")
        self.lbl_status.pack(anchor="w")

        # Bottom Control Actions Row
        actions_frame = ttk.Frame(main_container)
        actions_frame.pack(fill=tk.X)

        self.lbl_ffmpeg_status = ttk.Label(actions_frame, text="Verificando FFmpeg...", style="Status.TLabel")
        self.lbl_ffmpeg_status.pack(side=tk.LEFT)

        btn_select_ffmpeg = ttk.Button(actions_frame, text="FFmpeg...", style="Secondary.TButton", command=self._browse_ffmpeg_binary)
        btn_select_ffmpeg.pack(side=tk.LEFT, padx=5)

        self.btn_start = ttk.Button(actions_frame, text="▶ INICIAR PROCESSAMENTO", style="Primary.TButton", command=self._start_batch_processing)
        self.btn_start.pack(side=tk.RIGHT, padx=(10, 0))

        self.btn_cancel = ttk.Button(actions_frame, text="Cancelar", style="Secondary.TButton", command=self._cancel_processing, state="disabled")
        self.btn_cancel.pack(side=tk.RIGHT)

        self._on_mode_change()

    def _setup_drag_and_drop(self):
        """Sets up Windows native Drag and Drop hook using windnd."""
        if WINDND_AVAILABLE:
            try:
                windnd.hook_dropfiles(self, self._on_files_dropped)
            except Exception as e:
                print(f"Não foi possível inicializar windnd Drag & Drop: {e}")

    def _on_files_dropped(self, raw_files):
        """Handles Drag and Drop of files or folders."""
        files_to_add: List[str] = []

        # windnd delivers paths as bytes or strings
        for raw in raw_files:
            path_str = raw.decode("utf-8", errors="ignore") if isinstance(raw, bytes) else str(raw)
            path_str = os.path.abspath(path_str.strip())

            if os.path.isfile(path_str):
                ext = os.path.splitext(path_str)[1].lower()
                if ext in SUPPORTED_EXTENSIONS:
                    files_to_add.append(path_str)
            elif os.path.isdir(path_str):
                # Scan folder recursively for video files
                for root, _, files in os.walk(path_str):
                    for f in files:
                        ext = os.path.splitext(f)[1].lower()
                        if ext in SUPPORTED_EXTENSIONS:
                            files_to_add.append(os.path.join(root, f))

        if files_to_add:
            self._add_videos_to_queue(files_to_add)

    def _check_ffmpeg_initial(self):
        """Checks FFmpeg binary location."""
        path = get_ffmpeg_path(self.custom_ffmpeg_dir_var.get() or None)
        if path:
            self.lbl_ffmpeg_status.config(text=f"✓ FFmpeg: OK ({os.path.basename(path)})", style="Card.TLabel")
        else:
            self.lbl_ffmpeg_status.config(text="⚠ FFmpeg não encontrado!", style="Error.TLabel")

    def _browse_ffmpeg_binary(self):
        """Allows choosing custom ffmpeg.exe folder."""
        folder = filedialog.askdirectory(title="Selecione a pasta onde está o ffmpeg.exe")
        if folder:
            self.custom_ffmpeg_dir_var.set(folder)
            self._check_ffmpeg_initial()
            self._persist_current_settings()

    def _browse_add_videos(self):
        """Opens file picker to add videos to queue."""
        files = filedialog.askopenfilenames(
            title="Selecione os arquivos de vídeo",
            filetypes=FILE_DIALOG_TYPES
        )
        if files:
            self._add_videos_to_queue(list(files))

    def _browse_add_folder(self):
        """Scans selected folder for video files."""
        folder = filedialog.askdirectory(title="Selecione uma pasta com vídeos")
        if folder:
            found: List[str] = []
            for root, _, files in os.walk(folder):
                for f in files:
                    ext = os.path.splitext(f)[1].lower()
                    if ext in SUPPORTED_EXTENSIONS:
                        found.append(os.path.join(root, f))
            if found:
                self._add_videos_to_queue(found)
            else:
                messagebox.showinfo("Nenhum Vídeo Encontrado", f"Nenhum arquivo de vídeo suportado foi encontrado em:\n{folder}")

    def _add_videos_to_queue(self, file_paths: List[str]):
        """Adds video paths to queue listbox and extracts metadata."""
        added_count = 0

        # Set default output dir if empty
        if file_paths and not self.output_dir_var.get():
            self.output_dir_var.set(os.path.dirname(file_paths[0]))
            self._persist_current_settings()

        for path in file_paths:
            if path in self.video_queue:
                continue

            self.video_queue.append(path)
            file_name = os.path.basename(path)
            size_mb = os.path.getsize(path) / (1024 * 1024) if os.path.isfile(path) else 0.0

            # Inspect duration
            dur_str = "Lendo..."
            try:
                dur = get_video_duration(path, self.custom_ffmpeg_dir_var.get() or None)
                dur_str = format_seconds_to_ffmpeg_time(dur)
            except Exception:
                dur_str = "N/A"

            self.queue_data[path] = {
                "name": file_name,
                "duration": dur_str,
                "size": f"{size_mb:.1f} MB",
                "status": "Pendente",
                "info": ""
            }

            self.queue_tree.insert(
                "",
                "end",
                iid=path,
                values=(file_name, dur_str, f"{size_mb:.1f} MB", "Pendente")
            )
            added_count += 1

        self.status_var.set(f"{added_count} vídeo(s) adicionados à fila. Total na fila: {len(self.video_queue)}")

    def _remove_selected_queue(self):
        """Removes selected items from queue treeview."""
        selected = self.queue_tree.selection()
        if not selected:
            return

        for item_id in selected:
            if item_id in self.video_queue:
                self.video_queue.remove(item_id)
            if item_id in self.queue_data:
                del self.queue_data[item_id]
            self.queue_tree.delete(item_id)

        self.status_var.set(f"Itens removidos. Total na fila: {len(self.video_queue)}")

    def _clear_queue(self):
        """Clears all items from queue."""
        self.video_queue.clear()
        self.queue_data.clear()
        for item in self.queue_tree.get_children():
            self.queue_tree.delete(item)
        self.status_var.set("Fila limpa.")

    def _browse_output_dir(self):
        """Selects output folder."""
        folder = filedialog.askdirectory(title="Selecione a pasta de saída")
        if folder:
            self.output_dir_var.set(folder)
            self._persist_current_settings()

    def _on_mode_change(self):
        """Updates mode field state and persists setting."""
        if self.mode_var.get() == "parts":
            self.entry_parts.config(state="normal")
            self.entry_duration.config(state="disabled")
        else:
            self.entry_parts.config(state="disabled")
            self.entry_duration.config(state="normal")
        self._persist_current_settings()

    def _persist_current_settings(self):
        """Saves settings to settings.json."""
        current = {
            "output_dir": self.output_dir_var.get().strip(),
            "mode": self.mode_var.get(),
            "parts_val": self.parts_val_var.get().strip(),
            "duration_val": self.duration_val_var.get().strip(),
            "custom_ffmpeg_dir": self.custom_ffmpeg_dir_var.get().strip()
        }
        save_settings(current)

    def _start_batch_processing(self):
        """Validates inputs and launches batch splitting in worker thread."""
        if self.is_processing:
            return

        if not self.video_queue:
            messagebox.showerror("Fila Vazia", "Por favor, adicione pelo menos um vídeo à fila antes de iniciar.")
            return

        output_dir = self.output_dir_var.get().strip()
        if not output_dir:
            messagebox.showerror("Erro de Validação", "Por favor, selecione uma pasta de saída.")
            return

        ffmpeg_path = get_ffmpeg_path(self.custom_ffmpeg_dir_var.get() or None)
        if not ffmpeg_path:
            messagebox.showerror(
                "FFmpeg Ausente",
                "O FFmpeg não foi encontrado!\n\n"
                "Instale o FFmpeg no sistema ou clique em 'FFmpeg...' para selecionar a pasta do executável."
            )
            return

        mode = self.mode_var.get()
        value: float = 0.0
        if mode == "parts":
            try:
                val_int = int(self.parts_val_var.get().strip())
                if val_int <= 0:
                    raise ValueError()
                value = float(val_int)
            except ValueError:
                messagebox.showerror("Erro de Validação", "Insira um número inteiro de partes válido (maior que 0).")
                return
        else:
            try:
                val_sec = parse_time_to_seconds(self.duration_val_var.get())
                if val_sec <= 0:
                    raise ValueError()
                value = val_sec
            except ValueError as ve:
                messagebox.showerror("Erro de Validação", f"Erro no campo de duração: {ve}")
                return

        self._persist_current_settings()

        # UI state lock
        self.is_processing = True
        self.btn_start.config(state="disabled")
        self.btn_cancel.config(state="normal")
        self.queue_progress_bar["value"] = 0
        self.video_progress_bar["value"] = 0

        self.splitter = VideoSplitter(self.custom_ffmpeg_dir_var.get() or None)

        thread = threading.Thread(
            target=self._worker_thread,
            args=(list(self.video_queue), output_dir, mode, value),
            daemon=True
        )
        thread.start()

    def _cancel_processing(self):
        if self.splitter:
            self.splitter.cancel()
            self.status_var.set("Cancelando o processamento em lote...")
            self.btn_cancel.config(state="disabled")

    def _worker_thread(self, input_files: List[str], output_dir: str, mode: str, value: float):
        """Worker thread for batch queue processing."""
        total_items = len(input_files)

        def queue_cb(current_idx: int, total: int, file_path: str):
            pct = ((current_idx - 1) / total) * 100.0
            self.after(0, lambda: self._update_queue_progress(pct, f"Processando vídeo {current_idx}/{total}: {os.path.basename(file_path)}"))

        def segment_cb(pct: float, msg: str):
            self.after(0, lambda: self._update_segment_progress(pct, msg))

        def item_status_cb(file_path: str, status: str, details: str):
            self.after(0, lambda: self._update_tree_item_status(file_path, status, details))

        results = self.splitter.split_batch(
            input_files=input_files,
            output_dir=output_dir,
            mode=mode,
            value=value,
            item_status_callback=item_status_cb,
            queue_progress_callback=queue_cb,
            segment_progress_callback=segment_cb
        )

        if self.splitter.is_cancelled():
            self.after(0, lambda: messagebox.showwarning("Processamento Cancelado", "O processamento da fila foi cancelado pelo usuário."))
        else:
            self.after(0, lambda: self._on_batch_complete(results, output_dir, total_items))

        self.after(0, self._reset_ui_after_process)

    def _update_queue_progress(self, pct: float, status_msg: str):
        self.queue_progress_bar["value"] = pct
        self.status_var.set(status_msg)

    def _update_segment_progress(self, pct: float, msg: str):
        self.video_progress_bar["value"] = pct

    def _update_tree_item_status(self, file_path: str, status: str, details: str):
        if self.queue_tree.exists(file_path):
            current_vals = self.queue_tree.item(file_path, "values")
            self.queue_tree.item(
                file_path,
                values=(current_vals[0], current_vals[1], current_vals[2], status)
            )

    def _on_batch_complete(self, results: Dict[str, Any], output_dir: str, total_items: int):
        self.queue_progress_bar["value"] = 100
        self.video_progress_bar["value"] = 100

        success_count = len(results["success"])
        error_count = len(results["errors"])

        msg = f"Processamento da fila concluído!\n\n"
        msg += f"✔ Sucesso: {success_count}/{total_items} vídeos\n"
        if error_count > 0:
            msg += f"⚠ Erros: {error_count} vídeo(s) falharam\n"
        msg += f"\nPasta de destino:\n{output_dir}"

        if error_count > 0:
            msg += "\n\nDetalhes dos erros:\n"
            for err_path, err_str in results["errors"]:
                msg += f"- {os.path.basename(err_path)}: {err_str[:120]}...\n"
            messagebox.showwarning("Fila Finalizada com Avisos", msg)
        else:
            messagebox.showinfo("Fila Finalizada com Sucesso", msg)

    def _reset_ui_after_process(self):
        self.is_processing = False
        self.btn_start.config(state="normal")
        self.btn_cancel.config(state="disabled")

    def _on_close(self):
        self._persist_current_settings()
        self.destroy()


if __name__ == "__main__":
    app = ApplicationGUI()
    app.mainloop()
