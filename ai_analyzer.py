"""
AI Video Analyzer Engine v0.4.0.
Supports Ollama / LLM API integration & dynamic rule-based NLP parsing.
Stores LAST_AI_PROMPT and LAST_RAW_RESPONSE for full transparency and debugging.
"""

import re
import json
import urllib.request
import urllib.error
from typing import List, Dict, Any, Optional, Tuple

from ffmpeg_utils import format_seconds_to_ffmpeg_time

# Global inspection variables to store exact prompt & raw response
LAST_AI_PROMPT: str = ""
LAST_RAW_RESPONSE: str = ""


def get_last_ai_prompt() -> str:
    """Returns the exact prompt string sent to the AI model."""
    return LAST_AI_PROMPT


def get_last_raw_response() -> str:
    """Returns the raw unparsed response received from the AI model."""
    return LAST_RAW_RESPONSE


def analyze_transcript(
    segments: List[Dict[str, Any]],
    mode: str,
    keywords_query: str = "",
    max_clips: int = 8,
    ollama_url: str = "http://localhost:11434/api/generate",
    ollama_model: str = "llama3"
) -> List[Dict[str, Any]]:
    """
    Analyzes timestamped transcript segments and returns ranked AI clip recommendations.
    Uses local Ollama LLM if reachable, or dynamic NLP engine with full prompt/response logging.
    """
    global LAST_AI_PROMPT, LAST_RAW_RESPONSE

    if not segments:
        LAST_AI_PROMPT = "Transcrição vazia."
        LAST_RAW_RESPONSE = "[]"
        return []

    # 1. Build the exact structured prompt
    prompt = _build_ai_prompt(segments, mode, keywords_query)
    LAST_AI_PROMPT = prompt

    # 2. Try calling Ollama LLM API first
    raw_response = _try_call_ollama(ollama_url, ollama_model, prompt)

    if raw_response:
        LAST_RAW_RESPONSE = raw_response
        parsed_clips = _parse_llm_json_response(raw_response)
        if parsed_clips:
            return _format_clips_output(parsed_clips, max_clips)

    # 3. Fallback: Dynamic NLP Engine (generates dynamic JSON response)
    raw_response, parsed_clips = _dynamic_nlp_analysis(segments, mode, keywords_query)
    LAST_RAW_RESPONSE = raw_response

    return _format_clips_output(parsed_clips, max_clips)


def _build_ai_prompt(segments: List[Dict[str, Any]], mode: str, keywords_query: str) -> str:
    """Constructs the exact prompt sent to the LLM / analyzer model."""
    mode_descriptions = {
        "viral_shorts": "Trechos Virais otimizados para redes sociais (Shorts / Reels / TikTok) com alta retenção e frases marcantes (15s a 60s).",
        "interview": "Entrevistas & Podcasts: Pares completos de Pergunta do entrevistador e Resposta integral do entrevistado.",
        "highlights": "Melhores Momentos e momentos mais emocionantes / importantes do vídeo.",
        "impactful": "Falas Impactantes, declarações fortes e citações marcantes.",
        "educational": "Conteúdo Educativo, explicações técnicas e tutoriais valiosos.",
        "summary": "Resumo Automático com trechos mais representativos cobrindo início, meio e fim.",
        "keywords": f"Trechos que mencionam as palavras-chave específicas: '{keywords_query}'."
    }

    goal_desc = mode_descriptions.get(mode, "Melhores momentos do vídeo.")

    formatted_transcript = []
    for s in segments:
        formatted_transcript.append(f"[{s['start']:.1f}s - {s['end']:.1f}s]: {s['text']}")

    # Process full transcript (up to 300 segments for prompt display to cover long videos)
    transcript_text = "\n".join(formatted_transcript[:300])

    prompt = f"""Você é um editor de vídeo especialista em análise de conteúdo, entrevistas e corte de clipes.

OBJETIVO DA ANÁLISE: {goal_desc}

TRANSCRIÇÃO DO VÍDEO COM MARCAS DE TEMPO:
---
{transcript_text}
---

INSTRUÇÕES DE SAÍDA:
Identifique os melhores trechos relevantes mantendo a frase e o contexto completos (sem cortar no meio de perguntas ou respostas). Retorne APENAS um array JSON válido contendo os objetos:
[
  {{
    "start": 10.5,
    "end": 35.0,
    "reason": "Explicação detalhada e dinâmica do motivo da escolha citando o assunto",
    "confidence": 87,
    "text": "texto do trecho"
  }}
]
"""
    return prompt


