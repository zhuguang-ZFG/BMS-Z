import unittest
import runpy
import sys
from importlib.resources import files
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

    def contrast(self, element):
        return element.evaluate(
            """element => {
              const context = document.createElement('canvas').getContext('2d');
              const backgrounds = [];
              for (let current = element; current; current = current.parentElement) {
                backgrounds.unshift(getComputedStyle(current).backgroundColor);
              }
              const luminance = () => {
                const [red, green, blue] = [...context.getImageData(0, 0, 1, 1).data]
                  .slice(0, 3)
                  .map(value => {
                    const channel = value / 255;
                    return channel <= 0.04045 ? channel / 12.92
                      : ((channel + 0.055) / 1.055) ** 2.4;
                  });
                return 0.2126 * red + 0.7152 * green + 0.0722 * blue;
              };
              for (const color of backgrounds) {
                context.fillStyle = color;
                context.fillRect(0, 0, 1, 1);
              }
              const background = luminance();
              context.fillStyle = getComputedStyle(element).color;
              context.fillRect(0, 0, 1, 1);
              const foreground = luminance();
              return (Math.max(foreground, background) + 0.05)
                / (Math.min(foreground, background) + 0.05);
            }"""
        )

    def volume_one_dark_page(self, markup):
        self.page.emulate_media(color_scheme="dark")
        self.page.set_content(
            '<!doctype html><html data-book-volume="I"><body data-md-color-scheme="default">'
            f"{markup}</body></html>"
        )
        styles = files("material").joinpath("templates/assets/stylesheets")
        for name in ("main.", "palette."):
            css = next(path for path in styles.iterdir() if path.name.startswith(name)
                       and path.name.endswith(".min.css"))
            self.page.add_style_tag(content=css.read_text(encoding="utf-8"))
        self.page.add_style_tag(path=ROOT / "analog/analog-book/styles/book.css")
        self.page.add_style_tag(path=ROOT / "book/assets/editorial.css")
        self.page.evaluate("() => Promise.all(document.getAnimations().map(animation => animation.finished))")

    def test_volume_one_dark_search_matches_are_readable(self):
        self.volume_one_dark_page(
            '<header class="book-header"><div class="book-search"><div class="book-search-panel">'
            '<ul class="book-search-results" role="listbox">'
            '<li role="option" aria-selected="true">'
            '<span class="book-search-hit"><mark>电阻</mark>分压</span>'
            '<span class="book-search-snippet">两个<mark>电阻</mark>串联</span>'
            '</li></ul></div></div></header>'
        )
        for selector in (".book-search-hit mark", ".book-search-snippet mark"):
            with self.subTest(selector=selector):
                self.assertGreaterEqual(self.contrast(self.page.locator(selector)), 4.5)

    def test_volume_one_dark_syntax_tokens_are_readable(self):
        self.volume_one_dark_page(
            '<main class="book"><article class="md-typeset">'
            '<div class="highlight"><pre><code><span class="hll">'
            '<span class="k">def</span> <span class="nf">measure</span><span class="p">():</span>'
            '</span>\n'
            '<span class="c1"># measure output</span>\n'
            '<span class="nv">vout</span> <span class="o">=</span> <span class="mi">2</span>\n'
            '<span class="nb">print</span>(<span class="s2">"voltage</span>'
            '<span class="se">\\n</span>", <span class="n">vout</span>)\n'
            '<span class="go">2</span>'
            '</code></pre></div></article></main>'
        )
        tokens = self.page.locator(".highlight code span:not(.hll)")
        self.assertEqual(12, tokens.count())
        for token in tokens.all():
            with self.subTest(token=token.get_attribute("class")):
                self.assertGreaterEqual(self.contrast(token), 4.5)
        colored_tokens = (".k", ".nf", ".mi", ".nb", ".s2", ".se")
        colors = {self.style(f".highlight {selector}", "color") for selector in colored_tokens}
        self.assertEqual(len(colored_tokens), len(colors))

    def test_epub_surfaces_keep_reader_theme_contrast(self):
        self.page.set_viewport_size({"width": 320, "height": 640})
        token = "very_long_identifier_" * 12
        equation = (
            'alt="I = V / R" width="24" height="12" '
            'src="data:image/svg+xml,%3Csvg xmlns=\'http://www.w3.org/2000/svg\' '
            "viewBox='0 0 24 12'%3E%3Cpath d='M4 6h16' stroke='black'/%3E%3C/svg%3E\">"
        )
        self.page.set_content(
            f"<!doctype html><pre>{token}<code>{token}</code></pre>"
            f"<p><code>{token}</code></p><table><tr><th>{token}</th></tr></table>"
            "<blockquote><p>引文</p></blockquote>"
            '<p class="math-fallback">I = V / R</p>'
            f'<img class="math math-display" {equation}'
            f'<img class="epub-equation" {equation}'
        )
        self.page.add_style_tag(path=ROOT / "book/assets/epub-reader.css")

        failures = []
        for system_theme, reader_theme, colors in (
            ("light", "default", ""),
            ("dark", "default", ""),
            ("light", "dark", "color: #fff; background: #000"),
            ("dark", "light", "color: #000; background: #fff"),
        ):
            self.page.emulate_media(color_scheme=system_theme)
            self.page.locator("body").evaluate(
                "(body, colors) => body.style.cssText = 'font-size: 23px; ' + colors", colors
            )
            theme = f"OS {system_theme} / reader {reader_theme}"
            for selector in ("pre", "pre code", "p code", "th", "blockquote p", ".math-fallback"):
                contrast = self.contrast(self.page.locator(selector))
                if contrast < 4.5:
                    failures.append(f"{theme}, {selector}: {contrast:.2f}:1")
            for selector in ("img.math", "img.epub-equation"):
                backing = self.style(selector, "backgroundColor")
                if backing != "rgb(255, 255, 255)":
                    failures.append(f"{theme}, {selector} backing: {backing}")
            self.assertEqual("23px", self.style("body", "fontSize"))
            self.assertEqual(320, self.page.evaluate("document.documentElement.scrollWidth"))
        self.assertFalse(failures, "\n".join(failures))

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
        self.page.set_content('<html data-book-volume="I"><body data-md-color-scheme="default"><main class="book">'
                              '<article class="md-typeset"><header class="chapter-hero"><h1>章题</h1>'
                              '<div class="callout callout-scene"><p><strong>场景</strong></p></div>'
                              '</header><p>正文</p>'
                              '<div class="callout callout-why"><p><strong>为什么</strong>解释</p></div>'
                              '<div class="callout callout-warn"><p><strong>注意</strong>说明</p></div>'
                              '</article>'
                              '</main></body></html>')
        self.page.add_style_tag(content='[data-md-color-scheme="default"] { color-scheme: light; }')
        self.page.add_style_tag(path=ROOT / "analog/scripts/site_media/typography.css")
        self.page.add_style_tag(path=ROOT / "analog/analog-book/styles/book.css")
        self.page.add_style_tag(path=ROOT / "book/assets/editorial.css")
        self.assertIn("Book Serif", self.style("p", "fontFamily"))
        self.assertEqual("17px", self.style("p", "fontSize"))
        for scheme, ink, paper, surface, label in (
            ("light", "rgb(41, 59, 58)", "rgb(255, 253, 245)", "rgb(247, 242, 229)", "rgb(146, 95, 22)"),
            ("dark", "rgb(237, 240, 229)", "rgb(25, 39, 39)", "rgb(34, 51, 51)", "rgb(224, 189, 130)"),
        ):
            with self.subTest(scheme=scheme):
                self.page.emulate_media(color_scheme=scheme)
                self.assertEqual(ink, self.style("h1", "color"))
                self.assertEqual(ink, self.style("article > p", "color"))
                self.assertEqual(paper, self.style("body", "backgroundColor"))
                self.assertEqual(surface, self.style(".chapter-hero", "backgroundColor"))
                self.assertEqual(label, self.style(".chapter-hero .callout strong", "color"))
                if scheme == "dark":
                    self.assertEqual(label, self.style(".callout-why strong", "color"))
                    self.assertEqual("rgb(243, 155, 145)", self.style(".callout-warn strong", "color"))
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
        # Font changes restore the reading position across animation frames.
        # Finish that interaction before scrolling to inspect the last paragraph.
        self.page.wait_for_function(
            "document.documentElement.style.overflowAnchor === ''")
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
