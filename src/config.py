import os
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parent.parent


def load_env_file(env_file: Path) -> None:
    """Load simple KEY=VALUE pairs from a local .env file."""
    if not env_file.exists():
        return

    for raw_line in env_file.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue

        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")

        if key:
            os.environ.setdefault(key, value)


load_env_file(PROJECT_ROOT / ".env")

INPUT_DIR = PROJECT_ROOT / "input"
OUTPUT_DIR = PROJECT_ROOT / "output"
LOG_DIR = PROJECT_ROOT / "logs"
TEMP_DIR = OUTPUT_DIR / "temp"
TEXT_OUTPUT_DIR = OUTPUT_DIR / "text"
PADDLEX_CACHE_DIR = PROJECT_ROOT / ".paddlex"
PADDLE_ENV_HOME = PROJECT_ROOT / ".paddle_home"
ASSETS_DIR = PROJECT_ROOT / "assets"
OCR_CORRECTIONS_FILE = ASSETS_DIR / "ocr_corrections.json"
ENGLISH_WORDS_FILE = ASSETS_DIR / "english_words.txt"
DOMAIN_WORDS_FILE = ASSETS_DIR / "exam_words.txt"

OCR_LANGUAGE = "ch"
OCR_VERSION = "PP-OCRv5"
OCR_DEVICE = "cpu"

ENABLE_AI_REFINEMENT = True
AI_API_BASE_URL = "https://api.deepseek.com"
AI_API_KEY = os.getenv("AI_API_KEY", "")
AI_MODEL = "deepseek-v4-flash"
AI_REQUEST_TIMEOUT = 120
AI_TEMPERATURE = 0.2
AI_MAX_INPUT_CHARS = 12000

USE_DOC_ORIENTATION_CLASSIFY = False
USE_DOC_UNWARPING = False
USE_TEXTLINE_ORIENTATION = True

ENABLE_IMAGE_PREPROCESSING = False
PREPROCESS_GRAYSCALE = True
PREPROCESS_AUTOCONTRAST = True
PREPROCESS_CONTRAST_FACTOR = 1.12
PREPROCESS_SHARPEN = False
PREPROCESS_MEDIAN_FILTER_SIZE = 1
PREPROCESS_BINARIZE = False
PREPROCESS_THRESHOLD = 175
PREPROCESS_MAX_IMAGE_SIDE = 2400

TEXT_DETECTION_MODEL_NAME = "PP-OCRv5_mobile_det"
TEXT_RECOGNITION_MODEL_NAME = "PP-OCRv5_mobile_rec"
TEXTLINE_ORIENTATION_MODEL_NAME = "PP-LCNet_x1_0_textline_ori"

# Local PaddleOCR 3.6.0 inference model directories.
TEXT_DETECTION_MODEL_DIR = PROJECT_ROOT / "models" / "text_detection"
TEXT_RECOGNITION_MODEL_DIR = PROJECT_ROOT / "models" / "text_recognition"
TEXTLINE_ORIENTATION_MODEL_DIR = PROJECT_ROOT / "models" / "textline_orientation"

PDF_DPI = 200
LOG_FILE = LOG_DIR / "run.log"
MERGED_TEXT_FILE = OUTPUT_DIR / "all_text.txt"
WORD_OUTPUT_FILE = OUTPUT_DIR / "output.docx"
PDF_OUTPUT_FILE = OUTPUT_DIR / "output.pdf"
RAW_MERGED_TEXT_FILE = OUTPUT_DIR / "all_text_raw.txt"
RAW_WORD_OUTPUT_FILE = OUTPUT_DIR / "output_raw.docx"
RAW_PDF_OUTPUT_FILE = OUTPUT_DIR / "output_raw.pdf"

SAVE_PAGE_TEXT_FILES = False
SAVE_RAW_TEXT_OUTPUT = False
EXPORT_RAW_DOCX = False
EXPORT_RAW_PDF = False
