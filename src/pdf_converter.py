from pathlib import Path

from pdf2image import convert_from_path

from config import PDF_DPI


def convert_pdf_to_images(pdf_path: Path, temp_dir: Path) -> list[Path]:
    """Convert a PDF into JPG images stored in the temp directory."""
    temp_dir.mkdir(parents=True, exist_ok=True)

    images = convert_from_path(str(pdf_path), dpi=PDF_DPI)
    output_paths: list[Path] = []

    for index, image in enumerate(images, start=1):
        output_name = f"{pdf_path.stem}_page_{index:03d}.jpg"
        output_path = temp_dir / output_name
        image.save(output_path, "JPEG")
        output_paths.append(output_path)

    return output_paths
