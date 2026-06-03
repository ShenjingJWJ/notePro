from __future__ import annotations

from dataclasses import dataclass

import requests

from config import (
    AI_API_BASE_URL,
    AI_API_KEY,
    AI_MAX_INPUT_CHARS,
    AI_MODEL,
    AI_REQUEST_TIMEOUT,
    AI_TEMPERATURE,
    ENABLE_AI_REFINEMENT,
)


SYSTEM_PROMPT = """You are an OCR correction assistant.
Your job is to improve OCR text quality without inventing unsupported content.

Rules:
1. Correct obvious OCR mistakes.
2. Preserve the original meaning and language.
3. If the text is clearly a vocabulary list, normalize it into clean vocabulary entries.
4. Each vocabulary entry should be written on a single line whenever possible.
5. Prefer the format: word part-of-speech definition.
6. Do not split a single vocabulary entry across multiple lines unless absolutely necessary.
7. Keep the original meaning and language.
5. Do not add explanations, notes, markdown, or commentary.
8. Output only the corrected text.
"""


@dataclass
class AIRefinementResult:
    text: str
    used_ai: bool


class LLMRefiner:
    """Refine OCR output through an OpenAI-compatible chat completions API."""

    def __init__(self) -> None:
        self.enabled = ENABLE_AI_REFINEMENT

    def refine_text(self, text: str, *, page_name: str = "") -> AIRefinementResult:
        if not self.enabled:
            return AIRefinementResult(text=text, used_ai=False)

        if not AI_API_KEY.strip():
            raise ValueError("ENABLE_AI_REFINEMENT 已开启，但 AI_API_KEY 为空。")

        source_text = text.strip()
        if not source_text:
            return AIRefinementResult(text=text, used_ai=False)

        payload = {
            "model": AI_MODEL,
            "temperature": AI_TEMPERATURE,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {
                    "role": "user",
                    "content": self._build_user_prompt(source_text, page_name),
                },
            ],
        }

        response = requests.post(
            f"{AI_API_BASE_URL.rstrip('/')}/chat/completions",
            headers={
                "Authorization": f"Bearer {AI_API_KEY}",
                "Content-Type": "application/json",
            },
            json=payload,
            timeout=AI_REQUEST_TIMEOUT,
        )
        response.raise_for_status()

        data = response.json()
        choices = data.get("choices", [])
        if not choices:
            raise ValueError("AI 接口返回中没有 choices。")

        message = choices[0].get("message", {})
        content = message.get("content", "")
        if not isinstance(content, str) or not content.strip():
            raise ValueError("AI 接口返回内容为空。")

        return AIRefinementResult(text=content.strip(), used_ai=True)

    @staticmethod
    def _build_user_prompt(text: str, page_name: str) -> str:
        clipped_text = text[:AI_MAX_INPUT_CHARS]
        page_prefix = f"Page: {page_name}\n" if page_name else ""
        return (
            f"{page_prefix}"
            "Please correct and clean the following OCR text.\n"
            "Output only the final corrected text.\n\n"
            f"{clipped_text}"
        )
