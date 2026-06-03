from pathlib import Path

from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.cidfonts import UnicodeCIDFont
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer


def export_pdf(page_results: list[dict[str, str]], output_path: Path) -> None:
    font_name = _register_chinese_font()

    document = SimpleDocTemplate(str(output_path), pagesize=A4)
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "TitleStyle",
        parent=styles["Title"],
        fontName=font_name,
        fontSize=20,
        leading=26,
        alignment=TA_CENTER,
        spaceAfter=18,
    )
    heading_style = ParagraphStyle(
        "HeadingStyle",
        parent=styles["Heading1"],
        fontName=font_name,
        fontSize=16,
        leading=22,
        alignment=TA_LEFT,
        spaceAfter=12,
    )
    body_style = ParagraphStyle(
        "BodyStyle",
        parent=styles["BodyText"],
        fontName=font_name,
        fontSize=11,
        leading=18,
        alignment=TA_LEFT,
        wordWrap="CJK",
        spaceAfter=6,
    )

    story = [Paragraph("OCR识别结果", title_style), Spacer(1, 12)]

    if not page_results:
        story.append(Paragraph("未发现可导出的OCR结果。", body_style))
        document.build(story)
        return

    for index, page in enumerate(page_results, start=1):
        story.append(Paragraph(f"第{index}页", heading_style))

        content = page["content"].strip() or "未识别到文本内容。"
        for line in content.splitlines() or [content]:
            safe_line = _escape_text(line) if line.strip() else "&nbsp;"
            story.append(Paragraph(safe_line, body_style))

        if index != len(page_results):
            story.append(PageBreak())

    document.build(story)


def _register_chinese_font() -> str:
    for font_path in _candidate_font_paths():
        if font_path.exists():
            try:
                font_name = f"OCRFont_{font_path.stem}"
                pdfmetrics.registerFont(TTFont(font_name, str(font_path)))
                return font_name
            except Exception:  # noqa: BLE001
                continue

    fallback_font = "STSong-Light"
    pdfmetrics.registerFont(UnicodeCIDFont(fallback_font))
    return fallback_font


def _candidate_font_paths() -> list[Path]:
    project_root = Path(__file__).resolve().parent.parent
    windows_fonts = Path("C:/Windows/Fonts")

    return [
        project_root / "fonts" / "msyh.ttc",
        project_root / "fonts" / "msyh.ttf",
        project_root / "fonts" / "simsun.ttc",
        project_root / "fonts" / "simsun.ttf",
        project_root / "fonts" / "simhei.ttf",
        windows_fonts / "msyh.ttc",
        windows_fonts / "msyh.ttf",
        windows_fonts / "simsun.ttc",
        windows_fonts / "simsun.ttf",
        windows_fonts / "simhei.ttf",
        windows_fonts / "simfang.ttf",
        windows_fonts / "Deng.ttf",
        windows_fonts / "Dengb.ttf",
    ]


def _escape_text(text: str) -> str:
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )
