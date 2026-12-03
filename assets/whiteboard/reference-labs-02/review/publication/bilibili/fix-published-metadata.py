"""Correct metadata on the already-published Bilibili archive; never uploads video."""

from __future__ import annotations

import base64
import hashlib
import io
import json
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from PIL import Image, ImageChops, ImageStat


ROOT = Path(__file__).resolve().parent
COOKIE_FILE = Path(r"D:\Users\BMS-Z\tmp\bilibili-login\cookies.json")
EXPECTED_BVID = "BV1aS1hzuEuq"
EXPECTED_TITLE = "曲线重合，参数就准了吗？再聊聊运放失真｜小电讲电路"
EXPECTED_OLD_COVER = "http://i1.hdslb.com/bfs/archive/5fee3c702a2f902960c37c8c328a32cefbc1c627.jpg"
EXPECTED_CURRENT_COVER = "http://i1.hdslb.com/bfs/archive/32fc416e5a99944b39996f99e4d98e5f9e5fb70e.jpg"
EXPECTED_OLD_DESC = "你看，短脉冲里两条曲线几乎重合，参数就找准了吗？咱们先把候选参数锁定，再拿独立数据对照。后半段看运放：先扫频，再改变输入幅度，一步步找波形走样的线索。"
EXPECTED_TAGS = [
    "电池管理系统", "BMS", "参数辨识", "电池建模", "运算放大器",
    "模拟电路", "压摆率", "电路仿真", "科普", "白板动画",
]
PUBLISHED_DESCRIPTION = (
    "\u77ed\u8109\u51b2\u4e2d\u4e24\u6761\u66f2\u7ebf\u51e0\u4e4e\u91cd\u5408\uff0c\u53c2\u6570\u5c31\u627e\u51c6\u4e86\u5417\uff1f"
    "\u5148\u9501\u5b9a\u5019\u9009\u53c2\u6570\uff0c\u518d\u7528\u72ec\u7acb\u6570\u636e\u9a8c\u8bc1\uff1b"
    "\u968f\u540e\u770b\u8fd0\u653e\u626b\u9891\u53ca\u8f93\u5165\u5e45\u5ea6\u53d8\u5316\u5e26\u6765\u7684\u6ce2\u5f62\u7ebf\u7d22\u3002\n\n"
    "\u8bfb\u56fe\u8bf4\u660e\uff1aA/B\u4e3a\u4e00\u9636RC\u6559\u5b66\u6a21\u578b\uff0cR1=16/32 m\u03a9\uff0cC1=2200 F\uff0c"
    "\u77ed\u7a97\u4e0e\u957f\u7a97\u5750\u6807\u5c3a\u5ea6\u4e0d\u540c\u3002\u8fd0\u653e\u4e3a\u7b80\u5316\u6a21\u578b\uff1a"
    "10 kHz\uff0c\u8f93\u5165\u5cf0\u503c2 V/50 mV\uff0cSR=0.05 V/\u03bcs\uff08\u6a21\u578b\u503c\uff09\u3002"
    "\u524a\u9876\u4ec5\u4e3a\u6392\u67e5\u793a\u610f\uff0c\u9700\u7ed3\u5408\u5668\u4ef6\u6761\u4ef6\u4e0e\u5b9e\u6d4b\u786e\u8ba4\u3002\n\n"
    "\u7ed8\u5236\u6d41\u7a0b\u53c2\u8003 srt-whiteboard-animation\uff08MIT\uff09\u3002"
)


def api_json(url: str, cookies: str, *, data: bytes | None = None, content_type: str | None = None) -> dict:
    headers = {
        "Cookie": cookies,
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131.0 Safari/537.36",
        "Referer": "https://member.bilibili.com/platform/upload-manager/article",
        "Origin": "https://member.bilibili.com",
        "Content-Type": content_type or ("application/json; charset=utf-8" if data is not None else "application/json"),
    }
    with urlopen(Request(url, data=data, headers=headers), timeout=30) as response:
        result = json.load(response)
    if result.get("code") != 0:
        raise RuntimeError(f"Bilibili API failed with code={result.get('code')}: {result.get('message')}")
    return result


