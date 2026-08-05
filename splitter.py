"""
Video Splitter Core Engine v0.2.0.
Handles single video cuts and batch queue processing with stream copy (-c copy).
Includes real-time progress callbacks, fault tolerance, and cancellation support.
"""

import os
import subprocess
from typing import Callable, Optional, List, Tuple, Dict, Any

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
        Splits single input_file into output_dir based on mode ("parts" or "duration").
        Returns list of generated file paths.
        """
        self._cancel_requested = False

        ffmpeg_path = get_ffmpeg_path(self.ffmpeg_dir)
        if not ffmpeg_path:
            raise RuntimeError("Executável do FFmpeg não encontrado. Verifique a localização do FFmpeg.")

        if not os.path.exists(input_file):
            raise FileNotFoundError(f"Arquivo de vídeo não existe: {input_file}")

        if not os.path.exists(output_dir):
            os.makedirs(output_dir, exist_ok=True)

        if status_callback:
            status_callback("Analisando duração do vídeo...")

        total_duration = get_video_duration(input_file, self.ffmpeg_dir)
        if total_duration <= 0:
            raise ValueError("Não foi possível determinar uma duração válida para o vídeo.")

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
                raise ValueError("A duração por parte deve ser maior que zero.")
            
            start = 0.0
            while start < total_duration:
                end = min(start + target_duration, total_duration)
                # Avoid tiny trailing segment < 0.5s by extending previous segment
                if (end - start) < 0.5 and len(segments) > 0:
                    prev_start, _ = segments[-1]
                    segments[-1] = (prev_start, end)
                    break
                segments.append((start, end))
                start = end
        else:
            raise ValueError(f"Modo de divisão desconhecido: {mode}")

        total_segments = len(segments)
        if status_callback:
            status_callback(f"Divisão iniciada: {total_segments} parte(s)...")

        file_name, file_ext = os.path.splitext(os.path.basename(input_file))
        generated_files: List[str] = []

        for idx, (start_sec, end_sec) in enumerate(segments, start=1):
            if self._cancel_requested:
                if status_callback:
                    status_callback("Operação cancelada pelo usuário.")
                break

            output_filename = f"{file_name}_parte_{idx:03d}{file_ext}"
            output_filepath = os.path.join(output_dir, output_filename)

            if status_callback:
                status_callback(f"Processando parte {idx}/{total_segments} ({format_seconds_to_ffmpeg_time(start_sec)} - {format_seconds_to_ffmpeg_time(end_sec)})...")

            # FFmpeg command: stream copy without re-encoding
            cmd = [
                ffmpeg_path,
                "-y",  # overwrite existing
                "-ss", str(start_sec),
                "-to", str(end_sec),
                "-i", input_file,
                "-c", "copy",
                "-map", "0",
                "-avoid_negative_ts", "make_zero",
                output_filepath
            ]

            startupinfo = None
            if os.name == 'nt':
                startupinfo = subprocess.STARTUPINFO()
                startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW

            self._current_process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                startupinfo=startupinfo
            )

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

            # Segment level progress
            progress_pct = (idx / total_segments) * 100.0
            if progress_callback:
                progress_callback(progress_pct, f"Parte {idx}/{total_segments} concluída")

        return generated_files

    def split_batch(
        self,
        input_files: List[str],
        output_dir: str,
        mode: str,
        value: float,
        item_status_callback: Optional[Callable[[str, str, str], None]] = None,
        queue_progress_callback: Optional[Callable[[int, int, str], None]] = None,
        segment_progress_callback: Optional[Callable[[float, str], None]] = None
    ) -> Dict[str, Any]:
        """
        Processes a queue of input video files sequentially.
        If a video fails, records the error and continues to next items.
        """
        self._cancel_requested = False
        total_items = len(input_files)
        results: Dict[str, Any] = {"success": [], "errors": []}

        for idx, file_path in enumerate(input_files, start=1):
            if self._cancel_requested:
                break

            if queue_progress_callback:
                queue_progress_callback(idx, total_items, file_path)

            if item_status_callback:
                item_status_callback(file_path, "Processando", "")

            try:
                def seg_cb(pct: float, msg: str):
                    if segment_progress_callback:
                        segment_progress_callback(pct, msg)

                generated = self.split_video(
                    input_file=file_path,
                    output_dir=output_dir,
                    mode=mode,
                    value=value,
                    progress_callback=seg_cb,
                    status_callback=None
                )

                if self._cancel_requested:
                    if item_status_callback:
                        item_status_callback(file_path, "Cancelado", "")
                    break

                results["success"].append((file_path, generated))
                if item_status_callback:
                    item_status_callback(file_path, "Concluído", f"{len(generated)} partes geradas")

            except Exception as e:
                err_details = str(e)
                results["errors"].append((file_path, err_details))
                if item_status_callback:
                    item_status_callback(file_path, "Erro", err_details)

        return results
