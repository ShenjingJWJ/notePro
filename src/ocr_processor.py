import os
from pathlib import Path
from typing import Any

from config import (
    OCR_DEVICE,
    PADDLE_ENV_HOME,
    PADDLEX_CACHE_DIR,
    TEXTLINE_ORIENTATION_MODEL_NAME,
    TEXTLINE_ORIENTATION_MODEL_DIR,
    TEXT_DETECTION_MODEL_NAME,
    TEXT_DETECTION_MODEL_DIR,
    TEXT_RECOGNITION_MODEL_NAME,
    TEXT_RECOGNITION_MODEL_DIR,
    USE_DOC_ORIENTATION_CLASSIFY,
    USE_DOC_UNWARPING,
    USE_TEXTLINE_ORIENTATION,
)

os.environ["HOME"] = str(PADDLE_ENV_HOME)
os.environ["USERPROFILE"] = str(PADDLE_ENV_HOME)
os.environ["XDG_CACHE_HOME"] = str(PADDLE_ENV_HOME / ".cache")
os.environ["PADDLE_HOME"] = str(PADDLE_ENV_HOME / ".cache" / "paddle")
os.environ["PADDLE_PDX_CACHE_HOME"] = str(PADDLEX_CACHE_DIR)
PADDLE_ENV_HOME.mkdir(parents=True, exist_ok=True)
(PADDLE_ENV_HOME / ".cache").mkdir(parents=True, exist_ok=True)
PADDLEX_CACHE_DIR.mkdir(parents=True, exist_ok=True)

from paddleocr import PaddleOCR


class OCRProcessor:
    """Initialize PaddleOCR once and reuse it for all pages."""

    def __init__(self) -> None:
        self._validate_model_dir(TEXT_DETECTION_MODEL_DIR, "文本检测模型")
        self._validate_model_dir(TEXT_RECOGNITION_MODEL_DIR, "文本识别模型")

        use_textline_orientation = USE_TEXTLINE_ORIENTATION
        if use_textline_orientation:
            self._validate_model_dir(
                TEXTLINE_ORIENTATION_MODEL_DIR,
                "文本行方向分类模型",
            )

        ocr_kwargs: dict[str, Any] = {
            "device": OCR_DEVICE,
            "enable_mkldnn": False,
            "text_detection_model_name": TEXT_DETECTION_MODEL_NAME,
            "text_detection_model_dir": str(TEXT_DETECTION_MODEL_DIR),
            "text_recognition_model_name": TEXT_RECOGNITION_MODEL_NAME,
            "text_recognition_model_dir": str(TEXT_RECOGNITION_MODEL_DIR),
            "use_doc_orientation_classify": USE_DOC_ORIENTATION_CLASSIFY,
            "use_doc_unwarping": USE_DOC_UNWARPING,
            "use_textline_orientation": use_textline_orientation,
        }

        if use_textline_orientation:
            ocr_kwargs["textline_orientation_model_name"] = (
                TEXTLINE_ORIENTATION_MODEL_NAME
            )
            ocr_kwargs["textline_orientation_model_dir"] = str(
                TEXTLINE_ORIENTATION_MODEL_DIR
            )

        self._ocr = PaddleOCR(**ocr_kwargs)
        self._use_textline_orientation = use_textline_orientation

    def process_image(self, image_path: Path) -> str:
        result = self._ocr.predict(
            str(image_path),
            use_doc_orientation_classify=False,
            use_doc_unwarping=False,
            use_textline_orientation=self._use_textline_orientation,
        )
        lines = self._extract_lines(result)
        return "\n".join(lines).strip()

    @staticmethod
    def _extract_lines(result: Any) -> list[str]:
        if not result:
            return []

        lines: list[str] = []

        for page_result in result:
            if isinstance(page_result, dict):
                rec_texts = page_result.get("rec_texts", [])
                lines.extend(
                    text.strip()
                    for text in rec_texts
                    if isinstance(text, str) and text.strip()
                )
                continue

            if isinstance(page_result, list):
                for line_result in page_result:
                    if not isinstance(line_result, list) or len(line_result) < 2:
                        continue

                    text_info = line_result[1]
                    if not isinstance(text_info, (list, tuple)) or not text_info:
                        continue

                    text = text_info[0]
                    if isinstance(text, str) and text.strip():
                        lines.append(text.strip())

        return lines

    @staticmethod
    def _validate_model_dir(model_dir: Path, model_name: str) -> None:
        if not model_dir.exists():
            raise FileNotFoundError(f"{model_name}目录不存在: {model_dir}")

        if not any((model_dir / file_name).exists() for file_name in _MODEL_FILES):
            raise FileNotFoundError(
                f"{model_name}目录缺少推理模型文件: {model_dir}"
            )


_MODEL_FILES = ("inference.json", "inference.pdmodel")
