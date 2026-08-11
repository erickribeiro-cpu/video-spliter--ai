"""
Configuration file for Smart Video Analyzer & Splitter v0.3.0.
Contains constants, file filter definitions, UI theme configurations, and AI mode definitions.
"""

import os
import sys

APP_NAME = "Smart Video Analyzer"
APP_VERSION = "0.3.0"
APP_AUTHOR = "Antigravity AI"

# Default window settings
WINDOW_TITLE = f"{APP_NAME} v{APP_VERSION}"
WINDOW_MIN_WIDTH = 880
WINDOW_MIN_HEIGHT = 720

SETTINGS_FILE_NAME = "settings.json"

# Supported video extensions
SUPPORTED_EXTENSIONS = (
    ".mp4", ".mkv", ".avi", ".mov", ".wmv", ".flv", ".webm",
    ".m4v", ".ts", ".mts", ".m2ts", ".vob", ".ogv", ".3gp"
)

FILE_DIALOG_TYPES = [
    ("Arquivos de Vídeo", "*.mp4 *.mkv *.avi *.mov *.wmv *.flv *.webm *.m4v *.ts *.mts *.m2ts *.vob *.ogv *.3gp"),
    ("Todos os Arquivos", "*.*")
]

# AI Analysis Modes
AI_MODES = {
    "viral_shorts": "📱 Trechos Virais (Shorts / Reels / TikTok)",
    "interview": "🎙️ Entrevista / Podcast (Pergunta + Resposta Completa)",
    "highlights": "🌟 Highlights (Melhores Momentos)",
    "impactful": "⚡ Falas Impactantes & Citações",
    "educational": "🎓 Conteúdo Educativo & Tutoriais",
    "summary": "📝 Resumo Automático do Vídeo",
    "keywords": "🔍 Palavras-chave Específicas"
}

# Theme Colors (Modern Dark Palette)
COLOR_BG_DARK = "#1E1E2E"       # Main background
COLOR_CARD_DARK = "#282A36"     # Container card background
COLOR_ACCENT = "#7D56F4"        # Primary purple accent
COLOR_ACCENT_HOVER = "#6C43E0"  # Hover state for primary button
COLOR_TEXT_PRIMARY = "#F8F8F2"  # Main text
COLOR_TEXT_SECONDARY = "#6272A4"# Muted text
COLOR_SUCCESS = "#50FA7B"       # Green success status
COLOR_WARNING = "#FFB86C"       # Orange warning
COLOR_ERROR = "#FF5555"         # Red error status
COLOR_BORDER = "#44475A"        # Subtle border color

# Default ffmpeg executable names
FFMPEG_BINARY_NAME = "ffmpeg.exe" if sys.platform == "win32" else "ffmpeg"
FFPROBE_BINARY_NAME = "ffprobe.exe" if sys.platform == "win32" else "ffprobe"

def get_base_dir() -> str:
    """Get absolute path to resource, works for dev and for PyInstaller bundle."""
    if getattr(sys, 'frozen', False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))
