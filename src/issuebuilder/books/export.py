"""Build a single consistently sized PDF from book matter and chapters."""
from __future__ import annotations

import re
import subprocess
from pathlib import Path
from xml.sax.saxutils import escape

import pikepdf
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import BaseDocTemplate, Frame, PageBreak, PageTemplate, Paragraph, Spacer, Table, TableStyle

from ..cover.logo import add_logo
from ..pdfops.bookmarks import update_metadata_file
from ..pdfops.merge import concatenate
from ..pdfops.pages import fit_to_content_box, fit_to_size, mm as points_mm
from ..pdfops.stamp import SANS, SERIF, register_fonts
from ..tools import libreoffice
from .layout import trim_size_mm
from .models import Book
from .storage import BookFolder


def _safe(text: str) -> str:
    return escape(text or "").replace("\n", "<br/>")


_font_cache: dict[tuple[str, str], str] = {}


def _font(family: str, style: str = "Regular") -> str:
    """Resolve the selected family for ReportLab, falling back to bundled fonts."""
    register_fonts()
    family = family.strip() or "Liberation Serif"
    key = (family.casefold(), style.casefold())
    if key in _font_cache:
        return _font_cache[key]
    fallback = SANS if "sans" in family.casefold() else SERIF
    resolved = fallback
    try:
        result = subprocess.run(["fc-match", "-f", "%{file}", f"{family}:style={style}"],
                                capture_output=True, text=True, timeout=3, check=False)
        path = Path(result.stdout.strip())
        if result.returncode == 0 and path.is_file() and path.suffix.lower() == ".ttf":
            name = "JIB-Book-" + re.sub(r"\W+", "-", family + "-" + style).strip("-")
            if name not in pdfmetrics.getRegisteredFontNames():
                pdfmetrics.registerFont(TTFont(name, str(path)))
            resolved = name
    except (OSError, subprocess.SubprocessError):
        pass
    except Exception:
        # A system font may be an unsupported outline format despite its suffix.
        pass
    pdfmetrics.registerFontFamily(resolved, normal=resolved, bold=resolved,
                                  italic=resolved, boldItalic=resolved)
    _font_cache[key] = resolved
    return resolved


def _styles(book: Book):
    base = getSampleStyleSheet()
    body_font = _font(book.body_font)
    heading_font = _font(book.heading_font)
    return {
        "title": ParagraphStyle("BookTitle", parent=base["Title"], fontName=heading_font,
                                fontSize=book.title_font_size, leading=book.title_font_size * 1.28,
                                alignment=TA_CENTER, spaceAfter=12),
        "subtitle": ParagraphStyle("BookSubtitle", parent=base["Normal"], fontName=body_font,
                                    fontSize=book.body_font_size + 2, leading=book.line_spacing_pt + 4,
                                    alignment=TA_CENTER, spaceAfter=20),
        "heading": ParagraphStyle("BookHeading", parent=base["Heading1"], fontName=heading_font,
                                   fontSize=book.heading_font_size, leading=book.heading_font_size * 1.25,
                                   alignment=TA_CENTER, spaceAfter=16),
        "body": ParagraphStyle("BookMatter", parent=base["BodyText"], fontName=body_font,
                                fontSize=book.body_font_size, leading=book.line_spacing_pt,
                                alignment=TA_JUSTIFY, spaceAfter=8),
        "small": ParagraphStyle("BookSmall", parent=base["BodyText"], fontName=body_font,
                                 fontSize=max(8, book.body_font_size - 2),
                                 leading=max(10, book.line_spacing_pt - 2), alignment=TA_LEFT),
    }


