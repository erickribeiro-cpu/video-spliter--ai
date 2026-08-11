"""
Graphical User Interface (GUI) module v0.3.0 using Tkinter & ttk.
Features:
- Dual Tab Interface (Notebook): Manual Batch Splitter & AI Smart Video Analyzer
- AI Speech Transcription & Content Analysis Engine
- Interactive AI Clips Table with checkbox selection & inline timestamp editing
- Multi-stage Progress Indicators (Transcription, AI Analysis, FFmpeg Export)
- Windows Native Drag & Drop support (via windnd)
- Auto-saving & restoring user preferences (settings.json)
"""

import os
import sys
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from typing import Optional, List, Dict, Any, Tuple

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
    AI_MODES,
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
from whisper_transcriber import transcribe_video_audio
from ai_analyzer import analyze_transcript, get_last_ai_prompt, get_last_raw_response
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

        # State Variables - Manual Splitter
        self.output_dir_var = tk.StringVar(value=self.settings.get("output_dir", ""))
        self.mode_var = tk.StringVar(value=self.settings.get("mode", "parts"))
        self.parts_val_var = tk.StringVar(value=self.settings.get("parts_val", "2"))
        self.duration_val_var = tk.StringVar(value=self.settings.get("duration_val", "00:05:00"))
        self.custom_ffmpeg_dir_var = tk.StringVar(value=self.settings.get("custom_ffmpeg_dir", ""))
        self.status_var = tk.StringVar(value="Pronto. Adicione vídeos à fila e clique em INICIAR PROCESSAMENTO.")

        # State Variables - AI Analyzer
        self.ai_video_path_var = tk.StringVar()
        self.ai_mode_key_var = tk.StringVar(value=self.settings.get("ai_mode", "viral_shorts"))
        self.ai_keywords_var = tk.StringVar(value=self.settings.get("ai_keywords", ""))
        self.ai_status_var = tk.StringVar(value="Pronto para análise. Selecione um vídeo e um modo de IA.")

        self.ai_transcribe_pct_var = tk.DoubleVar(value=0)
        self.ai_analyze_pct_var = tk.DoubleVar(value=0)
        self.ai_export_pct_var = tk.DoubleVar(value=0)

        # Queue storing list & data dict
        self.video_queue: List[str] = []
        self.queue_data: Dict[str, Dict[str, str]] = {}

        # AI Extracted Clips storing list
        self.extracted_ai_clips: List[Dict[str, Any]] = []

        self.splitter: Optional[VideoSplitter] = None
        self.is_processing = False

        self._configure_styles()
        self._build_ui()
        self._setup_drag_and_drop()
        self._check_ffmpeg_initial()

        self.protocol("WM_DELETE_WINDOW", self._on_close)

    def _configure_styles(self):
        """Configures ttk styles with modern dark theme tokens."""
        style = ttk.Style(self)
        style.theme_use("clam")

        style.configure("TFrame", background=COLOR_BG_DARK)
        style.configure("Card.TFrame", background=COLOR_CARD_DARK, relief="flat")

        # Configure Notebook Tab styles
        style.configure("TNotebook", background=COLOR_BG_DARK, borderwidth=0)
        style.configure("TNotebook.Tab", font=("Segoe UI", 10, "bold"), padding=[15, 8], background="#21222C", foreground=COLOR_TEXT_SECONDARY)
        style.map("TNotebook.Tab", background=[("selected", COLOR_ACCENT), ("active", "#383A59")], foreground=[("selected", "#FFFFFF"), ("active", COLOR_TEXT_PRIMARY)])

        style.configure("TLabel", background=COLOR_BG_DARK, foreground=COLOR_TEXT_PRIMARY, font=("Segoe UI", 10))
        style.configure("Card.TLabel", background=COLOR_CARD_DARK, foreground=COLOR_TEXT_PRIMARY, font=("Segoe UI", 10))
        style.configure("Header.TLabel", background=COLOR_BG_DARK, foreground=COLOR_TEXT_PRIMARY, font=("Segoe UI", 15, "bold"))
        style.configure("SubHeader.TLabel", background=COLOR_BG_DARK, foreground=COLOR_TEXT_SECONDARY, font=("Segoe UI", 9))
        style.configure("Status.TLabel", background=COLOR_CARD_DARK, foreground=COLOR_TEXT_SECONDARY, font=("Segoe UI", 9, "italic"))
        style.configure("Error.TLabel", background=COLOR_CARD_DARK, foreground=COLOR_ERROR, font=("Segoe UI", 9, "bold"))

        style.configure("TEntry", fieldbackground="#383A59", foreground=COLOR_TEXT_PRIMARY, insertcolor=COLOR_TEXT_PRIMARY, borderwidth=1, relief="solid")
        style.configure("TCombobox", fieldbackground="#383A59", background="#383A59", foreground=COLOR_TEXT_PRIMARY, borderwidth=1)
        style.map("TCombobox", fieldbackground=[("readonly", "#383A59")], selectbackground=[("readonly", COLOR_ACCENT)])

        style.configure("TRadiobutton", background=COLOR_CARD_DARK, foreground=COLOR_TEXT_PRIMARY, font=("Segoe UI", 10), indicatorbackground="#383A59", indicatorcolor=COLOR_ACCENT)

        style.configure("BigStart.TButton", font=("Segoe UI", 10, "bold"), background=COLOR_ACCENT, foreground="#FFFFFF", borderwidth=0, padding=8)
        style.map("BigStart.TButton", background=[("active", COLOR_ACCENT_HOVER), ("disabled", "#555555")])

        style.configure("Secondary.TButton", font=("Segoe UI", 9), background="#383A59", foreground=COLOR_TEXT_PRIMARY, borderwidth=0, padding=5)
        style.map("Secondary.TButton", background=[("active", "#44475A"), ("disabled", "#222222")])

        style.configure("Danger.TButton", font=("Segoe UI", 9), background="#FF5555", foreground="#FFFFFF", borderwidth=0, padding=5)
        style.map("Danger.TButton", background=[("active", "#FF6E6E"), ("disabled", "#555555")])

        style.configure("Horizontal.TProgressbar", troughcolor="#383A59", background=COLOR_ACCENT, thickness=10, borderwidth=0)

        # Configure Treeview tables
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
        """Constructs layout with Notebook tabs."""
        main_container = ttk.Frame(self, padding=12)
        main_container.pack(fill=tk.BOTH, expand=True)

        # Header Title
        title_frame = ttk.Frame(main_container)
        title_frame.pack(fill=tk.X, pady=(0, 6))

        title_label = ttk.Label(title_frame, text="Smart Video Analyzer & Splitter", style="Header.TLabel")
        title_label.pack(anchor="w")

        dnd_hint = " 💡 Arraste e solte arquivos de vídeo diretamente nesta janela!" if WINDND_AVAILABLE else ""
        subtitle_label = ttk.Label(
            title_frame,
            text=f"Análise inteligente com IA para extrair os melhores trechos + Divisão manual em lote via FFmpeg.{dnd_hint}",
            style="SubHeader.TLabel"
        )
        subtitle_label.pack(anchor="w")

        # Notebook Tab Container
        self.notebook = ttk.Notebook(main_container)
        self.notebook.pack(fill=tk.BOTH, expand=True)

        # Tab 1: AI Analyzer Tab
        self.tab_ai = ttk.Frame(self.notebook, padding=10)
        self.notebook.add(self.tab_ai, text="🤖 Análise Inteligente por IA")
        self._build_ai_analyzer_tab(self.tab_ai)

        # Tab 2: Manual Batch Splitter Tab
        self.tab_manual = ttk.Frame(self.notebook, padding=10)
        self.notebook.add(self.tab_manual, text="✂️ Divisão em Lote (Manual)")
        self._build_manual_splitter_tab(self.tab_manual)

    def _build_ai_analyzer_tab(self, parent: ttk.Frame):
        """Constructs AI Analyzer tab UI."""
        # Top Settings Card
        ai_card = ttk.Frame(parent, style="Card.TFrame", padding=10)
        ai_card.pack(fill=tk.X, pady=(0, 8))

        # Video File Selection
        lbl_video = ttk.Label(ai_card, text="Vídeo para Analisar:", style="Card.TLabel")
        lbl_video.grid(row=0, column=0, sticky="w", pady=4)

        entry_video = ttk.Entry(ai_card, textvariable=self.ai_video_path_var, width=50)
        entry_video.grid(row=0, column=1, sticky="ew", padx=8, pady=4)

        btn_browse_ai_video = ttk.Button(ai_card, text="Selecionar Vídeo...", style="Secondary.TButton", command=self._browse_ai_video)
        btn_browse_ai_video.grid(row=0, column=2, pady=4)

        # Mode Selection Row
        lbl_mode = ttk.Label(ai_card, text="Objetivo da Análise (IA):", style="Card.TLabel")
        lbl_mode.grid(row=1, column=0, sticky="w", pady=4)

        mode_values = list(AI_MODES.values())
        self.cb_ai_mode = ttk.Combobox(ai_card, values=mode_values, state="readonly", width=45)
        
        # Set default selection
        default_mode_label = AI_MODES.get(self.ai_mode_key_var.get(), mode_values[0])
        self.cb_ai_mode.set(default_mode_label)
        self.cb_ai_mode.grid(row=1, column=1, sticky="w", padx=8, pady=4)
        self.cb_ai_mode.bind("<<ComboboxSelected>>", self._on_ai_mode_selected)

        # Keywords Entry Row (visible when Keywords mode selected)
        self.lbl_kw = ttk.Label(ai_card, text="Palavras-chave:", style="Card.TLabel")
        self.lbl_kw.grid(row=2, column=0, sticky="w", pady=4)

        self.entry_kw = ttk.Entry(ai_card, textvariable=self.ai_keywords_var, width=45)
        self.entry_kw.grid(row=2, column=1, sticky="w", padx=8, pady=4)

        # AI Action Bar Row
        btn_run_ai = ttk.Button(
            ai_card,
            text="🤖 ANALISAR COM IA NOW",
            style="BigStart.TButton",
            command=self._start_ai_analysis
        )
        btn_run_ai.grid(row=1, column=2, rowspan=2, padx=5, pady=4, sticky="ns")

        ai_card.columnconfigure(1, weight=1)

        # Multi-stage Progress Indicators
        ai_prog_card = ttk.Frame(parent, style="Card.TFrame", padding=10)
        ai_prog_card.pack(fill=tk.X, pady=(0, 8))

        prog_grid = ttk.Frame(ai_prog_card, style="Card.TFrame")
        prog_grid.pack(fill=tk.X)

        # Stage 1: Audio Transcription
        lbl_t1 = ttk.Label(prog_grid, text="1. 🎙️ Transcrição Áudio:", style="Card.TLabel")
        lbl_t1.grid(row=0, column=0, sticky="w", padx=5)
        self.pb_transcribe = ttk.Progressbar(prog_grid, variable=self.ai_transcribe_pct_var, maximum=100, length=180)
        self.pb_transcribe.grid(row=0, column=1, padx=5)

        # Stage 2: AI Content Analysis
        lbl_t2 = ttk.Label(prog_grid, text="2. 🧠 Análise IA:", style="Card.TLabel")
        lbl_t2.grid(row=0, column=2, sticky="w", padx=5)
        self.pb_analyze = ttk.Progressbar(prog_grid, variable=self.ai_analyze_pct_var, maximum=100, length=180)
        self.pb_analyze.grid(row=0, column=3, padx=5)

        # Stage 3: FFmpeg Export
        lbl_t3 = ttk.Label(prog_grid, text="3. ✂️ Exportação:", style="Card.TLabel")
        lbl_t3.grid(row=0, column=4, sticky="w", padx=5)
        self.pb_export = ttk.Progressbar(prog_grid, variable=self.ai_export_pct_var, maximum=100, length=180)
        self.pb_export.grid(row=0, column=5, padx=5)

        prog_grid.columnconfigure(1, weight=1)
        prog_grid.columnconfigure(3, weight=1)
        prog_grid.columnconfigure(5, weight=1)

        self.lbl_ai_status = ttk.Label(ai_prog_card, textvariable=self.ai_status_var, style="Status.TLabel")
        self.lbl_ai_status.pack(anchor="w", pady=(4, 0))

        # Extracted Clips Table Card
        clips_card = ttk.Frame(parent, style="Card.TFrame", padding=10)
        clips_card.pack(fill=tk.BOTH, expand=True)

        lbl_table_header = ttk.Label(clips_card, text="Trechos Identificados pela IA:", style="Card.TLabel")
        lbl_table_header.pack(anchor="w", pady=(0, 4))

        # Interactive Clips Treeview
        tree_frame = ttk.Frame(clips_card, style="Card.TFrame")
        tree_frame.pack(fill=tk.BOTH, expand=True, pady=(0, 6))

        columns = ("sel", "start", "end", "dur", "reason", "conf")
        self.clips_tree = ttk.Treeview(tree_frame, columns=columns, show="headings", selectmode="browse", height=7)

        self.clips_tree.heading("sel", text="[✓]")
        self.clips_tree.heading("start", text="Início")
        self.clips_tree.heading("end", text="Fim")
        self.clips_tree.heading("dur", text="Duração")
        self.clips_tree.heading("reason", text="Motivo da Seleção pela IA")
        self.clips_tree.heading("conf", text="Confiança")

        self.clips_tree.column("sel", width=40, anchor="center")
        self.clips_tree.column("start", width=85, anchor="center")
        self.clips_tree.column("end", width=85, anchor="center")
        self.clips_tree.column("dur", width=70, anchor="center")
        self.clips_tree.column("reason", width=340, anchor="w")
        self.clips_tree.column("conf", width=80, anchor="center")

        scrollbar = ttk.Scrollbar(tree_frame, orient="vertical", command=self.clips_tree.yview)
        self.clips_tree.configure(yscrollcommand=scrollbar.set)

        self.clips_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        self.clips_tree.bind("<ButtonRelease-1>", self._on_clip_row_click)

        # Clips Action Buttons Bar
        clips_btn_frame = ttk.Frame(clips_card, style="Card.TFrame")
        clips_btn_frame.pack(fill=tk.X)

        btn_toggle_all = ttk.Button(clips_btn_frame, text="☑ Marcar / Desmarcar Todos", style="Secondary.TButton", command=self._toggle_all_clips)
        btn_toggle_all.pack(side=tk.LEFT, padx=(0, 5))

        btn_edit_clip = ttk.Button(clips_btn_frame, text="✏️ Editar Horários", style="Secondary.TButton", command=self._edit_selected_clip)
        btn_edit_clip.pack(side=tk.LEFT, padx=(0, 5))

        btn_inspect_ai = ttk.Button(clips_btn_frame, text="🔍 Prompt & Resposta IA", style="Secondary.TButton", command=self._show_raw_prompt_dialog)
        btn_inspect_ai.pack(side=tk.LEFT, padx=(0, 5))

        btn_export_sel = ttk.Button(clips_btn_frame, text="🎬 Exportar Selecionados", style="BigStart.TButton", command=self._export_selected_clips)
        btn_export_sel.pack(side=tk.RIGHT, padx=(5, 0))

        btn_export_srt = ttk.Button(clips_btn_frame, text="📝 Exportar SRT", style="Secondary.TButton", command=self._export_srt_subtitles)
        btn_export_srt.pack(side=tk.RIGHT, padx=(5, 0))

        btn_export_all = ttk.Button(clips_btn_frame, text="📦 Exportar Todos", style="Secondary.TButton", command=self._export_all_clips)
        btn_export_all.pack(side=tk.RIGHT)

        self._on_ai_mode_selected(None)

    def _show_raw_prompt_dialog(self):
        """Displays dialog showing exact prompt sent and raw response returned."""
        prompt_text = get_last_ai_prompt() or "Nenhum prompt gerado ainda."
        raw_text = get_last_raw_response() or "Nenhuma resposta bruta recebida ainda."

        dialog = tk.Toplevel(self)
        dialog.title("🔍 Inspeção de IA: Prompt Exato e Resposta Bruta do Modelo")
        dialog.geometry("750x550")
        dialog.configure(bg=COLOR_CARD_DARK)
        dialog.transient(self)

        notebook = ttk.Notebook(dialog)
        notebook.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        # Tab 1: Prompt
        tab_p = ttk.Frame(notebook, padding=5)
        notebook.add(tab_p, text="1. Prompt Exato Enviado ao Modelo")

        txt_p = tk.Text(tab_p, bg="#1E1E2E", fg="#F8F8F2", font=("Consolas", 9), wrap="word")
        txt_p.insert("1.0", prompt_text)
        txt_p.pack(fill=tk.BOTH, expand=True)

        # Tab 2: Raw Response
        tab_r = ttk.Frame(notebook, padding=5)
        notebook.add(tab_r, text="2. Resposta Bruta (Raw JSON) Retornada")

        txt_r = tk.Text(tab_r, bg="#1E1E2E", fg="#50FA7B", font=("Consolas", 9), wrap="word")
        txt_r.insert("1.0", raw_text)
        txt_r.pack(fill=tk.BOTH, expand=True)

    def _build_manual_splitter_tab(self, parent: ttk.Frame):
        """Constructs Manual Batch Splitter tab UI."""
        # Queue Card
        queue_card = ttk.Frame(parent, style="Card.TFrame", padding=10)
        queue_card.pack(fill=tk.BOTH, expand=True, pady=(0, 8))

        lbl_queue_title = ttk.Label(queue_card, text="1. Fila de Vídeos para Processar:", style="Card.TLabel")
        lbl_queue_title.pack(anchor="w", pady=(0, 4))

        tree_frame = ttk.Frame(queue_card, style="Card.TFrame")
        tree_frame.pack(fill=tk.BOTH, expand=True, pady=(0, 6))

        columns = ("name", "duration", "size", "status")
        self.queue_tree = ttk.Treeview(tree_frame, columns=columns, show="headings", selectmode="extended", height=5)
        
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

        # Settings Card
        settings_card = ttk.Frame(parent, style="Card.TFrame", padding=10)
        settings_card.pack(fill=tk.X, pady=(0, 8))

        lbl_settings_header = ttk.Label(settings_card, text="2. Configurações de Saída e Modo de Divisão:", style="Card.TLabel")
        lbl_settings_header.grid(row=0, column=0, columnspan=3, sticky="w", pady=(0, 6))

        lbl_out = ttk.Label(settings_card, text="Pasta de Saída:", style="Card.TLabel")
        lbl_out.grid(row=1, column=0, sticky="w", pady=4)

        entry_out = ttk.Entry(settings_card, textvariable=self.output_dir_var, width=45)
        entry_out.grid(row=1, column=1, sticky="ew", padx=8, pady=4)

        btn_browse_out = ttk.Button(settings_card, text="Buscar...", style="Secondary.TButton", command=self._browse_output_dir)
        btn_browse_out.grid(row=1, column=2, pady=4)

        lbl_mode_title = ttk.Label(settings_card, text="Modo de Divisão:", style="Card.TLabel")
        lbl_mode_title.grid(row=2, column=0, sticky="w", pady=(6, 4))

        mode_opts_frame = ttk.Frame(settings_card, style="Card.TFrame")
        mode_opts_frame.grid(row=2, column=1, columnspan=2, sticky="w", pady=(6, 4))

        rb_parts = ttk.Radiobutton(
            mode_opts_frame,
            text="Por número de partes iguais:",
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

        # Action Card
        action_card = ttk.Frame(parent, style="Card.TFrame", padding=10)
        action_card.pack(fill=tk.X, pady=(0, 8))

        self.lbl_ffmpeg_status = ttk.Label(action_card, text="Verificando FFmpeg...", style="Status.TLabel")
        self.lbl_ffmpeg_status.pack(side=tk.LEFT, padx=(0, 5))

        btn_select_ffmpeg = ttk.Button(action_card, text="FFmpeg...", style="Secondary.TButton", command=self._browse_ffmpeg_binary)
        btn_select_ffmpeg.pack(side=tk.LEFT, padx=(0, 10))

        self.btn_start = ttk.Button(
            action_card,
            text="▶ INICIAR PROCESSAMENTO (DIVIDIR VÍDEOS)",
            style="BigStart.TButton",
            command=self._start_batch_processing
        )
        self.btn_start.pack(side=tk.RIGHT, padx=(10, 0))

        self.btn_cancel = ttk.Button(
            action_card,
            text="Cancelar",
            style="Secondary.TButton",
            command=self._cancel_processing,
            state="disabled"
        )
        self.btn_cancel.pack(side=tk.RIGHT)

        # Dual Progress Card
        progress_card = ttk.Frame(parent, style="Card.TFrame", padding=10)
        progress_card.pack(fill=tk.X)

        lbl_q_prog = ttk.Label(progress_card, text="Progresso Geral da Fila:", style="Card.TLabel")
        lbl_q_prog.pack(anchor="w")

        self.queue_progress_bar = ttk.Progressbar(progress_card, orient="horizontal", mode="determinate")
        self.queue_progress_bar.pack(fill=tk.X, pady=(2, 4))

        lbl_v_prog = ttk.Label(progress_card, text="Progresso do Vídeo Atual:", style="Card.TLabel")
        lbl_v_prog.pack(anchor="w")

        self.video_progress_bar = ttk.Progressbar(progress_card, orient="horizontal", mode="determinate")
        self.video_progress_bar.pack(fill=tk.X, pady=(2, 4))

        self.lbl_status = ttk.Label(progress_card, textvariable=self.status_var, style="Status.TLabel")
        self.lbl_status.pack(anchor="w")

        self._on_mode_change()

    def _on_ai_mode_selected(self, event):
        """Handles AI mode dropdown selection."""
        selected_label = self.cb_ai_mode.get()
        # Find key from label
        for k, v in AI_MODES.items():
            if v == selected_label:
                self.ai_mode_key_var.set(k)
                break

        if self.ai_mode_key_var.get() == "keywords":
            self.lbl_kw.grid()
            self.entry_kw.grid()
        else:
            self.lbl_kw.grid_remove()
            self.entry_kw.grid_remove()

        self._persist_current_settings()

    def _browse_ai_video(self):
        """Pick video file for AI analysis."""
        file_path = filedialog.askopenfilename(
            title="Selecione o vídeo para análise com IA",
            filetypes=FILE_DIALOG_TYPES
        )
        if file_path:
            self.ai_video_path_var.set(file_path)
            if not self.output_dir_var.get():
                self.output_dir_var.set(os.path.dirname(file_path))
                self._persist_current_settings()

    def _start_ai_analysis(self):
        """Launches AI transcription and content analysis in worker thread."""
        if self.is_processing:
            return

        video_path = self.ai_video_path_var.get().strip()
        if not video_path or not os.path.isfile(video_path):
            messagebox.showerror("Erro de Validação", "Por favor, selecione um arquivo de vídeo válido para análise.")
            return

        ffmpeg_path = get_ffmpeg_path(self.custom_ffmpeg_dir_var.get() or None)
        if not ffmpeg_path:
            messagebox.showerror("FFmpeg Ausente", "O FFmpeg não foi encontrado!")
            return

        self.is_processing = True
        self.ai_transcribe_pct_var.set(0)
        self.ai_analyze_pct_var.set(0)
        self.ai_export_pct_var.set(0)
        self.ai_status_var.set("Iniciando fluxo de inteligência artificial...")

        # Clear existing clips tree
        for item in self.clips_tree.get_children():
            self.clips_tree.delete(item)
        self.extracted_ai_clips.clear()

        mode_key = self.ai_mode_key_var.get()
        kw_query = self.ai_keywords_var.get().strip()

        thread = threading.Thread(
            target=self._ai_worker_thread,
            args=(video_path, mode_key, kw_query),
            daemon=True
        )
        thread.start()

    def _ai_worker_thread(self, video_path: str, mode_key: str, kw_query: str):
        """Background worker thread for AI transcription and clip extraction."""
        try:
            # Stage 1: Audio Transcription
            def t_cb(pct: float, msg: str):
                self.after(0, lambda: self._update_ai_stage(1, pct, msg))

            segments = transcribe_video_audio(
                video_path=video_path,
                ffmpeg_dir=self.custom_ffmpeg_dir_var.get() or None,
                progress_callback=t_cb
            )

            # Stage 2: AI Content Analysis
            self.after(0, lambda: self._update_ai_stage(2, 30.0, "Analisando padrões e identificando melhores trechos..."))

            clips = analyze_transcript(
                segments=segments,
                mode=mode_key,
                keywords_query=kw_query,
                max_clips=10
            )

            self.after(0, lambda: self._update_ai_stage(2, 100.0, f"Análise de IA concluída! {len(clips)} trecho(s) encontrados."))
            self.after(0, lambda: self._populate_ai_clips_table(clips))

        except Exception as e:
            err_msg = str(e)
            self.after(0, lambda: messagebox.showerror("Erro na Análise de IA", f"Ocorreu um erro durante a análise:\n\n{err_msg}"))
            self.after(0, lambda: self.ai_status_var.set("Erro durante o processamento de IA."))
        finally:
            self.after(0, lambda: setattr(self, "is_processing", False))

    def _update_ai_stage(self, stage: int, pct: float, msg: str):
        """Updates multi-stage progress indicators."""
        if stage == 1:
            self.ai_transcribe_pct_var.set(pct)
        elif stage == 2:
            self.ai_analyze_pct_var.set(pct)
        elif stage == 3:
            self.ai_export_pct_var.set(pct)
        self.ai_status_var.set(msg)

    def _populate_ai_clips_table(self, clips: List[Dict[str, Any]]):
        """Populates clips treeview table with extracted AI clips."""
        self.extracted_ai_clips = clips
        for clip in clips:
            chk_symbol = "☑" if clip.get("selected", True) else "☐"
            self.clips_tree.insert(
                "",
                "end",
                iid=clip["id"],
                values=(
                    chk_symbol,
                    clip["start_time"],
                    clip["end_time"],
                    clip["duration_str"],
                    clip["reason"],
                    f"{clip['confidence']}%"
                )
            )

    def _on_clip_row_click(self, event):
        """Toggles checkbox on clip row click."""
        item_id = self.clips_tree.focus()
        if not item_id:
            return

        for clip in self.extracted_ai_clips:
            if clip["id"] == item_id:
                clip["selected"] = not clip.get("selected", True)
                chk_symbol = "☑" if clip["selected"] else "☐"
                vals = self.clips_tree.item(item_id, "values")
                self.clips_tree.item(item_id, values=(chk_symbol, vals[1], vals[2], vals[3], vals[4], vals[5]))
                break

    def _toggle_all_clips(self):
        """Toggles selection for all clips."""
        if not self.extracted_ai_clips:
            return

        all_selected = all(c.get("selected", True) for c in self.extracted_ai_clips)
        new_state = not all_selected

        for clip in self.extracted_ai_clips:
            clip["selected"] = new_state
            chk_symbol = "☑" if new_state else "☐"
            item_id = clip["id"]
            if self.clips_tree.exists(item_id):
                vals = self.clips_tree.item(item_id, "values")
                self.clips_tree.item(item_id, values=(chk_symbol, vals[1], vals[2], vals[3], vals[4], vals[5]))

    def _edit_selected_clip(self):
        """Opens dialog to edit selected clip start/end timestamps."""
        selected_id = self.clips_tree.focus()
        if not selected_id:
            messagebox.showinfo("Nenhum Trecho Selecionado", "Selecione um trecho na tabela para editar os horários.")
            return

        target_clip = None
        for c in self.extracted_ai_clips:
            if c["id"] == selected_id:
                target_clip = c
                break

        if not target_clip:
            return

        # Simple Edit Dialog Window
        dialog = tk.Toplevel(self)
        dialog.title("Editar Horários do Trecho")
        dialog.geometry("380x220")
        dialog.configure(bg=COLOR_CARD_DARK)
        dialog.transient(self)
        dialog.grab_set()

        lbl_t = ttk.Label(dialog, text=f"Editar Trecho: {target_clip['reason']}", style="Card.TLabel", font=("Segoe UI", 9, "bold"))
        lbl_t.pack(pady=10)

        f_inputs = ttk.Frame(dialog, style="Card.TFrame")
        f_inputs.pack(pady=5)

        ttk.Label(f_inputs, text="Horário Inicial (HH:MM:SS):", style="Card.TLabel").grid(row=0, column=0, pady=5, sticky="w")
        var_start = tk.StringVar(value=target_clip["start_time"])
        entry_s = ttk.Entry(f_inputs, textvariable=var_start, width=15)
        entry_s.grid(row=0, column=1, pady=5, padx=5)

        ttk.Label(f_inputs, text="Horário Final (HH:MM:SS):", style="Card.TLabel").grid(row=1, column=0, pady=5, sticky="w")
        var_end = tk.StringVar(value=target_clip["end_time"])
        entry_e = ttk.Entry(f_inputs, textvariable=var_end, width=15)
        entry_e.grid(row=1, column=1, pady=5, padx=5)

        def save_clip_edits():
            try:
                new_start_sec = parse_time_to_seconds(var_start.get())
                new_end_sec = parse_time_to_seconds(var_end.get())

                if new_end_sec <= new_start_sec:
                    messagebox.showerror("Erro", "O horário final deve ser maior que o horário inicial.", parent=dialog)
                    return

                target_clip["start_sec"] = new_start_sec
                target_clip["end_sec"] = new_end_sec
                target_clip["start_time"] = format_seconds_to_ffmpeg_time(new_start_sec)
                target_clip["end_time"] = format_seconds_to_ffmpeg_time(new_end_sec)
                dur = new_end_sec - new_start_sec
                target_clip["duration_sec"] = dur
                target_clip["duration_str"] = f"{dur:.1f}s"

                chk_symbol = "☑" if target_clip.get("selected", True) else "☐"
                self.clips_tree.item(
                    selected_id,
                    values=(
                        chk_symbol,
                        target_clip["start_time"],
                        target_clip["end_time"],
                        target_clip["duration_str"],
                        target_clip["reason"],
                        f"{target_clip['confidence']}%"
                    )
                )
                dialog.destroy()
            except Exception as ve:
                messagebox.showerror("Erro de Validação", str(ve), parent=dialog)

        btn_save = ttk.Button(dialog, text="Salvar Alterações", style="Primary.TButton", command=save_clip_edits)
        btn_save.pack(pady=15)

    def _export_selected_clips(self):
        """Exports checked clips using FFmpeg stream copy."""
        selected_clips = [c for c in self.extracted_ai_clips if c.get("selected", True)]
        if not selected_clips:
            messagebox.showinfo("Nenhum Trecho Selecionado", "Marque pelo menos um trecho na tabela para exportar.")
            return

        self._run_clips_export(selected_clips)

    def _export_all_clips(self):
        """Exports all identified clips."""
        if not self.extracted_ai_clips:
            messagebox.showinfo("Nenhum Trecho", "Não há trechos gerados para exportar.")
            return

        self._run_clips_export(list(self.extracted_ai_clips))

    def _run_clips_export(self, clips_to_export: List[Dict[str, Any]]):
        """Launches clip export thread."""
        video_path = self.ai_video_path_var.get().strip()
        output_dir = self.output_dir_var.get().strip()

        if not output_dir:
            output_dir = filedialog.askdirectory(title="Selecione a pasta para salvar os trechos de IA")
            if not output_dir:
                return
            self.output_dir_var.set(output_dir)
            self._persist_current_settings()

        self.is_processing = True
        self.ai_export_pct_var.set(0)
        self.ai_status_var.set(f"Exportando {len(clips_to_export)} trechos com FFmpeg (Stream Copy)...")

        thread = threading.Thread(
            target=self._export_worker_thread,
            args=(video_path, output_dir, clips_to_export),
            daemon=True
        )
        thread.start()

    def _export_worker_thread(self, video_path: str, output_dir: str, clips: List[Dict[str, Any]]):
        """Worker thread for exporting clips via FFmpeg."""
        try:
            splitter = VideoSplitter(self.custom_ffmpeg_dir_var.get() or None)
            
            def exp_cb(pct: float, msg: str):
                self.after(0, lambda: self._update_ai_stage(3, pct, msg))

            if self.ai_mode_key_var.get() == "interview":
                files = splitter.generate_interview_clips(
                    input_file=video_path,
                    output_dir=output_dir,
                    clips=clips,
                    progress_callback=exp_cb,
                    status_callback=None
                )
            else:
                files = splitter.export_custom_clips(
                    input_file=video_path,
                    output_dir=output_dir,
                    clips=clips,
                    progress_callback=exp_cb,
                    status_callback=None
                )

            self.after(0, lambda: self.ai_export_pct_var.set(100))
            self.after(0, lambda: messagebox.showinfo(
                "Exportação Concluída!",
                f"Foram exportados {len(files)} trechos de IA com sucesso na pasta:\n{output_dir}"
            ))
            self.after(0, lambda: self.ai_status_var.set(f"Concluído! {len(files)} trechos salvos em {output_dir}."))

        except Exception as e:
            err_msg = str(e)
            self.after(0, lambda: messagebox.showerror("Erro na Exportação", f"Erro ao exportar trechos:\n\n{err_msg}"))
        finally:
            self.after(0, lambda: setattr(self, "is_processing", False))

    def _export_srt_subtitles(self):
        """Exports .srt subtitle files for selected AI clips."""
        selected_clips = [c for c in self.extracted_ai_clips if c.get("selected", True)]
        if not selected_clips:
            messagebox.showinfo("Nenhum Trecho Selecionado", "Marque pelo menos um trecho na tabela para exportar legendas SRT.")
            return

        video_path = self.ai_video_path_var.get().strip()
        output_dir = self.output_dir_var.get().strip()

        if not output_dir:
            output_dir = filedialog.askdirectory(title="Selecione a pasta para salvar as legendas SRT")
            if not output_dir:
                return
            self.output_dir_var.set(output_dir)
            self._persist_current_settings()

        self.is_processing = True
        self.ai_export_pct_var.set(0)
        self.ai_status_var.set(f"Exportando {len(selected_clips)} legendas SRT...")

        thread = threading.Thread(
            target=self._export_srt_worker_thread,
            args=(video_path, output_dir, selected_clips),
            daemon=True
        )
        thread.start()

    def _export_srt_worker_thread(self, video_path: str, output_dir: str, clips: List[Dict[str, Any]]):
        """Worker thread for exporting SRT subtitles."""
        try:
            splitter = VideoSplitter(self.custom_ffmpeg_dir_var.get() or None)

            def exp_cb(pct: float, msg: str):
                self.after(0, lambda: self._update_ai_stage(3, pct, msg))

            srt_files = splitter.export_clip_srt(
                input_file=video_path,
                output_dir=output_dir,
                clips=clips,
                progress_callback=exp_cb,
                status_callback=None
            )

            self.after(0, lambda: self.ai_export_pct_var.set(100))
            self.after(0, lambda: messagebox.showinfo(
                "Legendas SRT Exportadas!",
                f"Foram salvas {len(srt_files)} legendas SRT com sucesso na pasta:\n{output_dir}"
            ))
            self.after(0, lambda: self.ai_status_var.set(f"Concluído! {len(srt_files)} legendas SRT salvas em {output_dir}."))

        except Exception as e:
            err_msg = str(e)
            self.after(0, lambda: messagebox.showerror("Erro ao Exportar SRT", f"Erro ao gerar legendas SRT:\n\n{err_msg}"))
        finally:
            self.after(0, lambda: setattr(self, "is_processing", False))

    # --- Manual Splitter Handlers (Preserved from v0.2.1) ---
    def _setup_drag_and_drop(self):
        if WINDND_AVAILABLE:
            try:
                windnd.hook_dropfiles(self, self._on_files_dropped)
            except Exception as e:
                print(f"Não foi possível inicializar windnd Drag & Drop: {e}")

    def _on_files_dropped(self, raw_files):
        files_to_add: List[str] = []
        for raw in raw_files:
            path_str = raw.decode("utf-8", errors="ignore") if isinstance(raw, bytes) else str(raw)
            path_str = os.path.abspath(path_str.strip())

            if os.path.isfile(path_str):
                ext = os.path.splitext(path_str)[1].lower()
                if ext in SUPPORTED_EXTENSIONS:
                    files_to_add.append(path_str)
            elif os.path.isdir(path_str):
                for root, _, files in os.walk(path_str):
                    for f in files:
                        ext = os.path.splitext(f)[1].lower()
                        if ext in SUPPORTED_EXTENSIONS:
                            files_to_add.append(os.path.join(root, f))

        if files_to_add:
            self._add_videos_to_queue(files_to_add)
            if not self.ai_video_path_var.get() and files_to_add:
                self.ai_video_path_var.set(files_to_add[0])

    def _check_ffmpeg_initial(self):
        path = get_ffmpeg_path(self.custom_ffmpeg_dir_var.get() or None)
        if path:
            self.lbl_ffmpeg_status.config(text=f"✓ FFmpeg: OK ({os.path.basename(path)})", style="Card.TLabel")
        else:
            self.lbl_ffmpeg_status.config(text="⚠ FFmpeg não encontrado!", style="Error.TLabel")

    def _browse_ffmpeg_binary(self):
        folder = filedialog.askdirectory(title="Selecione a pasta onde está o ffmpeg.exe")
        if folder:
            self.custom_ffmpeg_dir_var.set(folder)
            self._check_ffmpeg_initial()
            self._persist_current_settings()

    def _browse_add_videos(self):
        files = filedialog.askopenfilenames(
            title="Selecione os arquivos de vídeo",
            filetypes=FILE_DIALOG_TYPES
        )
        if files:
            self._add_videos_to_queue(list(files))

    def _browse_add_folder(self):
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
        added_count = 0
        if file_paths and not self.output_dir_var.get():
            self.output_dir_var.set(os.path.dirname(file_paths[0]))
            self._persist_current_settings()

        for path in file_paths:
            if path in self.video_queue:
                continue

            self.video_queue.append(path)
            file_name = os.path.basename(path)
            size_mb = os.path.getsize(path) / (1024 * 1024) if os.path.isfile(path) else 0.0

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
        self.video_queue.clear()
        self.queue_data.clear()
        for item in self.queue_tree.get_children():
            self.queue_tree.delete(item)
        self.status_var.set("Fila limpa.")

    def _browse_output_dir(self):
        folder = filedialog.askdirectory(title="Selecione a pasta de saída")
        if folder:
            self.output_dir_var.set(folder)
            self._persist_current_settings()

    def _on_mode_change(self):
        if self.mode_var.get() == "parts":
            self.entry_parts.config(state="normal")
            self.entry_duration.config(state="disabled")
        else:
            self.entry_parts.config(state="disabled")
            self.entry_duration.config(state="normal")
        self._persist_current_settings()

    def _persist_current_settings(self):
        current = {
            "output_dir": self.output_dir_var.get().strip(),
            "mode": self.mode_var.get(),
            "parts_val": self.parts_val_var.get().strip(),
            "duration_val": self.duration_val_var.get().strip(),
            "custom_ffmpeg_dir": self.custom_ffmpeg_dir_var.get().strip(),
            "ai_mode": self.ai_mode_key_var.get(),
            "ai_keywords": self.ai_keywords_var.get().strip()
        }
        save_settings(current)

    def _start_batch_processing(self):
        if self.is_processing:
            return

        if not self.video_queue:
            messagebox.showerror("Fila Vazia", "Por favor, adicione pelo menos um vídeo à fila antes de iniciar o processamento.")
            return

        output_dir = self.output_dir_var.get().strip()
        if not output_dir:
            messagebox.showerror("Erro de Validação", "Por favor, selecione uma pasta de saída.")
            return

        ffmpeg_path = get_ffmpeg_path(self.custom_ffmpeg_dir_var.get() or None)
        if not ffmpeg_path:
            messagebox.showerror("FFmpeg Ausente", "O FFmpeg não foi encontrado!")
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
        total_items = len(input_files)

        def queue_cb(pct: float, msg: str):
            self.after(0, lambda p=pct, m=msg: self._update_queue_progress(p, m))

        def segment_cb(pct: float, msg: str):
            self.after(0, lambda p=pct: self._update_segment_progress(p, msg))

        def item_status_cb(file_path: str, status: str, details: str):
            self.after(0, lambda fp=file_path, st=status, det=details: self._update_tree_item_status(fp, st, det))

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
