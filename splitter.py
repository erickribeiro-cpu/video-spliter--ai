"""
Video Splitter Core Engine v0.3.0.
Handles single video cuts, batch queue processing with stream copy (-c copy),
and exporting clip subtitle files (.srt).
Includes real-time progress callbacks, fault tolerance, and cancellation support.
"""

import os
import re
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

            output_filename = f"{file_name}_parte_{idx}{file_ext}"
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
        queue_progress_callback: Optional[Callable[[float, str], None]] = None,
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

            if item_status_callback:
                item_status_callback(file_path, "Processando", "")

            # Initial queue progress for starting this file
            file_base_pct = ((idx - 1) / total_items) * 100.0
            if queue_progress_callback:
                queue_progress_callback(file_base_pct, f"Iniciando vídeo {idx}/{total_items}: {os.path.basename(file_path)}")

            try:
                def seg_cb(pct: float, msg: str):
                    if segment_progress_callback:
                        segment_progress_callback(pct, msg)
                    # Compute smooth real-time progress across the entire batch
                    overall_pct = ((idx - 1) + (pct / 100.0)) / total_items * 100.0
                    if queue_progress_callback:
                        queue_progress_callback(
                            overall_pct,
                            f"Processando vídeo {idx}/{total_items} ({pct:.0f}%): {os.path.basename(file_path)}"
                        )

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

    def export_custom_clips(
        self,
        input_file: str,
        output_dir: str,
        clips: List[Dict[str, Any]],
        progress_callback: Optional[Callable[[float, str], None]] = None,
        status_callback: Optional[Callable[[str], None]] = None
    ) -> List[str]:
        """
        Exports specific AI clip intervals using FFmpeg stream copy (-c copy).
        clips is a list of dicts: [{"start_sec": float, "end_sec": float, "id": str, ...}]
        """
        self._cancel_requested = False
        ffmpeg_path = get_ffmpeg_path(self.ffmpeg_dir)
        if not ffmpeg_path:
            raise RuntimeError("Executável do FFmpeg não encontrado.")

        if not os.path.exists(output_dir):
            os.makedirs(output_dir, exist_ok=True)

        file_name, file_ext = os.path.splitext(os.path.basename(input_file))
        exported_files: List[str] = []
        total = len(clips)

        for idx, clip in enumerate(clips, start=1):
            if self._cancel_requested:
                break

            start_sec = float(clip["start_sec"])
            end_sec = float(clip["end_sec"])
            output_filename = f"{file_name}_trecho_IA_{idx}{file_ext}"
            output_filepath = os.path.join(output_dir, output_filename)

            if status_callback:
                status_callback(f"Exportando trecho IA {idx}/{total}...")

            cmd = [
                ffmpeg_path,
                "-y",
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
                raise RuntimeError(f"Erro ao exportar trecho IA {idx}:\n{stderr_output}")

            exported_files.append(output_filepath)

            pct = (idx / total) * 100.0
            if progress_callback:
                progress_callback(pct, f"Trecho {idx}/{total} exportado")

        return exported_files

    def generate_interview_clips(
        self,
        input_file: str,
        output_dir: str,
        clips: List[Dict[str, Any]],
        progress_callback: Optional[Callable[[float, str], None]] = None,
        status_callback: Optional[Callable[[str], None]] = None
    ) -> List[str]:
        """
        Generates interview / podcast Q&A clips using FFmpeg stream copy (-c copy).
        Preserves complete Question + Answer blocks (min 45s, max 180s, <5s silence gaps).
        """
        return self.export_custom_clips(
            input_file=input_file,
            output_dir=output_dir,
            clips=clips,
            progress_callback=progress_callback,
            status_callback=status_callback
        )

    def export_clip_srt(
        self,
        input_file: str,
        output_dir: str,
        clips: List[Dict[str, Any]],
        progress_callback: Optional[Callable[[float, str], None]] = None,
        status_callback: Optional[Callable[[str], None]] = None
    ) -> List[str]:
        """
        Exports .srt subtitle files for given AI clips in output_dir.
        Each .srt file is saved with the exact same base name as the exported clip (e.g. video_trecho_IA_1.srt).
        Subtitles match the precise format:
        1
        00:00:00,000 --> 00:00:05,200
        Texto da fala...
        """
        self._cancel_requested = False
        if not os.path.exists(output_dir):
            os.makedirs(output_dir, exist_ok=True)

        file_name, _ = os.path.splitext(os.path.basename(input_file))
        srt_files: List[str] = []
        total = len(clips)

        for idx, clip in enumerate(clips, start=1):
            if self._cancel_requested:
                break

            output_filename = f"{file_name}_trecho_IA_{idx}.srt"
            output_filepath = os.path.join(output_dir, output_filename)

            if status_callback:
                status_callback(f"Exportando legenda SRT {idx}/{total}...")

            full_text = str(clip.get("text", "")).strip()
            dur = float(clip.get("duration_sec", clip.get("end_sec", 0.0) - clip.get("start_sec", 0.0)))
            if dur <= 0:
                dur = max(1.0, float(clip.get("end_sec", 0.0)) - float(clip.get("start_sec", 0.0)))

            # Split text by sentence boundaries (. ! ?) to create formatted SRT entries
            raw_sentences = [s.strip() for s in re.split(r'(?<=[.!?])\s+', full_text) if s.strip()]
            if not raw_sentences:
                raw_sentences = [full_text]

            total_chars = sum(len(s) for s in raw_sentences) or 1
            current_time = 0.0

            srt_content_blocks = []
            for s_idx, sentence in enumerate(raw_sentences, start=1):
                sentence_dur = (len(sentence) / total_chars) * dur
                start_srt = self._format_seconds_to_srt_time(current_time)
                current_time += sentence_dur
                end_srt = self._format_seconds_to_srt_time(current_time)

                srt_content_blocks.append(f"{s_idx}\n{start_srt} --> {end_srt}\n{sentence}\n")

            srt_text = "\n".join(srt_content_blocks)
            with open(output_filepath, "w", encoding="utf-8") as f:
                f.write(srt_text)

            srt_files.append(output_filepath)

            pct = (idx / total) * 100.0
            if progress_callback:
                progress_callback(pct, f"Legenda SRT {idx}/{total} gerada")

        return srt_files

    @staticmethod
    def _format_seconds_to_srt_time(seconds: float) -> str:
        """Converts float seconds to SRT time format: HH:MM:SS,mmm"""
        hours = int(seconds // 3600)
        remainder = seconds % 3600
        minutes = int(remainder // 60)
        secs = remainder % 60
        milliseconds = int((secs - int(secs)) * 1000)
        return f"{hours:02d}:{minutes:02d}:{int(secs):02d},{milliseconds:03d}"
