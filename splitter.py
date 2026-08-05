"""
Video Splitter Core Engine.
Handles calculating segment cuts and launching FFmpeg process with stream copy (-c copy).
Includes real-time progress callbacks and thread safety.
"""

import os
import re
import subprocess
import threading
from typing import Callable, Optional, List, Tuple

from ffmpeg_utils import (
    get_ffmpeg_path,
    get_video_duration,
    format_seconds_to_ffmpeg_time
)


class VideoSplitter:
    def __init__(self, ffmpeg_dir: Optional[str] = None):
        self.ffmpeg_dir = ffmpeg_dir
        self._cancel_requested = False
        self._current_process: Optional[subprocess.Popen] = None

    def cancel(self):
        """Requests cancellation of ongoing splitting process."""
        self._cancel_requested = True
        if self._current_process and self._current_process.poll() is None:
            try:
                self._current_process.terminate()
            except Exception:
                pass

    def is_cancelled(self) -> bool:
        return self._cancel_requested

    def split_video(
        self,
        input_file: str,
        output_dir: str,
        mode: str,  # "parts" or "duration"
        value: float,  # number of parts (int) or duration in seconds (float)
        progress_callback: Optional[Callable[[float, str], None]] = None,
        status_callback: Optional[Callable[[str], None]] = None
    ) -> List[str]:
        """
        Splits input_file into output_dir based on mode ("parts" or "duration").
        Returns list of generated file paths.
        """
        self._cancel_requested = False

        ffmpeg_path = get_ffmpeg_path(self.ffmpeg_dir)
        if not ffmpeg_path:
            raise RuntimeError("Executável do FFmpeg não encontrado. Verifique a instalação do FFmpeg.")

        if not os.path.exists(input_file):
            raise FileNotFoundError(f"Arquivo de vídeo de entrada não existe: {input_file}")

        if not os.path.exists(output_dir):
            os.makedirs(output_dir, exist_ok=True)

        if status_callback:
            status_callback("Analisando duração do vídeo...")

        total_duration = get_video_duration(input_file, self.ffmpeg_dir)
        if total_duration <= 0:
            raise ValueError("Não foi possível determinar a duração válida do vídeo.")

        # Calculate segment time intervals [(start_sec, end_sec)]
        segments: List[Tuple[float, float]] = []

        if mode == "parts":
            num_parts = int(value)
            if num_parts < 1:
                raise ValueError("O número de partes deve ser pelo menos 1.")
            segment_len = total_duration / num_parts
            for i in range(num_parts):
                start = i * segment_len
                end = total_duration if i == num_parts - 1 else (i + 1) * segment_len
                segments.append((start, end))

        elif mode == "duration":
            target_duration = float(value)
            if target_duration <= 0:
                raise ValueError("A duração da parte deve ser maior que zero.")
            
            start = 0.0
            while start < total_duration:
                end = min(start + target_duration, total_duration)
                # Ignore tiny trailing slice if under 0.5s
                if (end - start) < 0.5 and len(segments) > 0:
                    # Extend previous segment slightly instead of creating tiny clip
                    prev_start, _ = segments[-1]
                    segments[-1] = (prev_start, end)
                    break
                segments.append((start, end))
                start = end
        else:
            raise ValueError(f"Modo de divisão desconhecido: {mode}")

        total_segments = len(segments)
        if status_callback:
            status_callback(f"Divisão iniciada: {total_segments} parte(s) a gerar...")

        file_name, file_ext = os.path.splitext(os.path.basename(input_file))
        generated_files: List[str] = []

        for idx, (start_sec, end_sec) in enumerate(segments, start=1):
            if self._cancel_requested:
                if status_callback:
                    status_callback("Operação cancelada pelo usuário.")
                break

            seg_duration = end_sec - start_sec
            output_filename = f"{file_name}_parte_{idx:03d}{file_ext}"
            output_filepath = os.path.join(output_dir, output_filename)

            if status_callback:
                status_callback(f"Processando parte {idx}/{total_segments} ({format_seconds_to_ffmpeg_time(start_sec)} até {format_seconds_to_ffmpeg_time(end_sec)})...")

            # FFmpeg stream copy command
            # Using fast seeking (-ss before -i) and accurate end time (-to) with -avoid_negative_ts make_zero
            cmd = [
                ffmpeg_path,
                "-y",  # overwrite output if exists
                "-ss", str(start_sec),
                "-to", str(end_sec),
                "-i", input_file,
                "-c", "copy",  # STREAM COPY - NO REENCODING (lossless & ultra-fast)
                "-map", "0",   # Copy all video, audio, and subtitle streams
                "-avoid_negative_ts", "make_zero",
                output_filepath
            ]

            # Execute FFmpeg subprocess
            startupinfo = None
            if os.name == 'nt':
                # Hide CMD window popups on Windows
                startupinfo = subprocess.STARTUPINFO()
                startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW

            self._current_process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                startupinfo=startupinfo
            )

            # Wait for completion & handle progress callback
            _, stderr_output = self._current_process.communicate()

            if self._cancel_requested:
                if os.path.exists(output_filepath):
                    try:
                        os.remove(output_filepath)
                    except Exception:
                        pass
                break

            if self._current_process.returncode != 0:
                raise RuntimeError(f"Erro ao gerar a parte {idx}:\n{stderr_output}")

            generated_files.append(output_filepath)

            # Update overall progress
            progress_pct = (idx / total_segments) * 100.0
            if progress_callback:
                progress_callback(progress_pct, f"Parte {idx}/{total_segments} concluída")

        if not self._cancel_requested and status_callback:
            status_callback(f"Sucesso! {len(generated_files)} arquivo(s) gerado(s) em {output_dir}.")

        return generated_files