def _matter_pdf(folder: BookFolder, book: Book) -> Path:
    width_mm, height_mm = trim_size_mm(book.trim_size)
    size = (width_mm * mm, height_mm * mm)
    path = folder.work / "book_front_back_matter.pdf"
    styles = _styles(book)
    story = [Spacer(1, 45 * mm), Paragraph(_safe(book.title), styles["title"])]
    if book.subtitle:
        story.append(Paragraph(_safe(book.subtitle), styles["subtitle"]))
    editors = [c.name for c in book.contributors if c.role.lower() == "editor"]
    authors = [c.name for c in book.contributors if c.role.lower() == "author"]
    names = editors or authors
    if names:
        story += [Spacer(1, 12 * mm), Paragraph(_safe(", ".join(names)), styles["subtitle"])]
    story += [Spacer(1, 30 * mm), Paragraph(_safe(book.publisher), styles["body"]),
              Paragraph(_safe(book.publication_place), styles["body"]),
              Paragraph(str(book.publication_year), styles["body"]), PageBreak()]

    copyright_lines = [f"ISBN (Print): {book.isbn_print}" if book.isbn_print else "",
                       f"ISBN (Digital): {book.isbn_ebook}" if book.isbn_ebook else "",
                       book.edition,
                       f"© {book.copyright_year} {book.copyright_holder}" if book.copyright_holder else "",
                       book.copyright_statement, book.publisher, book.publisher_address]
    story.append(Paragraph("Publication Details", styles["heading"]))
    story += [Paragraph(_safe(line), styles["small"]) for line in copyright_lines if line]
    story.append(PageBreak())

    if book.dedication:
        story += [Spacer(1, 55 * mm), Paragraph(_safe(book.dedication), styles["body"]), PageBreak()]
    if book.epigraph:
        story += [Spacer(1, 45 * mm), Paragraph(_safe(book.epigraph), styles["body"]), PageBreak()]
    for heading, value in (("Foreword", book.foreword), ("Preface", book.preface),
                           ("Acknowledgements", book.acknowledgements), ("Introduction", book.introduction)):
        if value.strip():
            story.extend([Paragraph(heading, styles["heading"]), Paragraph(_safe(value), styles["body"]), PageBreak()])

    included = [ch for ch in book.chapters if ch.include]
    story.append(Paragraph("Contents", styles["heading"]))
    rows = [[Paragraph("<b>Chapter</b>", styles["small"]), Paragraph("<b>Title and contributors</b>", styles["small"])]]
    for index, chapter in enumerate(included, 1):
        byline = ", ".join(chapter.authors)
        rows.append([Paragraph(str(index), styles["small"]),
                     Paragraph(_safe(chapter.title) + ("<br/>" + _safe(byline) if byline else ""), styles["small"])])
    table = Table(rows, colWidths=[18 * mm, size[0] - (book.margin_inside_mm + book.margin_outside_mm + 18) * mm], repeatRows=1)
    table.setStyle(TableStyle([("LINEBELOW", (0, 0), (-1, 0), .6, colors.black),
                               ("VALIGN", (0, 0), (-1, -1), "TOP"),
                               ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
                               ("TOPPADDING", (0, 0), (-1, -1), 7)]))
    story += [table, PageBreak()]

    people = [c for c in book.contributors if c.name]
    if people:
        story.append(Paragraph("Contributors", styles["heading"]))
        for person in people:
            line = f"<b>{_safe(person.name)}</b> — {_safe(person.role)}"
            if person.affiliation:
                line += "<br/>" + _safe(person.affiliation)
            if person.biography:
                line += "<br/>" + _safe(person.biography)
            story.append(Paragraph(line, styles["body"]))
        story.append(PageBreak())
    for heading, value in (("Appendices", book.appendices), ("Glossary", book.glossary),
                           ("Bibliography", book.bibliography), ("Index", book.index_note)):
        if value.strip():
            story.extend([Paragraph(heading, styles["heading"]), Paragraph(_safe(value), styles["body"]), PageBreak()])

    left = book.margin_inside_mm * mm
    right = book.margin_outside_mm * mm
    doc = BaseDocTemplate(str(path), pagesize=size, leftMargin=left, rightMargin=right,
                          topMargin=book.margin_top_mm * mm, bottomMargin=book.margin_bottom_mm * mm,
                          title=book.title, author=", ".join(names))
    frame = Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height, id="normal")
    doc.addPageTemplates([PageTemplate(id="book", frames=[frame])])
    doc.build(story)
    return path


