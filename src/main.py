import shutil
from pathlib import Path

from config import (
    EXPORT_RAW_DOCX,
    EXPORT_RAW_PDF,
    INPUT_DIR,
    LOG_FILE,
    LOG_DIR,
    MERGED_TEXT_FILE,
    OUTPUT_DIR,
    PDF_OUTPUT_FILE,
    RAW_MERGED_TEXT_FILE,
    RAW_PDF_OUTPUT_FILE,
    RAW_WORD_OUTPUT_FILE,
    SAVE_PAGE_TEXT_FILES,
    SAVE_RAW_TEXT_OUTPUT,
    TEMP_DIR,
    TEXT_OUTPUT_DIR,
    WORD_OUTPUT_FILE,
)
from file_scanner import is_image_file, is_pdf_file, scan_input_files
from image_preprocessor import preprocess_image
from llm_refiner import LLMRefiner
from logger import create_logger
from ocr_processor import OCRProcessor
from pdf_converter import convert_pdf_to_images
from pdf_exporter import export_pdf
from post_processor import PostProcessor
from word_exporter import export_word


SEPARATOR = "=" * 50


def ensure_directories() -> None:
    INPUT_DIR.mkdir(parents=True, exist_ok=True)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    TEMP_DIR.mkdir(parents=True, exist_ok=True)


def prepare_temp_directory() -> None:
    temp_path = TEMP_DIR.resolve()
    output_path = OUTPUT_DIR.resolve()

    if output_path not in temp_path.parents and temp_path != output_path:
        raise ValueError("Temp directory must stay inside the output directory.")

    if TEMP_DIR.exists():
        shutil.rmtree(TEMP_DIR)

    TEMP_DIR.mkdir(parents=True, exist_ok=True)
    cleanup_stale_outputs()


def cleanup_temp_directory() -> None:
    if TEMP_DIR.exists():
        shutil.rmtree(TEMP_DIR)


def cleanup_stale_outputs() -> None:
    for stale_file in (
        OUTPUT_DIR / "all_text_refined.txt",
        OUTPUT_DIR / "output_refined.docx",
        OUTPUT_DIR / "output_refined.pdf",
        RAW_MERGED_TEXT_FILE,
        RAW_WORD_OUTPUT_FILE,
        RAW_PDF_OUTPUT_FILE,
    ):
        if stale_file.exists():
            stale_file.unlink()

    if not SAVE_PAGE_TEXT_FILES and TEXT_OUTPUT_DIR.exists():
        shutil.rmtree(TEXT_OUTPUT_DIR)


def save_page_text(
    output_name: str,
    content: str,
    *,
    suffix: str = "",
    title: str = "原始OCR结果",
    changes: list[str] | None = None,
) -> Path:
    output_path = TEXT_OUTPUT_DIR / f"{output_name}{suffix}.txt"
    text = content.strip() or "未识别到文本内容。"
    parts = [f"文件名：{output_name}", "", f"{title}：", text]

    if changes:
        parts.extend(["", "修正记录：", *changes])

    output_path.write_text("\n".join(parts) + "\n", encoding="utf-8")
    return output_path


def write_merged_text(
    page_results: list[dict[str, str]],
    output_path: Path,
    content_key: str,
) -> None:
    lines = []

    if not page_results:
        lines.append(SEPARATOR)
        lines.append("无可用OCR结果")
        lines.append(SEPARATOR)
        output_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        return

    for index, page in enumerate(page_results, start=1):
        content = page[content_key].strip() or "未识别到文本内容。"
        lines.extend(
            [
                SEPARATOR,
                f"第{index}页",
                SEPARATOR,
                content,
            ]
        )

    output_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def build_export_pages(
    page_results: list[dict[str, str]],
    content_key: str,
) -> list[dict[str, str]]:
    return [
        {"name": page["name"], "content": page[content_key]}
        for page in page_results
    ]


def build_page_queue(files, logger) -> tuple[list[dict[str, object]], int, int]:
    page_queue: list[dict[str, object]] = []
    image_count = 0
    pdf_count = 0

    for file_path in files:
        if is_image_file(file_path):
            image_count += 1
            page_queue.append(
                {
                    "display_name": file_path.name,
                    "source_path": file_path,
                    "output_name": file_path.stem,
                }
            )
            continue

        if is_pdf_file(file_path):
            pdf_count += 1

            try:
                converted_images = convert_pdf_to_images(file_path, TEMP_DIR)
            except Exception as exc:  # noqa: BLE001
                logger.error(f"PDF转换失败 {file_path.name}: {exc}")
                continue

            for image_path in converted_images:
                page_queue.append(
                    {
                        "display_name": image_path.stem,
                        "source_path": image_path,
                        "output_name": image_path.stem,
                    }
                )

    return page_queue, image_count, pdf_count


