"""
FFmpeg utility module for finding binaries, inspecting video metadata,
and formatting time parameters safely.
"""

import os
import sys
import shutil
import subprocess
import re
from typing import Optional, Tuple, Dict, Any

from config import FFMPEG_BINARY_NAME, FFPROBE_BINARY_NAME, get_base_dir


def find_binary(binary_name: str, custom_dir: Optional[str] = None) -> Optional[str]:
    """
    Search for a binary (ffmpeg or ffprobe) in:
    1. Custom directory (if specified)
    2. Current executable / script directory
    3. System PATH
    """
    if custom_dir:
        candidate = os.path.join(custom_dir, binary_name)
        if os.path.isfile(candidate) and os.access(candidate, os.X_OK):
            return candidate
        # Check inside a 'bin' subdirectory if present
        candidate_bin = os.path.join(custom_dir, "bin", binary_name)
        if os.path.isfile(candidate_bin) and os.access(candidate_bin, os.X_OK):
            return candidate_bin

    # Check script / executable directory
    base_dir = get_base_dir()
    local_path = os.path.join(base_dir, binary_name)
    if os.path.isfile(local_path):
        return local_path

    # Check sys.executable directory (useful in PyInstaller / virtual environments)
    exe_dir = os.path.dirname(sys.executable)
    exe_local_path = os.path.join(exe_dir, binary_name)
    if os.path.isfile(exe_local_path):
        return exe_local_path

    # Check system PATH
    found_in_path = shutil.which(binary_name)
    if found_in_path:
        return found_in_path

    return None


def get_ffmpeg_path(custom_dir: Optional[str] = None) -> Optional[str]:
    """Returns absolute path to ffmpeg binary if found."""
    return find_binary(FFMPEG_BINARY_NAME, custom_dir)


def get_ffprobe_path(custom_dir: Optional[str] = None) -> Optional[str]:
    """Returns absolute path to ffprobe binary if found."""
    return find_binary(FFPROBE_BINARY_NAME, custom_dir)


def parse_time_to_seconds(time_str: str) -> float:
    """
    Converts time input into total seconds.
    Supported formats:
    - Pure numbers: "120" -> 120.0
    - MM:SS: "05:30" -> 330.0
    - HH:MM:SS: "01:15:30" -> 4530.0
    - HH:MM:SS.mmm: "00:01:05.500" -> 65.5
    """
    time_str = time_str.strip()
    if not time_str:
        raise ValueError("Tempo não pode ser vazio.")

    # Try numeric string directly
    try:
        val = float(time_str)
        if val <= 0:
            raise ValueError("O tempo deve ser maior que zero.")
        return val
    except ValueError:
        pass

    # Split by colon
    parts = time_str.split(":")
    if len(parts) == 2:  # MM:SS
        m, s = float(parts[0]), float(parts[1])
        return m * 60.0 + s
    elif len(parts) == 3:  # HH:MM:SS
        h, m, s = float(parts[0]), float(parts[1]), float(parts[2])
        return h * 3600.0 + m * 60.0 + s
    else:
        raise ValueError(f"Formato de tempo inválido: '{time_str}'. Use HH:MM:SS, MM:SS ou segundos.")


def format_seconds_to_ffmpeg_time(seconds: float) -> str:
    """Formats float seconds into HH:MM:SS.mmm format for FFmpeg commands."""
    hours = int(seconds // 3600)
    remainder = seconds % 3600
    minutes = int(remainder // 60)
    secs = remainder % 60
    return f"{hours:02d}:{minutes:02d}:{secs:06.3f}"


def get_video_duration(video_path: str, ffmpeg_dir: Optional[str] = None) -> float:
    """
    Retrieves video duration in seconds using ffprobe or fallback ffmpeg -i inspection.
    """
    if not os.path.isfile(video_path):
        raise FileNotFoundError(f"Arquivo de vídeo não encontrado: {video_path}")

    ffprobe_path = get_ffprobe_path(ffmpeg_dir)
    if ffprobe_path:
        cmd = [
            ffprobe_path,
            "-v", "error",
            "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1",
            video_path
        ]
        try:
            result = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, check=True)
            output = result.stdout.strip()
            if output:
                return float(output)
        except Exception:
            pass  # Fallback to ffmpeg below if ffprobe fails

    # Fallback to ffmpeg -i
    ffmpeg_path = get_ffmpeg_path(ffmpeg_dir)
    if not ffmpeg_path:
        raise RuntimeError("FFmpeg não foi encontrado no sistema ou na pasta especificada.")

    cmd = [ffmpeg_path, "-i", video_path]
    result = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    # Parse Duration: HH:MM:SS.mm from stderr
    match = re.search(r"Duration:\s*(\d+):(\d+):(\d+\.\d+)", result.stderr)
    if match:
        h, m, s = float(match.group(1)), float(match.group(2)), float(match.group(3))
        return h * 3600.0 + m * 60.0 + s

    raise RuntimeError("Não foi possível obter a duração do vídeo. Verifique se o arquivo é um vídeo válido.")
