import unittest
import runpy
import sys
from pathlib import Path
from unittest.mock import patch

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None


ROOT = Path(__file__).resolve().parents[2]


@unittest.skipIf(sync_playwright is None, "Playwright is required")
class EditorialReadingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.playwright = sync_playwright().start()
        cls.addClassCleanup(cls.playwright.stop)
        cls.browser = cls.playwright.chromium.launch()
        cls.addClassCleanup(cls.browser.close)

    def setUp(self):
        self.page = self.browser.new_page(viewport={"width": 390, "height": 844})
        self.addCleanup(self.page.close)

    def style(self, selector, property_name):
        return self.page.locator(selector).first.evaluate(
            "(element, property) => getComputedStyle(element)[property]", property_name)

    def test_site_reader_responds_to_scale_and_keeps_other_pages_isolated(self):
        self.page.set_content('<main><div class="vp-doc"><div><h1>章题</h1><p>正文</p></div></div></main>')
        self.page.add_style_tag(path=ROOT / "docs/.vitepress/theme/custom.css")
        original = self.style("p", "fontFamily")
        self.page.add_style_tag(path=ROOT / "book/assets/editorial.css")
        self.assertEqual(original, self.style("p", "fontFamily"))
        for volume in ("i", "ii"):
            with self.subTest(volume=volume):
                self.page.locator("main").evaluate(
                    "(main, volume) => main.className = 'book-reading book-volume-' + volume", volume)
                self.assertIn("Book Serif", self.style("p", "fontFamily"))
                self.assertIn("Book Sans", self.style("h1", "fontFamily"))
                self.assertEqual("17px", self.style("p", "fontSize"))
                self.page.evaluate("document.documentElement.style.setProperty('--book-reader-scale', 2)")
                self.assertEqual("34px", self.style("p", "fontSize"))
                self.page.evaluate("document.documentElement.style.removeProperty('--book-reader-scale')")
        self.page.emulate_media(media="print")
        self.assertEqual("14px", self.style("p", "fontSize"))

    def test_volume_one_standalone_print_typography(self):
        self.page.set_content('<html data-book-volume="I"><body><main class="book">'
                              '<article class="md-typeset"><h1>章题</h1><p>正文</p></article>'
                              '</main></body></html>')
        self.page.add_style_tag(path=ROOT / "analog/analog-book/styles/book.css")
        self.page.add_style_tag(path=ROOT / "book/assets/editorial.css")
        self.assertIn("Book Serif", self.style("p", "fontFamily"))
        self.assertEqual("17px", self.style("p", "fontSize"))
        self.page.emulate_media(media="print")
        self.assertEqual("14px", self.style("p", "fontSize"))
        self.page.emulate_media(media="screen")
        self.page.set_viewport_size({"width": 1440, "height": 900})
        self.assertEqual("18px", self.style("p", "fontSize"))

    def test_volume_two_narrow_controls_and_last_paragraph(self):
        with patch.object(sys, "path", [str(ROOT / "bms-book"), *sys.path]):
            builder = runpy.run_path(str(ROOT / "bms-book/build_html.py"))
        self.page.set_viewport_size({"width": 320, "height": 640})
        self.page.set_content('<html data-book-volume="II"><body><main><section class="chapter">'
                              '<h2>测量</h2>' + '<p>正文</p>' * 60 + '</section></main>'
                              '<a class="back-to-toc" href="#contents">目录</a></body></html>')
        self.page.add_style_tag(content=builder["CSS"])
        self.page.add_style_tag(path=ROOT / "book/assets/editorial.css")
        self.page.add_script_tag(content=(ROOT / "bms-book/reader.js").read_text(encoding="utf-8")
                                 .replace("export function ", "function ").replace("export const ", "const "))
        self.page.evaluate("() => { mountCalmReader(document) }")
        self.assertIn("Book Sans", self.style("h2", "fontFamily"))
        self.assertIn("Book Serif", self.style("p", "fontFamily"))
        self.page.locator("[data-reader-larger]").click()
        self.assertGreater(float(self.style("p", "fontSize")[:-2]), 17)
        toc = self.page.locator(".back-to-toc").bounding_box()
        for control in self.page.locator(".reader-tools button").all():
            bounds = control.bounding_box()
            self.assertGreaterEqual(min(bounds["width"], bounds["height"]), 44)
            self.assertLessEqual(bounds["x"] + bounds["width"], toc["x"])
        self.page.evaluate("window.scrollTo(0, document.documentElement.scrollHeight)")
        paragraph = self.page.locator("p").last.bounding_box()
        toolbar = self.page.locator(".reader-tools").bounding_box()
        self.assertLessEqual(paragraph["y"] + paragraph["height"], toolbar["y"])
