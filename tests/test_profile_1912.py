import unittest
from pathlib import Path

from kulish.builder.renderer import css_with_absolute_resources

STYLES = Path(__file__).resolve().parents[1] / "src/kulish/styles/styles.css"


class Profile1912Tests(unittest.TestCase):
    def test_pagination_and_typography(self):
        css = css_with_absolute_resources(STYLES, "1912")
        self.assertIn("size: 110mm 180mm", css)
        self.assertIn("margin: 13mm 10mm 8mm 10mm;", css)
        self.assertIn("line-height: 1.07;", css)
        self.assertIn(".old-testament { counter-reset: page 5;", css)
        self.assertIn(".new-testament { counter-reset: page 3;", css)
        self.assertIn("#print-book-GEN .book-heading-band", css)
        self.assertNotIn("{{", css)

    def test_other_profiles_keep_their_pagination(self):
        for profile in ("standard", "large", "pocket-size"):
            with self.subTest(profile=profile):
                css = css_with_absolute_resources(STYLES, profile)
                self.assertNotIn("counter-reset: page", css)
                self.assertNotIn("#print-book-GEN .book-heading-band", css)
