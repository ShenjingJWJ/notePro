from pathlib import Path

from docx import Document
from docx.enum.text import WD_BREAK


def export_word(page_results: list[dict[str, str]], output_path: Path) -> None:
    document = Document()
    document.add_heading("OCR识别结果", level=0)

    if not page_results:
        document.add_paragraph("未发现可导出的OCR结果。")
        document.save(output_path)
        return

    for index, page in enumerate(page_results, start=1):
        document.add_heading(f"第{index}页", level=1)

        content = page["content"].strip() or "未识别到文本内容。"
        for line in content.splitlines() or [content]:
            document.add_paragraph(line)

        if index != len(page_results):
            document.paragraphs[-1].add_run().add_break(WD_BREAK.PAGE)

    document.save(output_path)
