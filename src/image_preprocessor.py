from pathlib import Path

from PIL import Image, ImageEnhance, ImageFilter, ImageOps

from config import (
    ENABLE_IMAGE_PREPROCESSING,
    PREPROCESS_AUTOCONTRAST,
    PREPROCESS_BINARIZE,
    PREPROCESS_CONTRAST_FACTOR,
    PREPROCESS_GRAYSCALE,
    PREPROCESS_MAX_IMAGE_SIDE,
    PREPROCESS_MEDIAN_FILTER_SIZE,
    PREPROCESS_SHARPEN,
    PREPROCESS_THRESHOLD,
)


def preprocess_image(image_path: Path, temp_dir: Path, output_name: str) -> Path:
    """Create a preprocessed OCR-friendly image copy inside the temp directory."""
    if not ENABLE_IMAGE_PREPROCESSING:
        return image_path

    temp_dir.mkdir(parents=True, exist_ok=True)
    output_path = temp_dir / f"{output_name}_preprocessed.png"

    with Image.open(image_path) as image:
        processed = image.convert("RGB")
        processed = _resize_if_needed(processed)

        if PREPROCESS_GRAYSCALE:
            processed = ImageOps.grayscale(processed)

        if PREPROCESS_AUTOCONTRAST:
            processed = ImageOps.autocontrast(processed)

        if PREPROCESS_CONTRAST_FACTOR != 1.0:
            processed = ImageEnhance.Contrast(processed).enhance(
                PREPROCESS_CONTRAST_FACTOR
            )

        if PREPROCESS_MEDIAN_FILTER_SIZE > 1:
            processed = processed.filter(
                ImageFilter.MedianFilter(size=PREPROCESS_MEDIAN_FILTER_SIZE)
            )

        if PREPROCESS_SHARPEN:
            processed = processed.filter(ImageFilter.SHARPEN)

        if PREPROCESS_BINARIZE:
            processed = processed.convert("L")
            processed = processed.point(
                lambda pixel: 255 if pixel > PREPROCESS_THRESHOLD else 0
            )

        processed.save(output_path)

    return output_path


def _resize_if_needed(image: Image.Image) -> Image.Image:
    max_side = max(image.size)
    if max_side <= PREPROCESS_MAX_IMAGE_SIDE:
        return image

    scale = PREPROCESS_MAX_IMAGE_SIDE / max_side
    resized_size = (
        max(1, int(image.size[0] * scale)),
        max(1, int(image.size[1] * scale)),
    )
    return image.resize(resized_size, Image.Resampling.LANCZOS)
