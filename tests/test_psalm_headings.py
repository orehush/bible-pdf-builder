import unittest
from pathlib import Path

from bs4 import BeautifulSoup

from kulish.builder.psalm_headings import split_heading
from kulish.builder.renderer import render_book


class PsalmHeadingsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        source = Path(__file__).resolve().parents[1] / "sources/bible/kulish_pulyuj_1905_corrected.html"
        text = source.read_text(encoding="utf-8")
        start = text.index('<section class="book" id="book-PSA">')
        book = BeautifulSoup(text[start:text.index("</section>", start)], "html.parser").section
        cls.standard = BeautifulSoup(render_book(book), "html.parser")
        cls.printed = BeautifulSoup(render_book(book, profile="1912"), "html.parser")

    def test_preserve_text_anchors_and_footnotes(self):
        def content(doc):
            # Invisible page markers stay inside their verse after the heading moves.
            return "".join(
                "".join(node.text.split())
                for node in doc.select(".verse-text, .psalm-heading")
            )

        self.assertEqual(content(self.printed), content(self.standard))
        self.assertEqual(len(self.printed.select(".verse-line")), 2457)
        self.assertEqual(len(self.printed.select(".footnote")), 2)
        for selector in (".verse-line", ".chapter-start"):
            self.assertEqual(
                [x["id"] for x in self.standard.select(selector)],
                [x["id"] for x in self.printed.select(selector)],
            )
        self.assertEqual(self.printed.select(".footnote"), self.standard.select(".footnote"))

    def test_headings_and_dropcaps(self):
        self.assertFalse(self.standard.select(".psalm-heading"))
        self.assertEqual(len(self.printed.select(".chapter-start")), 150)
        # 123 prefixes, plus the 22 stanza names. Psalm 60 uses its own verse elements.
        self.assertEqual(len(self.printed.select(".psalm-heading")), 145)
        self.assertEqual(len(self.printed.select(".chapter-start + .psalm-heading")), 124)
        self.assertEqual(self.printed.select_one("#PSA-23-1 .dropcap").text, "Г")
        self.assertEqual(self.printed.select_one("#PSA-106-1 .dropcap").text, "П")
        self.assertEqual(self.printed.select_one("#PSA-107-1 .dropcap").text, "Х")
        self.assertIsNone(self.printed.select_one("#PSA-60-1 .dropcap"))
        self.assertEqual(self.printed.find(id="PSA-60-2.").select_one(".verse-no").text, "2.")
        self.assertTrue(self.printed.find(id="PSA-60-3.").select_one(".verse-text").text.startswith("Боже,"))

    def test_all_stanzas(self):
        labels = ("Алеф Бет Гімель Далет Ге Вав Заїн Хет Тет Йод Каф Ламед Мем "
                  "Нун Самех Аїн Пе Цаде Коф Реш Шін Тав").split()
        for verse, label in zip(range(1, 177, 8), labels):
            anchor = "1" if verse == 1 else f"{verse}."
            heading = self.printed.find(id=f"PSA-119-{anchor}").find_previous_sibling()
            self.assertIn("psalm-heading", heading["class"])
            self.assertEqual(heading.text, label + ".")

    def test_unmatched_text_is_unchanged(self):
        self.assertEqual(split_heading("23", "1", "Інший текст."), ("", "Інший текст.", ""))
        self.assertEqual(split_heading("119", "8.", "Без назви."), ("", "Без назви.", ""))