def _style_word_chapter(source: Path, output: Path, book: Book) -> Path:
    """Set page geometry and common typography in an editable chapter source."""
    from docx import Document
    from docx.shared import Mm, Pt

    doc = Document(source)
    width, height = trim_size_mm(book.trim_size)
    for section in doc.sections:
        section.page_width = Mm(width)
        section.page_height = Mm(height)
        section.top_margin = Mm(book.margin_top_mm)
        section.bottom_margin = Mm(book.margin_bottom_mm)
        section.left_margin = Mm(book.margin_inside_mm)
        section.right_margin = Mm(book.margin_outside_mm)
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    if not doc.settings.element.find(qn("w:mirrorMargins")):
        doc.settings.element.append(OxmlElement("w:mirrorMargins"))
    normal = doc.styles["Normal"]
    normal.font.name = book.body_font
    normal.font.size = Pt(book.body_font_size)
    normal.paragraph_format.line_spacing = Pt(book.line_spacing_pt)
    for paragraph in doc.paragraphs:
        style_name = paragraph.style.name.lower()
        is_title = style_name == "title"
        is_heading = style_name.startswith("heading")
        paragraph.paragraph_format.line_spacing = Pt(book.heading_font_size * 1.25 if is_heading else book.line_spacing_pt)
        family = book.heading_font if is_heading or is_title else book.body_font
        size = book.title_font_size if is_title else book.heading_font_size if is_heading else book.body_font_size
        for run in paragraph.runs:
            run.font.name = family
            run.font.size = Pt(size)
    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                for paragraph in cell.paragraphs:
                    for run in paragraph.runs:
                        run.font.name = book.body_font
                        run.font.size = Pt(book.body_font_size)
    output.parent.mkdir(parents=True, exist_ok=True)
    doc.save(output)
    return output


def _chapter_pdf(folder: BookFolder, chapter, book: Book) -> tuple[Path, int]:
    source = folder.path / chapter.source_file
    if not source.is_file():
        raise FileNotFoundError(f"Chapter source is missing: {chapter.source_file}")
    outdir = folder.work / "chapters"
    outdir.mkdir(parents=True, exist_ok=True)
    fitted = outdir / f"{chapter.id}_book_pages.pdf"
    width_mm, height_mm = trim_size_mm(book.trim_size)
    if source.suffix.lower() == ".pdf":
        count = fit_to_content_box(source, fitted, width_mm, height_mm,
                                   book.margin_top_mm, book.margin_bottom_mm,
                                   book.margin_inside_mm, book.margin_outside_mm)
        return fitted, count

    word_source = source if source.suffix.lower() == ".docx" else libreoffice.convert_one(source, "docx", outdir)
    styled = _style_word_chapter(word_source, outdir / f"{chapter.id}_styled.docx", book)
    produced = libreoffice.convert_one(styled, "pdf", outdir)
    count = fit_to_size(produced, fitted, width_mm, height_mm)
    return fitted, count


def export_book(folder: BookFolder, progress=None) -> Path:
    """Export front matter and all selected chapters into one consistently sized PDF."""
    say = progress or (lambda message: None)
    book = folder.load()
    if not book.title.strip():
        raise ValueError("Enter a book title before exporting.")
    selected = [chapter for chapter in book.chapters if chapter.include]
    if not selected:
        raise ValueError("Add at least one chapter and mark it for inclusion.")
    width_mm, height_mm = trim_size_mm(book.trim_size)
    say("Creating book front matter and contents")
    matter = _matter_pdf(folder, book)
    if book.logo_image:
        add_logo(matter, folder.path / "assets" / book.logo_image, folder.work / "book_title_logo.pdf",
                 points_mm(width_mm), points_mm(height_mm), book.logo_position)
        (folder.work / "book_title_logo.pdf").replace(matter)
    parts = [matter]
    with pikepdf.Pdf.open(matter) as pdf:
        pages_so_far = len(pdf.pages)
    blank_path = folder.work / "book_blank_page.pdf"
    if book.insert_blank_pages:
        blank = pikepdf.Pdf.new()
        blank.add_blank_page(page_size=(points_mm(width_mm), points_mm(height_mm)))
        blank.save(blank_path)
    for number, chapter in enumerate(selected, 1):
        say(f"Preparing chapter {number} of {len(selected)}: {chapter.title}")
        if book.insert_blank_pages and pages_so_far % 2 == 1:
            parts.append(blank_path)
            pages_so_far += 1
        chapter_path, page_count = _chapter_pdf(folder, chapter, book)
        parts.append(chapter_path)
        pages_so_far += page_count
    safe_title = re.sub(r"[^\w.-]+", "_", book.title).strip("_") or "book"
    target = folder.output / f"{safe_title}.pdf"
    target.parent.mkdir(parents=True, exist_ok=True)
    say("Combining pages into the book PDF")
    concatenate(parts, target)
    update_metadata_file(target, book.title, ", ".join(c.name for c in book.contributors if c.name),
                         book.subject, ", ".join([book.language, book.subject, "ISBN " + book.isbn_print]))
    return target
