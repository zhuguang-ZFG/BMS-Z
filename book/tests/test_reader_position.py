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
class ReaderPositionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.playwright = sync_playwright().start()
        cls.addClassCleanup(cls.playwright.stop)
        cls.browser = cls.playwright.chromium.launch()
        cls.addClassCleanup(cls.browser.close)
        with patch.object(sys, "path", [str(ROOT / "bms-book"), *sys.path]):
            cls.standalone_css = runpy.run_path(str(ROOT / "bms-book/build_html.py"))["CSS"]

    def setUp(self):
        self.page = self.browser.new_page(viewport={"width": 390, "height": 640})
        self.addCleanup(self.page.close)

    def prepare_reader(self, standalone=False):
        self.page.goto("about:blank")
        paragraphs = "".join(
            f'<p id="paragraph-{index}">第 {index} 段。'
            + "测量电压时应记录电流、温度和测量条件，读者可根据同一组数据核对计算。" * 4
            + "</p>" for index in range(60)
        )
        if standalone:
            markup = '<html data-book-volume="II"><body><main><section class="chapter">'
            markup += f"<h2>测量条件</h2>{paragraphs}</section></main></body></html>"
        else:
            markup = '<html><body><main class="book-reading"><div class="vp-doc"><div>'
            markup += f"<h1>测量条件</h1>{paragraphs}</div></div></main></body></html>"
        self.page.set_content("<!doctype html>" + markup)
        if standalone:
            self.page.add_style_tag(content=self.standalone_css)
        else:
            self.page.add_style_tag(path=ROOT / "docs/.vitepress/theme/custom.css")
        self.page.add_style_tag(content="body { margin: 0; } main { padding: 20px; }")
        self.page.add_style_tag(path=ROOT / "book/assets/editorial.css")
        source = (ROOT / "bms-book/reader.js").read_text(encoding="utf-8")
        self.page.add_script_tag(content=source.replace("export function ", "function ")
                                 .replace("export const ", "const "))
        self.page.evaluate("""() => {
            window.cleanupReader = mountCalmReader(document);
            const paragraph = document.getElementById('paragraph-30');
            window.scrollTo(0, paragraph.getBoundingClientRect().top + window.scrollY - 150);
            let nextFrame = 0;
            const frames = new Map();
            window.requestAnimationFrame = callback => {
                frames.set(++nextFrame, callback);
                return nextFrame;
            };
            window.cancelAnimationFrame = frame => frames.delete(frame);
            window.advanceFrame = () => {
                const batch = [...frames.values()];
                frames.clear();
                batch.forEach(callback => callback(performance.now()));
            };
        }""")
        return self.page.locator("#paragraph-30").bounding_box()["y"]

    def finish_frames(self):
        self.page.evaluate("() => { advanceFrame(); advanceFrame(); advanceFrame(); }")

    def test_rapid_font_changes_keep_the_reading_paragraph_in_place(self):
        for standalone in (False, True):
            for between_frames in (False, True):
                with self.subTest(standalone=standalone, between_frames=between_frames):
                    top = self.prepare_reader(standalone)
                    self.page.evaluate("""betweenFrames => {
                        document.querySelector('[data-reader-larger]').click();
                        if (betweenFrames) advanceFrame();
                        document.querySelector('[data-reader-larger]').click();
                    }""", between_frames)
                    self.finish_frames()
                    self.assertAlmostEqual(top, self.page.locator("#paragraph-30").bounding_box()["y"], delta=1)
                    self.assertEqual("", self.page.evaluate("document.documentElement.style.overflowAnchor"))

    def test_cleanup_cancels_pending_position_changes(self):
        for between_frames in (False, True):
            with self.subTest(between_frames=between_frames):
                self.prepare_reader()
                expected = self.page.evaluate("""betweenFrames => {
                    document.documentElement.style.overflowAnchor = 'auto';
                    document.querySelector('[data-reader-larger]').click();
                    if (betweenFrames) advanceFrame();
                    cleanupReader();
                    document.querySelector('main').innerHTML = '<p>下一章</p><div style="height: 6000px"></div>';
                    window.scrollTo(0, 420);
                    return window.scrollY;
                }""", between_frames)
                self.finish_frames()
                self.assertEqual(expected, self.page.evaluate("window.scrollY"))
                self.assertEqual("auto", self.page.evaluate("document.documentElement.style.overflowAnchor"))

    def test_single_font_change_still_preserves_the_reading_paragraph(self):
        top = self.prepare_reader()
        self.page.evaluate("document.querySelector('[data-reader-larger]').click()")
        self.finish_frames()
        self.assertAlmostEqual(top, self.page.locator("#paragraph-30").bounding_box()["y"], delta=1)
        self.assertEqual("", self.page.evaluate("document.documentElement.style.overflowAnchor"))

    def test_removed_chapter_does_not_pull_the_next_page_away(self):
        self.prepare_reader()
        expected = self.page.evaluate("""() => {
            document.querySelector('[data-reader-larger]').click();
            advanceFrame();
            document.querySelector('main').innerHTML = '<p>下一章</p><div style="height: 6000px"></div>';
            window.scrollTo(0, 420);
            return window.scrollY;
        }""")
        self.finish_frames()
        self.assertEqual(expected, self.page.evaluate("window.scrollY"))
        self.assertEqual("", self.page.evaluate("document.documentElement.style.overflowAnchor"))

    def test_calm_and_font_changes_share_the_original_reading_place(self):
        for standalone in (False, True):
            for previous_anchor in ("", "auto", "none"):
                with self.subTest(standalone=standalone, previous_anchor=previous_anchor):
                    top = self.prepare_reader(standalone)
                    before = self.page.locator("#paragraph-30").evaluate("element => getComputedStyle(element).lineHeight")
                    self.page.evaluate("""previousAnchor => {
                        document.documentElement.style.overflowAnchor = previousAnchor;
                        document.querySelector('[data-reader-calm]').click();
                        advanceFrame();
                        document.querySelector('[data-reader-larger]').click();
                    }""", previous_anchor)
                    self.finish_frames()
                    self.assertNotEqual(before, self.page.locator("#paragraph-30").evaluate("element => getComputedStyle(element).lineHeight"))
                    self.assertAlmostEqual(top, self.page.locator("#paragraph-30").bounding_box()["y"], delta=1)
                    self.assertEqual(previous_anchor, self.page.evaluate("document.documentElement.style.overflowAnchor"))
