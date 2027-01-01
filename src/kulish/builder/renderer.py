from __future__ import annotations

import html
import re
from pathlib import Path
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup, NavigableString, Tag

from .config import FOOTNOTE_SYMBOL_RE, OLD_TESTAMENT_CODES, TITLE_OVERRIDES, FOOTNOTE_CARRY_TO_NEXT_BOOK, BOOK_HEADING_LAYOUT
from .print_profiles import css_values
from .psalm_headings import split_heading
from .templates import (
    DOCUMENT_TEMPLATE,
    FRONT_MATTER_TEMPLATE,
    NEW_TESTAMENT_FRONT_MATTER_TEMPLATE,
    PAGE_HEADER_SCRIPT,
)


def book_separator_html() -> str:
    # Inline the actual approved vector so the generated HTML remains
    # self-contained and PrinceXML does not need to resolve relative assets.
    svg_path = Path(__file__).resolve().parent.parent / "styles" / "book_divider.svg"
    svg = svg_path.read_text(encoding="utf-8")
    svg = svg.replace("<svg ", '<svg class="book-separator-art" ', 1)
    return '<div class="book-separator" aria-hidden="true">' + svg + '</div>'


def clean_spaces(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip()


def parse_footnote(raw: str) -> tuple[str, str]:
    raw = clean_spaces(raw)
    match = FOOTNOTE_SYMBOL_RE.match(raw)
    if match:
        symbol, note = match.group(1), match.group(2).strip()
        if note.startswith("[") and note.endswith("]"):
            note = note[1:-1].strip()
        return symbol, note
    return "*", raw.strip("[] ")


def render_inline(node) -> str:
    if isinstance(node, NavigableString):
        return html.escape(str(node))
    if not isinstance(node, Tag):
        return ""

    classes = set(node.get("class", []))
    if "verse" in classes:
        return ""
    if "fn" in classes:
        symbol, note = parse_footnote(node.get_text(" ", strip=True))
        return (
            f'<span class="footnote" data-symbol="{html.escape(symbol, quote=True)}">'
            f"{html.escape(note)}</span>"
        )

    inner = "".join(render_inline(child) for child in node.children)
    if "wj" in classes:
        return f'<span class="wj">{inner}</span>'
    if node.name in {"em", "i"}:
        return f"<em>{inner}</em>"
    if node.name in {"strong", "b"}:
        return f"<strong>{inner}</strong>"
    return inner


def normalize_inline(value: str) -> str:
    value = re.sub(r"[ \t\r\n]+", " ", value)
    value = re.sub(r"\s+([,.;:!?…])", r"\1", value)
    return value.strip()


def split_paragraph_into_verses(paragraph: Tag):
    verses = []
    current_no = None
    current_parts = []

    def flush():
        nonlocal current_parts
        if current_no is not None:
            verses.append((current_no, normalize_inline("".join(current_parts))))
        current_parts = []

    for node in paragraph.children:
        if isinstance(node, Tag) and "verse" in node.get("class", []):
            flush()
            current_no = clean_spaces(node.get_text(" ", strip=True))
        elif current_no is not None:
            current_parts.append(render_inline(node))
    flush()
    return verses


def wrap_first_letter(text_html: str) -> str:
    in_tag = False
    chars = list(text_html)
    for index, char in enumerate(chars):
        if char == "<":
            in_tag = True
        elif char == ">":
            in_tag = False
        elif not in_tag and char.isalpha():
            chars[index] = f'<span class="dropcap">{char}</span>'
            return "".join(chars)
    return text_html


def book_code(book: Tag) -> str:
    return book.get("id", "book-UNK").removeprefix("book-")


def book_title(book: Tag) -> str:
    code = book_code(book)
    if code in TITLE_OVERRIDES:
        return TITLE_OVERRIDES[code]

    node = book.select_one(".mt")
    if not node:
        return code

    clone = BeautifulSoup(str(node), "html.parser").select_one(".mt")
    for footnote in clone.select(".fn"):
        footnote.decompose()
    return clean_spaces(clone.get_text(" ", strip=True)).rstrip(".")


def title_footnote(book: Tag) -> tuple[str, str] | None:
    node = book.select_one(".mt")
    if not node:
        return None
    footnote = node.select_one(".fn")
    if not footnote:
        return None
    return parse_footnote(footnote.get_text(" ", strip=True))


def render_verse(
    code: str, title: str, chapter_no: str, verse_no: str, text_html: str, *, dropcap: bool = True
) -> str:
    marker = (
        f'<span class="chapter-page-marker" '
        f'data-book="{html.escape(title, quote=True)}" '
        f'data-chapter="{html.escape(chapter_no, quote=True)}" '
        f'data-header="{html.escape(title + "|" + chapter_no, quote=True)}">'
        f"{html.escape(chapter_no)}</span>"
    )

    if verse_no == "1":
        if dropcap:
            text_html = wrap_first_letter(text_html)
        return (
            f'<div class="verse-line first-verse" id="{code}-{chapter_no}-{verse_no}" '
            f'data-book-title="{html.escape(title, quote=True)}" data-chapter="{chapter_no}">'
            f'{marker}<span class="verse-text">{text_html}</span></div>'
        )

    return (
        f'<div class="verse-line" id="{code}-{chapter_no}-{verse_no}" '
        f'data-book-title="{html.escape(title, quote=True)}" data-chapter="{chapter_no}">'
        f'{marker}<span class="verse-no">{html.escape(verse_no)}</span>'
        f'<span class="verse-text">{text_html}</span></div>'
    )


def render_book(book: Tag, *, first_in_testament: bool = False, profile: str = "standard") -> str:
    code = book_code(book)
    psalter = profile == "1912" and code == "PSA"
    title = book_title(book)
    note = title_footnote(book)

    opening = html.escape(title)
    if note:
        opening += (
            f'<sup class="book-title-note-mark" '
            f'data-note-target="#title-footnote-{html.escape(code, quote=True)}"></sup>'
        )

    layout = BOOK_HEADING_LAYOUT.get(code, {})
    spacing = layout.get("heading_spacing_mm", 0)
    if isinstance(spacing, bool) or not isinstance(spacing, (int, float)) or not -20 <= spacing <= 40:
        raise ValueError(f"Invalid heading_spacing_mm for {code}: {spacing!r}")
    force_page = layout.get("break_before_page", False)
    if not isinstance(force_page, bool):
        raise ValueError(f"Invalid break_before_page for {code}: {force_page!r}")
    hide_separator = layout.get("hide_separator", False)
    if not isinstance(hide_separator, bool):
        raise ValueError(f"Invalid hide_separator for {code}: {hide_separator!r}")
    separator_previous_page = layout.get("separator_previous_page", False)
    if not isinstance(separator_previous_page, bool):
        raise ValueError(f"Invalid separator_previous_page for {code}: {separator_previous_page!r}")
    if separator_previous_page and not hide_separator and first_in_testament:
        raise ValueError(f"No separator before the first book of a testament: {code}")

    band_style = f' style="margin-top: {spacing:g}mm"' if spacing else ""
    # In split mode the page break belongs to the TITLE, not the book
    # container: the separator is allowed to remain on the previous page.
    book_style = ' style="break-before: page"' if force_page and not separator_previous_page else ""
    heading_style = ' style="break-before: page"' if separator_previous_page else ""

    output = [
        f'<section class="print-book" id="print-book-{html.escape(code)}"{book_style}>',
        f'<div class="running-book-title">{html.escape(title)}</div>',
    ]
    if separator_previous_page and not hide_separator:
        output.extend([
            f'<div class="book-separator-band"{band_style}>',
            book_separator_html(),
            '</div>',
            f'<div class="book-heading-band"{heading_style}>',
        ])
    else:
        output.extend([
            f'<div class="book-heading-band"{band_style}>',
            *([] if first_in_testament or hide_separator else [book_separator_html()]),
        ])
    output.extend([
        f'<h1 class="book-opening">{opening}.</h1>',
        '</div>',
    ])

    # Anchor the title footnote inside the first verse, not as a standalone
    # inline element between the full-width heading and the first chapter.
    pending_title_note = ""
    if note:
        symbol, note_text = note
        pending_title_note = (
            f'<span id="title-footnote-{html.escape(code, quote=True)}" '
            f'class="footnote title-footnote title-footnote-anchor" '
            f'data-symbol="{html.escape(symbol, quote=True)}">'
            f"{html.escape(note_text)}</span>"
        )

    chapters = book.select(":scope > .book-content > .chapter") or book.select(".chapter")
    for chapter in chapters:
        label = chapter.select_one(":scope > .chapterlabel")
        if label is None:
            continue

        chapter_no = clean_spaces(label.get_text(" ", strip=True))
        heading_word = "Псальма" if code == "PSA" else "Голова"
        output.append(
            f'<div class="chapter-start" id="{code}-chapter-{chapter_no}">'
            f'<span class="chapter-visible">{heading_word} {html.escape(chapter_no)}.</span>'
            "</div>"
        )

        for child in chapter.children:
            if not isinstance(child, Tag):
                continue
            classes = set(child.get("class", []))
            if "chapterlabel" in classes:
                continue
            if "p" in classes:
                for verse_no, text_html in split_paragraph_into_verses(child):
                    after = ""
                    if psalter:
                        before, text_html, after = split_heading(chapter_no, verse_no, text_html)
                        if before:
                            output.append(f'<div class="psalm-heading">{before}</div>')
                    verse_html = render_verse(
                        code, title, chapter_no, verse_no, text_html,
                        dropcap=not (psalter and chapter_no == "60"),
                    )
                    if pending_title_note:
                        verse_html = verse_html.replace(
                            '<span class="verse-text">',
                            '<span class="verse-text">' + pending_title_note,
                            1,
                        )
                        pending_title_note = ""
                    output.append(verse_html)
                    if after:
                        output.append(f'<div class="psalm-heading">{after}</div>')
            elif "s" in classes:
                source_heading = clean_spaces(child.get_text(" ", strip=True))
                if source_heading:
                    output.append(
                        f'<div class="source-heading">{html.escape(source_heading)}</div>'
                    )

    output.append("</section>")
    return "".join(output)


def render_testament_books(books: list[Tag], *, profile: str = "standard") -> str:
    rendered = [
        render_book(book, first_in_testament=(i == 0), profile=profile)
        for i, book in enumerate(books)
    ]
    codes = [book_code(book) for book in books]

    for source, setting in FOOTNOTE_CARRY_TO_NEXT_BOOK.items():
        # This function is called independently for the Old and New Testaments.
        # A rule for the other testament must not affect this one.
        if source not in codes:
            continue

        if isinstance(setting, str):
            target, count = setting, 1  # Backwards-compatible shorthand.
        elif isinstance(setting, dict):
            target = setting.get("target")
            count = setting.get("count", 1)
        else:
            raise ValueError(f"Invalid footnote carry configuration for {source}: {setting!r}")
        if not isinstance(count, int) or isinstance(count, bool) or count < 1:
            raise ValueError(f"Invalid footnote carry count for {source}: {count!r}")

        index = codes.index(source)
        if index + 1 >= len(codes) or codes[index + 1] != target:
            raise ValueError(f"Footnote carry requires adjacent books: {source} -> {target}")

        source_soup = BeautifulSoup(rendered[index], "html.parser")
        notes = source_soup.select(".footnote:not(.title-footnote)")
        if len(notes) < count:
            raise ValueError(
                f"Cannot carry {count} footnotes from {source}: only {len(notes)} available"
            )

        carried_notes = []
        for offset, note in enumerate(notes[-count:], start=1):
            note_id = f"carried-footnote-{source}-{offset}"
            # Leave a visible reference at the ORIGINAL verse. The real
            # footnote floats from the next book's first column.
            marker = source_soup.new_tag("sup")
            marker["class"] = ["carried-footnote-reference"]
            marker["data-note-target"] = f"#{note_id}"
            carried = BeautifulSoup(str(note), "html.parser").select_one(".footnote")
            carried["id"] = note_id
            carried["class"] = list(carried.get("class", [])) + ["carried-footnote"]
            carried_notes.append(carried)
            note.replace_with(marker)

        rendered[index] = str(source_soup)
        target_soup = BeautifulSoup(rendered[index + 1], "html.parser")
        first_verse = target_soup.select_one(".verse-line .verse-text")
        if first_verse is None:
            raise ValueError(f"No destination verse in {target}")
        # Insert all notes in source order to preserve their numbering.
        for carried in reversed(carried_notes):
            first_verse.insert(0, carried)
        rendered[index + 1] = str(target_soup)

    return "\\n".join(rendered)


def source_toc_name(soup: BeautifulSoup, code: str, book: Tag) -> str:
    link = soup.select_one(f'a[href="#book-{code}"]')
    if link:
        return clean_spaces(link.get_text(" ", strip=True))
    return book_title(book)


def render_toc_columns(soup: BeautifulSoup, books: list[Tag], codes: list[str]) -> str:
    by_code = {book_code(book): book for book in books}
    entries = []

    for code in codes:
        book = by_code.get(code)
        if not book:
            continue

        name = source_toc_name(soup, code, book)
        chapters = len(
            book.select(":scope > .book-content > .chapter") or book.select(".chapter")
        )
        entries.append(
            '<div class="toc-row">'
            f'<div class="toc-name"><a href="#print-book-{html.escape(code)}">'
            f"{html.escape(name)}</a></div>"
            f'<div class="toc-chapters">{chapters}</div>'
            '<div class="toc-page-number">'
            f'<a href="#print-book-{html.escape(code)}"></a>'
            "</div></div>"
        )

    split = (len(entries) + 1) // 2
    columns = []
    for rows in (entries[:split], entries[split:]):
        columns.append(
            '<div class="toc-column">'
            '<div class="toc-row toc-header">'
            '<div class="toc-name">КНИГА</div>'
            '<div class="toc-chapters">ГОЛ.</div>'
            '<div class="toc-page-number">СТР.</div>'
            "</div>"
            + "".join(rows)
            + "</div>"
        )
    return '<div class="toc-columns">' + "".join(columns) + "</div>"


def render_frontmatter(soup: BeautifulSoup, books: list[Tag]) -> str:
    toc = render_toc_columns(soup, books, OLD_TESTAMENT_CODES)
    return FRONT_MATTER_TEMPLATE.format(toc=toc)


def render_new_testament_frontmatter(soup: BeautifulSoup, books: list[Tag]) -> str:
    new_codes = [
        book_code(book)
        for book in books
        if book_code(book) not in OLD_TESTAMENT_CODES
    ]
    toc = render_toc_columns(soup, books, new_codes)
    return NEW_TESTAMENT_FRONT_MATTER_TEMPLATE.format(toc=toc)


def css_with_absolute_resources(css_path: Path, profile: str = "standard") -> str:
    """Resolve relative CSS url() resources against the stylesheet location."""
    css = css_path.read_text(encoding="utf-8")
    if profile == "1912":
        supplement = Path(__file__).resolve().parents[1] / "styles" / "pagination_1912.css"
        css += "\n" + supplement.read_text(encoding="utf-8")
    values = css_values(profile)
    for key, value in values.items():
        css = css.replace("{{" + key + "}}", value)
    unresolved = re.findall(r"\\{\\{[a-z_]+\\}\\}", css)
    if unresolved:
        raise ValueError(f"Undefined print style variables: {sorted(set(unresolved))}")
    base_url = css_path.resolve().as_uri()

    def resolve_url(match: re.Match[str]) -> str:
        raw_url = match.group("url").strip().strip("\\\"'")
        if not raw_url or raw_url.startswith(("#", "data:")):
            return match.group(0)
        parsed = urlparse(raw_url)
        if parsed.scheme or raw_url.startswith("//"):
            return match.group(0)
        return f'url("{urljoin(base_url, raw_url)}")'

    return re.sub(
        r"url\(\s*(?P<url>[^)]*?)\s*\)",
        resolve_url,
        css,
        flags=re.IGNORECASE,
    )


def build_html(source: Path, output: Path, css_path: Path, profile: str = "standard") -> None:
    soup = BeautifulSoup(source.read_text(encoding="utf-8"), "html.parser")
    books = soup.select("section.book")

    old_books = [book for book in books if book_code(book) in OLD_TESTAMENT_CODES]
    new_books = [book for book in books if book_code(book) not in OLD_TESTAMENT_CODES]

    body = (
        render_frontmatter(soup, books)
        + '<div class="print-testament old-testament">'
        + render_testament_books(old_books, profile=profile)
        + "</div>"
        + render_new_testament_frontmatter(soup, books)
        + '<div class="print-testament new-testament">'
        + render_testament_books(new_books, profile=profile)
        + "</div>"
    )

    document = DOCUMENT_TEMPLATE.format(
        css=css_with_absolute_resources(css_path, profile),
        javascript=PAGE_HEADER_SCRIPT,
        body=body,
    )
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(document, encoding="utf-8")

    print(f"Created: {output}")
    print(f"Books: {len(books)}")
    print(f'Chapters: {len(soup.select(".chapter"))}')
    print(f'Verses: {len(soup.select(".verse"))}')
    print(f'Footnotes: {len(soup.select(".fn"))}')