def log_summary(logger, image_count: int, pdf_count: int, total_pages: int) -> None:
    summary = "\n".join(
        [
            SEPARATOR,
            "OCR完成",
            "共处理：",
            f"图片：{image_count}张",
            f"PDF：{pdf_count}个",
            f"总页数：{total_pages}页",
            "输出文件：",
            "output/all_text.txt",
            "output/output.docx",
            "output/output.pdf",
            SEPARATOR,
        ]
    )
    logger.info(summary)


def main() -> None:
    ensure_directories()
    logger = create_logger(LOG_FILE)
    files = scan_input_files(INPUT_DIR)

    if not files:
        logger.info("input 目录中未发现可处理的图片或PDF文件。")

    image_count = 0
    pdf_count = 0
    total_pages = 0
    page_results: list[dict[str, str]] = []
    post_processor = PostProcessor()
    llm_refiner = LLMRefiner()

    try:
        prepare_temp_directory()
        page_queue, image_count, pdf_count = build_page_queue(files, logger)
        total_pages = len(page_queue)

        try:
            ocr_processor = OCRProcessor() if page_queue else None
        except Exception as exc:  # noqa: BLE001
            logger.error(f"OCR初始化失败: {exc}")
            write_merged_text(page_results, MERGED_TEXT_FILE, "refined_content")
            if SAVE_RAW_TEXT_OUTPUT:
                write_merged_text(page_results, RAW_MERGED_TEXT_FILE, "content")
            return

        for index, page in enumerate(page_queue, start=1):
            display_name = str(page["display_name"])
            source_path = page["source_path"]
            output_name = str(page["output_name"])

            try:
                prepared_image_path = preprocess_image(
                    source_path,
                    TEMP_DIR,
                    output_name,
                )
                content = ocr_processor.process_image(prepared_image_path)
                refined = post_processor.refine_text(content)
                ai_used = False

                try:
                    ai_refined = llm_refiner.refine_text(
                        refined.refined_text,
                        page_name=output_name,
                    )
                    ai_text = ai_refined.text
                    ai_used = ai_refined.used_ai
                except Exception as exc:  # noqa: BLE001
                    logger.error(f"{display_name} AI优化失败，已回退到本地整理: {exc}")
                    ai_text = refined.refined_text

                final_text = post_processor.format_final_text(ai_text)

                if SAVE_PAGE_TEXT_FILES:
                    TEXT_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
                    save_page_text(
                        output_name,
                        final_text,
                        title="最终输出结果",
                        changes=refined.changes,
                    )

                page_results.append(
                    {
                        "name": output_name,
                        "content": content,
                        "refined_content": final_text,
                    }
                )
                ai_tag = " + AI优化" if ai_used else ""
                logger.info(f"[{index}/{total_pages}] {display_name} OCR完成{ai_tag}")
            except Exception as exc:  # noqa: BLE001
                logger.error(f"[{index}/{total_pages}] {display_name} OCR失败: {exc}")

        write_merged_text(page_results, MERGED_TEXT_FILE, "refined_content")
        if SAVE_RAW_TEXT_OUTPUT:
            write_merged_text(page_results, RAW_MERGED_TEXT_FILE, "content")

        try:
            export_word(
                build_export_pages(page_results, "refined_content"),
                WORD_OUTPUT_FILE,
            )
        except Exception as exc:  # noqa: BLE001
            logger.error(f"Word导出失败: {exc}")

        if EXPORT_RAW_DOCX:
            export_word(
                build_export_pages(page_results, "content"),
                RAW_WORD_OUTPUT_FILE,
            )
        
        try:
            export_pdf(
                build_export_pages(page_results, "refined_content"),
                PDF_OUTPUT_FILE,
            )
        except Exception as exc:  # noqa: BLE001
            logger.error(f"PDF导出失败: {exc}")

        if EXPORT_RAW_PDF:
            export_pdf(
                build_export_pages(page_results, "content"),
                RAW_PDF_OUTPUT_FILE,
            )
    finally:
        cleanup_temp_directory()

    log_summary(logger, image_count, pdf_count, total_pages)


if __name__ == "__main__":
    main()