def main() -> None:
    submission_path = ROOT / "submission.json"
    result_path = ROOT / "publication-result.json"
    submission = json.loads(submission_path.read_text(encoding="utf-8", errors="replace"))
    publication = json.loads(result_path.read_text(encoding="utf-8-sig"))
    markdown = (ROOT / "submission.md").read_text(encoding="utf-8-sig")

    title_match = re.search(r"^- 标题：(.+)$", markdown, re.MULTILINE)
    desc_match = re.search(r"## 简介\s*\n\s*(.*?)\s*\n\s*## ", markdown, re.DOTALL)
    if not title_match or not desc_match:
        raise RuntimeError("Could not extract title/description from the reviewed submission notes.")
    title = title_match.group(1).strip()
    prior_description = desc_match.group(1).strip()
    description = PUBLISHED_DESCRIPTION
    tags = submission.get("tags")
    if title != EXPECTED_TITLE or tags != EXPECTED_TAGS or "\ufffd" in description:
        raise RuntimeError("Local title, tags, or description do not match the reviewed package.")
    if len(description) > 250 or publication.get("bvid") != EXPECTED_BVID:
        raise RuntimeError("Description length or publication identity check failed.")

    cover_path = ROOT / submission["cover"]
    cover_bytes = cover_path.read_bytes()
    if hashlib.sha256(cover_bytes).hexdigest() != submission.get("cover_sha256"):
        raise RuntimeError("Local approved cover hash does not match submission.json.")
    with Image.open(cover_path) as image:
        if image.size != (1920, 1080):
            raise RuntimeError(f"Unexpected cover dimensions: {image.size}")
        jpeg = io.BytesIO()
        image.convert("RGB").save(jpeg, format="JPEG", quality=94, optimize=True)
    encoded_cover = "data:image/jpeg;base64," + base64.b64encode(jpeg.getvalue()).decode("ascii")

    login = json.loads(COOKIE_FILE.read_text(encoding="utf-8-sig"))
    cookies = "; ".join(f"{item['name']}={item['value']}" for item in login["cookie_info"]["cookies"])
    csrf = next(item["value"] for item in login["cookie_info"]["cookies"] if item["name"] == "bili_jct")
    access_key = login["token_info"]["access_token"]
    detail_url = f"https://member.bilibili.com/x/client/archive/view?aid=117708393814121&access_key={access_key}"
    detail = api_json(detail_url, cookies)["data"]
    archive = detail["archive"]
    if archive.get("bvid") != EXPECTED_BVID or archive.get("title") != EXPECTED_TITLE:
        raise RuntimeError("Published archive identity/title changed; refusing to modify it.")
    if (archive.get("tag") not in ("", ",".join(tags))
            or archive.get("desc") not in (EXPECTED_OLD_DESC, prior_description[:250], description)
            or archive.get("cover") not in (EXPECTED_OLD_COVER, EXPECTED_CURRENT_COVER)):
        raise RuntimeError("Published metadata changed since review; refusing to overwrite concurrent edits.")
    videos = detail.get("videos") or []
    if len(videos) != 1 or not videos[0].get("cid"):
        raise RuntimeError("Video list changed; refusing to edit an unexpected archive.")

    cover_url = archive.get("cover")
    if cover_url == EXPECTED_OLD_COVER:
        cover_form = urlencode({"cover": encoded_cover, "csrf": csrf}).encode("utf-8")
        cover_response = api_json(
            "https://member.bilibili.com/x/vu/web/cover/up",
            cookies,
            data=cover_form,
            content_type="application/x-www-form-urlencoded",
        )
        cover_url = cover_response["data"]["url"]
    if not cover_url.startswith(("https://", "http://")):
        raise RuntimeError("Bilibili returned an unexpected cover URL.")
    cover_request = Request(cover_url, headers={
        "Referer": "https://www.bilibili.com/",
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131.0 Safari/537.36",
    })
    with urlopen(cover_request, timeout=30) as response:
        platform_cover_bytes = response.read()
    with Image.open(io.BytesIO(platform_cover_bytes)) as platform_cover:
        if abs(platform_cover.width / platform_cover.height - 16 / 9) > 0.02:
            raise RuntimeError(f"Uploaded cover has an unexpected aspect ratio: {platform_cover.size}")
        reference = Image.open(cover_path).convert("RGB").resize(platform_cover.size, Image.Resampling.LANCZOS)
        candidate = platform_cover.convert("RGB")
        mean_pixel_difference = sum(ImageStat.Stat(ImageChops.difference(reference, candidate)).mean) / 3
        if mean_pixel_difference > 18:
            raise RuntimeError(f"Uploaded cover differs from approved source (mean pixel delta {mean_pixel_difference:.2f}).")

    studio = dict(archive)
    studio.pop("limited_free", None)
    studio["videos"] = videos
    studio["title"] = title
    studio["desc"] = description
    studio["tag"] = ",".join(tags)
    studio["cover"] = cover_url
    edit_url = f"https://member.bilibili.com/x/vu/web/edit?t={int(time.time() * 1000)}&csrf={csrf}"
    api_json(edit_url, cookies, data=json.dumps(studio, ensure_ascii=False).encode("utf-8"))

    verified = api_json(detail_url, cookies)["data"]
    final_archive = verified["archive"]
    expected_tag_string = ",".join(tags)
    if (final_archive.get("title") != title or final_archive.get("desc") != description
            or final_archive.get("tag") != expected_tag_string or final_archive.get("cover") != cover_url):
        raise RuntimeError("Bilibili accepted the edit but read-back verification did not match.")

    submission["title"] = title
    submission["description"] = description
    submission["tags"] = tags
    submission["category"] = "科学科普"
    submission_path.write_text(json.dumps(submission, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    publication["title"] = title
    publication["cover"] = cover_url
    publication["description_sha256"] = hashlib.sha256(description.encode("utf-8")).hexdigest()
    publication["tags"] = tags
    publication["metadata_verified_at_utc"] = datetime.now(timezone.utc).isoformat()
    publication["platform_checks"] = list(publication.get("platform_checks", [])) + [
        "Bilibili archive edit read-back: full description, all 10 tags, and uploaded approved cover",
        "cover compared against approved 1920x1080 source image",
    ]
    result_path.write_text(json.dumps(publication, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(json.dumps({
        "bvid": EXPECTED_BVID,
        "title_verified": final_archive.get("title") == title,
        "description_characters": len(description),
        "tags_verified": final_archive.get("tag") == expected_tag_string,
        "tag_count": len(tags),
        "cover": cover_url,
        "cover_dimensions": [1920, 1080],
        "platform_cover_mean_pixel_delta": round(mean_pixel_difference, 3),
        "video_count_unchanged": len(verified.get("videos", [])) == len(videos),
        "metadata_verified_at_utc": publication["metadata_verified_at_utc"],
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