def _try_call_ollama(url: str, model: str, prompt: str) -> Optional[str]:
    """Attempts HTTP POST to local Ollama server if running."""
    try:
        data = json.dumps({
            "model": model,
            "prompt": prompt,
            "stream": False,
            "options": {"temperature": 0.3}
        }).encode("utf-8")

        req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=3) as resp:
            if resp.status == 200:
                body = json.loads(resp.read().decode("utf-8"))
                return body.get("response", "")
    except Exception:
        pass  # Ollama not running or timeout
    return None


def _parse_llm_json_response(raw_text: str) -> List[Dict[str, Any]]:
    """Parses JSON array out of LLM text response."""
    try:
        match = re.search(r"\[\s*\{.*\}\s*\]", raw_text, re.DOTALL)
        if match:
            json_str = match.group(0)
            data = json.loads(json_str)
            if isinstance(data, list):
                return data
    except Exception:
        pass
    return []


def _dynamic_nlp_analysis(
    segments: List[Dict[str, Any]],
    mode: str,
    keywords_query: str
) -> Tuple[str, List[Dict[str, Any]]]:
    """
    Advanced Dynamic NLP analyzer.
    1. Supports long videos by analyzing the entire timeline.
    2. Preserves full speech context without mid-sentence cuts.
    3. Interview / Q&A mode pairs interviewer question with complete interviewee response.
    4. Evaluates contextual completeness and ranks clips by confidence score.
    """
    raw_items = []
    parsed_clips = []

    viral_triggers = ["incrível", "segredo", "atenção", "olha só", "dica", "como", "por que", "nunca", "resultado", "verdade"]
    edu_triggers = ["como", "passo", "exemplo", "explicar", "conceito", "funciona", "primeiro", "aprender"]
    quote_triggers = ["conclusão", "resultado", "verdade", "decisão", "fato", "fundamental", "importante"]
    question_starters = ["como", "por que", "qual", "quais", "você", "o que", "quanto", "quem", "onde", "quando"]

    query_terms = [t.strip().lower() for t in keywords_query.split(",") if t.strip()]

    i = 0
    total = len(segments)

    while i < total:
        seg = segments[i]
        start_sec = float(seg["start"])
        cur_end = float(seg["end"])
        text_parts = [str(seg["text"]).strip()]

        # Target dynamic clip duration depending on mode
        max_clip_duration = 180.0 if mode == "interview" else (60.0 if mode == "viral_shorts" else 75.0)

        j = i + 1
        is_question = any(str(seg["text"]).strip().lower().startswith(q) for q in question_starters) or "?" in str(seg["text"])

        # Group segments until complete sentence / thought is formed or max duration reached
        while j < total:
            next_seg = segments[j]
            next_start = float(next_seg["start"])
            next_end = float(next_seg["end"])
            next_text = str(next_seg["text"]).strip()

            dur = next_end - start_sec

            # In interview mode: group full question + answer block until next question or long pause
            if mode == "interview":
                next_is_q = any(next_text.lower().startswith(q) for q in question_starters) or "?" in next_text

                # Stop as soon as the next segment starts a NEW question — one Q&A per clip
                if next_is_q:
                    break
                # Stop if long pause (> 5.0s gap) between speaker turns and block already has content (>= 8.0s)
                if (next_start - cur_end) > 5.0 and dur >= 8.0:
                    break
                # Stop if max block limit reached (180.0s) — safety net for very long answers
                if dur >= max_clip_duration:
                    break

                text_parts.append(next_text)
                cur_end = next_end
                j += 1
                continue

            # Standard context grouping for other modes
            if dur > max_clip_duration:
                break

            text_parts.append(next_text)
            cur_end = next_end
            j += 1

            if next_text.endswith((".", "!", "?")) and dur >= 15.0:
                break

        full_text = " ".join(text_parts)
        lowered = full_text.lower()
        dur = cur_end - start_sec

        # --- RANKING / SCORE ALGORITHM ---
        base_confidence = 75
        reason = ""
        include_clip = False

        # 1. Context Completeness Bonus (+10 if ends with punctuation)
        if full_text.endswith((".", "!", "?")):
            base_confidence += 10

        if mode == "interview":
            if is_question or "?" in full_text:
                include_clip = True
                reason = f"🎙️ Entrevista / Q&A Completo: Pergunta + Resposta integral ({dur:.1f}s)"

                # Base score for a valid Q&A block
                base_confidence = 65

                # Bonus for substantial answer duration (rewards richer responses)
                if dur >= 30.0:
                    base_confidence += 20
                elif dur >= 15.0:
                    base_confidence += 12
                elif dur >= 8.0:
                    base_confidence += 5
                else:
                    # Very short answer — likely low-value clip ("sim", "não", etc.)
                    base_confidence -= 10

                # Bonus for answer word count (proxy for content richness)
                word_count = len(full_text.split())
                if word_count >= 40:
                    base_confidence += 10
                elif word_count < 10:
                    base_confidence -= 8

                # Penalty if it doesn't end on a complete sentence (may have been cut mid-thought)
                if not full_text.endswith((".", "!", "?")):
                    base_confidence -= 5

            elif dur >= 15.0:
                include_clip = True
                reason = f"🎙️ Declaração Completa do Entrevistado ({dur:.1f}s)"
                base_confidence = 60
                if dur >= 30.0:
                    base_confidence += 10

        elif mode == "keywords" and query_terms:
            matched = [t for t in query_terms if t in lowered]
            if matched:
                include_clip = True
                terms_str = ", ".join(matched)
                reason = f"🔍 Palavra-chave localizada: '{terms_str}'"
                base_confidence += 15 + len(matched) * 3

        elif mode == "viral_shorts":
            matches = [w for w in viral_triggers if w in lowered]
            if matches or "?" in full_text or "!" in full_text or (15 <= dur <= 55):
                include_clip = True
                kw_hint = f" (Destaca '{matches[0]}')" if matches else ""
                reason = f"📱 Trecho Viral para Shorts/Reels{kw_hint} - {dur:.1f}s"
                base_confidence += 8 + len(matches) * 4

        elif mode == "impactful":
            matches = [w for w in quote_triggers if w in lowered]
            if matches or "!" in full_text or len(full_text) > 40:
                include_clip = True
                kw_hint = f" sobre '{matches[0]}'" if matches else ""
                reason = f"⚡ Fala Impactante{kw_hint} - Afirmação relevante ({dur:.1f}s)"
                base_confidence += 10 + len(matches) * 4

        elif mode == "educational":
            matches = [w for w in edu_triggers if w in lowered]
            if matches or "exemplo" in lowered or "como" in lowered:
                include_clip = True
                kw_hint = f" foco em '{matches[0]}'" if matches else ""
                reason = f"🎓 Conteúdo Educativo{kw_hint} - Explicação didática ({dur:.1f}s)"
                base_confidence += 9 + len(matches) * 3

        elif mode == "summary":
            if i == 0 or i == total // 2 or i >= total - 2:
                include_clip = True
                pos_label = "Inicial" if i == 0 else ("Central" if i == total // 2 else "Conclusão")
                reason = f"📝 Resumo Geral - Bloco {pos_label} ({dur:.1f}s)"
                base_confidence += 12

        else:  # Highlights default
            include_clip = True
            first_words = " ".join(full_text.split()[:4])
            reason = f"🌟 Highlight: \"{first_words}...\" ({dur:.1f}s)"
            base_confidence += 8

        # Cap confidence score between 65% and 99%
        final_confidence = min(99, max(65, base_confidence))

        if include_clip and dur >= 4.0:
            item_dict = {
                "start": start_sec,
                "end": cur_end,
                "reason": reason,
                "confidence": final_confidence,
                "text": full_text
            }
            raw_items.append(item_dict)
            parsed_clips.append(item_dict)

        # Advance i to j to avoid fragmenting internal parts of the same block
        i = j

    # Format raw response string as JSON representation
    raw_response_json = json.dumps(raw_items, indent=2, ensure_ascii=False)
    return raw_response_json, parsed_clips


def _format_clips_output(clips: List[Dict[str, Any]], max_clips: int) -> List[Dict[str, Any]]:
    """Sorts and formats raw clip dicts into UI-consumed structure."""
    # 1. Rank by confidence to pick top relevant clips
    clips.sort(key=lambda c: c.get("confidence", 80), reverse=True)
    clips = clips[:max_clips]

    # 2. Re-sort selected clips chronologically by start timestamp to preserve timeline order
    clips.sort(key=lambda c: float(c.get("start", 0.0)))

    results: List[Dict[str, Any]] = []
    for idx, c in enumerate(clips, start=1):
        start_sec = float(c.get("start", 0.0))
        end_sec = float(c.get("end", 0.0))
        dur = end_sec - start_sec

        results.append({
            "id": f"clip_{idx}",
            "selected": True,
            "start_sec": start_sec,
            "end_sec": end_sec,
            "start_time": format_seconds_to_ffmpeg_time(start_sec),
            "end_time": format_seconds_to_ffmpeg_time(end_sec),
            "duration_sec": dur,
            "duration_str": f"{dur:.1f}s",
            "reason": c.get("reason", f"Trecho RELEVANTE {idx}"),
            "confidence": int(c.get("confidence", 85)),
            "text": str(c.get("text", "")).strip()
        })

    return results
