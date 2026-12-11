"""EPUB consumer contracts; new regression coverage requires review."""
import base64
import importlib.util
from pathlib import Path
import sys
import re
import zipfile
import xml.etree.ElementTree as ET

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def epub_module():
    spec = importlib.util.spec_from_file_location("book_epub", ROOT / "build_epub.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_epub_preserves_text_math_images_and_navigation(tmp_path):
    module = epub_module()
    html = '''<html lang="zh-CN"><head><title>证据链</title></head><body>
    <nav><a href="#ch-01">前言</a><a href="#ch-02">第二章</a></nav>
    <section class="chapter"><h2 id="ch-01">前言</h2><p>条件不能删</p>
    <svg viewBox="0 0 20 20"><path id="curve" d="M0 0L20 20"/></svg>
    <mjx-container><svg viewBox="0 0 20 20"><path d="M0 1L20 1"/></svg></mjx-container>
    <div class="book-lab" data-book-lab="passive-balance">
      <div data-lab-interactive><label>调节电阻<input type="range"></label><p>答题反馈</p></div>
      <p>默认电流 40 mA</p>
    </div>
    <button>播放</button><script>throw Error('must not run')</script></section>
    <section class="chapter"><h2 id="ch-02">第二章</h2><a href="https://example.org/map#kp-x-l3">任务</a></section>
    </body></html>'''
    output = tmp_path / "book.epub"
    module.package_html(html, output, {"title": "证据链", "author": "BMS-Z", "version": "0.6.10", "license": "CC BY-SA 4.0"})
    assert module.validate_epub(output) == []
    with zipfile.ZipFile(output) as archive:
        assert archive.infolist()[0].filename == "mimetype"
        assert archive.infolist()[0].compress_type == zipfile.ZIP_STORED
        package = ET.fromstring(archive.read("EPUB/package.opf"))
        ns = {"opf": "http://www.idpf.org/2007/opf"}
        assert package.find("opf:spine/opf:itemref", ns) is not None
        content = archive.read("EPUB/book.xhtml").decode()
        reader_css = (ROOT.parent / "book/assets/epub-reader.css").read_text(encoding="utf-8")
        assert archive.read("EPUB/book.css").decode().endswith(reader_css)
        for path in ("EPUB/book.xhtml", "EPUB/nav.xhtml"):
            root = ET.fromstring(archive.read(path))
            assert root.find(f".//{{{module.XHTML}}}link").get("href") == "book.css"
        assert "条件不能删" in content and "https://example.org/map#kp-x-l3" in content
        assert "播放" not in content and "<script" not in content
        assert "调节电阻" not in content and "答题反馈" not in content
        assert "默认电流 40 mA" in content
        assert 'id="ch-01"' in content and 'id="ch-02"' in content
        assert len([name for name in archive.namelist() if name.endswith(".svg")]) == 2


def test_epub_marks_the_cover_for_readers_and_preserves_its_title_hierarchy(tmp_path):
    module = epub_module()
    image = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10"><circle cx="5" cy="5" r="4"/></svg>'
    encoded = base64.b64encode(image.encode()).decode()
    html = f'''<html><body>
    <header class="cover"><div class="cover-copy">
      <p class="cover-eyebrow">BMS-Z 开源社区</p>
      <h1><span class="cover-title-main">BMS 实战</span><span class="cover-title-sub">从一颗电芯<br>到一套证据链</span></h1>
    </div><img class="cover-illustration" src="data:image/svg+xml;base64,{encoded}" alt="电芯与证据链插画"></header>
    <section class="chapter"><h2 id="ch-01">第一章</h2></section></body></html>'''
    output = tmp_path / "cover.epub"
    module.package_html(html, output, {"title": "BMS 实战", "version": "1.0.0"})

    with zipfile.ZipFile(output) as archive:
        package = ET.fromstring(archive.read("EPUB/package.opf"))
        manifest = package.find(module.q(module.OPF, "manifest"))
        cover_items = [item for item in manifest.findall(module.q(module.OPF, "item"))
                       if "cover-image" in item.get("properties", "").split()]
        assert len(cover_items) == 1
        assert cover_items[0].get("media-type") == "image/svg+xml"
        assert f"EPUB/{cover_items[0].get('href')}" in archive.namelist()

        content = ET.fromstring(archive.read("EPUB/book.xhtml"))
        cover = content.find(f".//{{{module.XHTML}}}header")
        assert cover.get(module.q(module.EPUB, "type")) == "cover"
        assert "cover-title-main" in content.find(f".//{{{module.XHTML}}}h1").find(
            f".//{{{module.XHTML}}}span").get("class")
        css = archive.read("EPUB/book.css").decode()
        assert "break-after:page" in css and ".cover-title-sub" in css
        assert "@supports(display:grid)" in css and ".cover{display:block" in css
        assert "max-width: 44rem" in css and "table-layout: auto" in css
        assert "table-layout: fixed" not in css
        assert "border-left: 3px solid #176b73" in css and "background: #f1ece4" in css


def test_epub_rejects_a_cover_image_property_on_non_image_content(reading_order_package):
    module, files, package = reading_order_package
    manifest = package.find(module.q(module.OPF, "manifest"))
    book = next(item for item in manifest.findall(module.q(module.OPF, "item"))
                if item.get("id") == "book")
    book.set("properties", "cover-image")
    files["EPUB/package.opf"] = module.xml_bytes(package)
    assert any("cover-image" in problem for problem in module.validate_files(files))


def test_explicit_stylesheet_replaces_default_reader_styles(tmp_path):
    module = epub_module()
    output = tmp_path / "custom.epub"
    stylesheet = "body { font-family: monospace; }"
    module.package_html('<body><h2 id="ch">正文</h2></body>', output,
                        {"title": "Book", "version": "1.0.0"}, stylesheet=stylesheet)
    with zipfile.ZipFile(output) as archive:
        assert archive.read("EPUB/book.css").decode() == stylesheet


def test_epub_keeps_the_real_ocv_lesson_and_omits_interactive_questions(tmp_path):
    module = epub_module()
    source = (ROOT / "book" / "10-模型OCV四项.md").read_text(encoding="utf-8")
    lab = re.search(r'<section[^>]+data-book-lab="ocv".*?</section>', source, re.S)[0]
    output = tmp_path / "ocv.epub"
    module.package_html(f'<html><body><h2 id="ch-10">OCV</h2>{lab}</body></html>',
                        output, {"title": "OCV", "version": "1.0.0"})
    with zipfile.ZipFile(output) as archive:
        text = archive.read("EPUB/book.xhtml").decode()
        assert "为什么是平台" in text and "默认斜率参数 0.80" in text
        assert "3.7500 V" in text and "0.625 个百分点" in text
        assert "重新开始" not in text and "看陡坡 0.05" not in text
        assert "ocv-answers" not in text and "ocv-live" not in text
        svgs = [ET.fromstring(archive.read(name)) for name in archive.namelist() if name.endswith('.svg')]
        assert len(svgs) == 2
        assert all(svg.tag == '{http://www.w3.org/2000/svg}svg' for svg in svgs)
        labels = ' '.join(' '.join(svg.itertext()) for svg in svgs)
        assert "0.074" in labels and "0.625" in labels
    assert module.validate_epub(output) == []


def test_epub_rejects_broken_internal_fragment(tmp_path):
    module = epub_module()
    with pytest.raises(ValueError, match="missing"):
        module.package_html('<html><body><h2 id="ch-01">正文</h2><a href="#missing">回链</a></body></html>', tmp_path / "bad.epub", {"title": "Book", "version": "1.0.0"})
    assert not (tmp_path / "bad.epub").exists()


def test_epub_does_not_accept_network_images_as_offline_content(tmp_path):
    module = epub_module()
    with pytest.raises(ValueError, match="https://"):
        module.package_html('<html><body><h2 id="ch-01">正文</h2><img src="https://example.org/private.png" alt="图"/></body></html>', tmp_path / "bad.epub", {"title": "Book", "version": "1.0.0"})
    assert not (tmp_path / "bad.epub").exists()


@pytest.fixture
def reading_order_package(tmp_path):
    """Mutate a real generated package while retaining its valid resources."""
    module = epub_module()
    output = tmp_path / "reading-order.epub"
    module.package_html('<html><body><h2 id="ch-01">正文</h2></body></html>',
                        output, {"title": "Book", "version": "1.0.0"})
    with zipfile.ZipFile(output) as archive:
        files = {name: archive.read(name) for name in archive.namelist() if name != "mimetype"}
    package = ET.fromstring(files["EPUB/package.opf"])
    return module, files, package


@pytest.mark.parametrize("defect", [
    "missing_spine", "empty_spine", "unknown_idref", "missing_idref",
    "css_in_spine", "nav_only", "duplicate_itemref", "nonlinear_only",
])
def test_epub_rejects_a_broken_reading_order(reading_order_package, defect):
    module, files, package = reading_order_package
    spine = package.find(module.q(module.OPF, "spine"))
    itemref = spine.find(module.q(module.OPF, "itemref"))
    if defect == "missing_spine":
        package.remove(spine)
    elif defect == "empty_spine":
        spine.remove(itemref)
    elif defect == "unknown_idref":
        itemref.set("idref", "nonexistent-spine-item")
    elif defect == "missing_idref":
        itemref.attrib.pop("idref")
    elif defect == "css_in_spine":
        itemref.set("idref", "css")
    elif defect == "nav_only":
        itemref.set("idref", "nav")
    elif defect == "duplicate_itemref":
        ET.SubElement(spine, module.q(module.OPF, "itemref"), {"idref": "book"})
    elif defect == "nonlinear_only":
        itemref.set("linear", "no")
    files["EPUB/package.opf"] = module.xml_bytes(package)
    assert any("spine" in problem for problem in module.validate_files(files))


def test_epub_spine_order_is_independent_of_manifest_order(reading_order_package):
    module, files, package = reading_order_package
    manifest = package.find(module.q(module.OPF, "manifest"))
    spine = package.find(module.q(module.OPF, "spine"))
    # A second content document comes first in the spine. OPF manifest order
    # does not determine reading order, and a navigation document is optional.
    ET.SubElement(manifest, module.q(module.OPF, "item"), {
        "id": "front", "href": "front.xhtml", "media-type": "application/xhtml+xml",
    })
    spine.insert(0, ET.Element(module.q(module.OPF, "itemref"), {"idref": "front"}))
    ET.SubElement(spine, module.q(module.OPF, "itemref"), {"idref": "nav", "linear": "no"})
    files["EPUB/front.xhtml"] = files["EPUB/book.xhtml"]
    files["EPUB/package.opf"] = module.xml_bytes(package)
    assert module.validate_files(files) == []


def test_epub_spine_cannot_omit_a_content_document(reading_order_package):
    module, files, package = reading_order_package
    manifest = package.find(module.q(module.OPF, "manifest"))
    ET.SubElement(manifest, module.q(module.OPF, "item"), {
        "id": "appendix", "href": "appendix.xhtml", "media-type": "application/xhtml+xml",
    })
    files["EPUB/appendix.xhtml"] = files["EPUB/book.xhtml"]
    files["EPUB/package.opf"] = module.xml_bytes(package)
    assert any("spine" in problem and "appendix" in problem
               for problem in module.validate_files(files))
