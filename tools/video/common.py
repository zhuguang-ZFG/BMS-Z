"""视频系列的公共件：路径、ffmpeg 入口、字体、画幅几何、缓存键。

不画界面、不做决策——只把「这台机器上到底有什么」钉成一份，其余模块都从这里取，
免得 capture / compose / assemble 三家各自拼一遍路径然后拼出三个不同的缓存目录。
"""

from __future__ import annotations

import functools
import hashlib
import json
import os
import shutil
import subprocess
import wave
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import numpy as np
    from numpy.typing import NDArray

ROOT = Path(__file__).resolve().parents[2]
ASSETS = ROOT / "docs" / "circuits" / "assets"

# 产物全在 media/ 下（.gitignore 已排除）。MP4 与帧是可重算的派生物，入库会把仓库压垮。
MEDIA = ROOT / "media" / "video"
WORK = MEDIA / "work"
CLIPS = WORK / "clips"
TTS = WORK / "tts"
AUDIO = WORK / "audio"
EPISODES = WORK / "episodes"
OUT = MEDIA / "out"

FPS = 30
SAMPLE_RATE = 48000

VOICE_NAMES = {
    "teacher": "zh-CN-XiaoxiaoNeural",
    "guest": "zh-CN-YunxiNeural",
    "announcer": "zh-CN-XiaoyiNeural",
}
# 断网兜底：本机装了的离线语音。音质降级，但系列不能因为一个在线服务就断更。
SAPI_NAMES = {
    "teacher": "Microsoft Huihui Desktop",
    "guest": "Microsoft Huihui Desktop",
    "announcer": "Microsoft Huihui Desktop",
}

# 视频统一走站点动画的深色套色：白色动画与近黑卡片交替会整屏闪烁。
# 主题进入 clip 缓存键；改主题后绝不能静默复用上一套帧。
VIDEO_THEME = "dark"
VIDEO_BG = "#0d1117"
# clip 捕获超采样倍数：capture 按图区 2× 截图编码，compose 缩回贴入。暗底细字行在
# yuv420p 4:2:0 下会产生贯穿文字宽度的 chroma bleed 色带（编码参数/444/full-range
# 均无效，已实测），bleed 宽度固定为 1 个 chroma 行，分辨率翻倍后缩回即宽度减半。
CLIP_SS = 2
INK = (13, 17, 23)          # .bg 深色 #0d1117
INK_PANEL = (22, 27, 34)    # .panel 深色
TXT = (230, 237, 243)       # .txt 深色
SMALL = (139, 148, 158)     # .small 深色
EDGE = (48, 54, 61)         # .panel 边
TONES = {
    "": TXT,
    "hi": (68, 147, 248),   # .hi
    "warn": (255, 123, 114),  # .warn
    "ok": (63, 185, 80),    # .ok
    "gold": (210, 153, 34),  # .gold（只给字，不给线）
    "small": SMALL,         # .small：次要行，比如"平均 1.96"这种要被比下去的数
}

# 封面与字幕高亮用的强调色：成片基础皮肤不动（INK/面板/EDGE），这两种亮色只出现在
# 字幕关键词与封面上。封面需要第一眼抓人，视频画面仍守住深底低饱和的克制。
ACCENTS = {
    "cyan": (34, 211, 238),
    "amber": (251, 191, 36),
    "pink": (244, 114, 182),
}

# 环境光背景：INK 底 + 内容区上方一盏极弱的冷光 + 四角收暗。高级感的来源是克制——
# 光只比底色亮几度（峰值蓝 +10），绝不能碰字幕与面板的对比度；暗角最低守住 L≥9
# （audit 黑帧门 L<8）。clip 捕获不变：compose 贴 clip 时用 2px 羽化边，flat INK 的
# clip 画布与带光的背景不接缝。
_BG_CACHE: dict = {}
_FEATHER_CACHE: dict = {}


def video_bg(geo):
    """整帧底图（每画幅缓存一份）。光心在内容区上 1/3，避开字幕带。"""
    img = _BG_CACHE.get(geo.key)
    if img is not None:
        return img
    import numpy as np
    from PIL import Image

    w, h = geo.w, geo.h
    yy, xx = np.mgrid[0:h, 0:w].astype("float32")
    d2 = ((xx - w * 0.5) / (w * 0.72)) ** 2 + ((yy - h * 0.34) / (h * 0.6)) ** 2
    glow = np.exp(-d2)
    base = np.empty((h, w, 3), dtype="float32")
    base[:] = np.array(INK, dtype="float32")
    base[..., 0] += glow * 2
    base[..., 1] += glow * 5
    base[..., 2] += glow * 10
    # 第二盏极弱的暖光打在内容区右下角：双色调让画面不再单色。峰值 +5/+2，克制。
    d2w = ((xx - w * 0.82) / (w * 0.55)) ** 2 + ((yy - h * 0.72) / (h * 0.5)) ** 2
    warm = np.exp(-d2w)
    base[..., 0] += warm * 5
    base[..., 1] += warm * 2
    vd2 = ((xx - w / 2) / (w * 0.78)) ** 2 + ((yy - h / 2) / (h * 0.78)) ** 2
    base *= (1.0 - 0.14 * np.clip(vd2 - 0.35, 0, 1))[..., None]
    img = Image.fromarray(np.clip(base, 9, 255).astype("uint8"), "RGB")
    _BG_CACHE[geo.key] = img
    return img


def feather_mask(w: int, h: int, px: int = 2):
    """贴 clip 用的羽化矩形蒙版：边缘 px 像素从 0 渐变到 255，把 flat INK 的 clip
    画布融进带环境光的帧背景（不羽化会露出一条 10/255 的暗框）。"""
    m = _FEATHER_CACHE.get((w, h, px))
    if m is not None:
        return m
    import numpy as np
    from PIL import Image

    yy, xx = np.mgrid[0:h, 0:w].astype("float32")
    d = np.minimum(np.minimum(xx, w - 1 - xx), np.minimum(yy, h - 1 - yy))
    a = np.clip(d / px, 0, 1) * 255
    m = Image.fromarray(a.astype("uint8"), "L")
    _FEATHER_CACHE[(w, h, px)] = m
    return m



class Geometry:
    """一个画幅的全部版面尺寸。带子高度是量出来的，不是凑的：竖屏底部要躲开抖音的
    点赞/评论图标与文案折叠区，横屏底部要装得下两行 40 px 字幕。"""

    def __init__(self, key: str, w: int, h: int, top: int, bottom: int, split_at: float):
        self.key = key
        self.w = w
        self.h = h
        self.top = top
        self.bottom = bottom
        self.pad = 40 if w < h else 56
        self.split_at = split_at

    @property
    def content_y(self) -> int:
        return self.top

    @property
    def content_h(self) -> int:
        return self.h - self.top - self.bottom

    @property
    def content_w(self) -> int:
        return self.w - 2 * self.pad

    def figure_box(self, layout: str) -> tuple[int, int, int, int]:
        """图区外框 (x, y, w, h)，w/h 已取偶（yuv420p 要求偶数尺寸）。

        注意图区给的是**整个内容框**，而 SVG 按默认 `preserveAspectRatio="xMidYMid meet"`
        等比渲染——viewBox 比例（ep02 用到的 0.93–1.60）与图区比例（横 2.398 / 竖 0.926）
        差一大截，所以图画实际只占其中一部分：ep02 实测横屏占宽 38–63%
        （series-parallel-pack 43%、thermal-runaway 38%、cell-inconsistency-barrel 39%）、
        竖屏占高 53–95%（imbalance-balance-window 53%、series-parallel-pack 80%），
        居中排布，余下是页面底色（INK，与成片背景同色所以看不出边界）。

        这是**已证实的源材料特征，不是 bug**：要填满就得拉伸（失真）或裁切（丢内容），
        或重绘 150 张 SVG 的 viewBox——三条都越界。真要改，先决定"图更大"和"图完整"
        哪个优先，再动 capture 的视口尺寸。
        """
        cw, ch = self.content_w, self.content_h
        if layout == "split":
            if self.portrait:
                fw, fh = _even(cw), _even(int(ch * 0.62))
                return self.pad, self.content_y, fw, fh
            fw = _even(int(cw * 0.5))
            return self.pad, self.content_y, fw, _even(ch)
        return self.pad, self.content_y, _even(cw), _even(ch)

    def figure_rect(self, layout: str, ratio: float | None) -> tuple[int, int, int, int]:
        """按 viewBox 比例缩放进图区并居中——capture 就按这个尺寸截，compose 直接贴。"""
        x, y, bw, bh = self.figure_box(layout)
        if ratio:
            fw, fh = bw, _even(int(bw / ratio))
            if fh > bh:
                fh = bh
                fw = _even(int(bh * ratio))
            x += (bw - fw) // 2
            y += (bh - fh) // 2
            return x, y, _even(fw), fh
        return x, y, bw, bh

    def text_box(self, layout: str) -> tuple[int, int, int, int]:
        cw, ch = self.content_w, self.content_h
        if layout == "split":
            if self.portrait:
                return self.pad, self.content_y + _even(int(ch * 0.62)), cw, _even(int(ch * 0.38))
            fx, fy, fw, fh = self.figure_box("split")
            return fx + fw + 56, fy, _even(int(cw * 0.44)), fh
        return self.pad, self.h - self.bottom + 24, cw, self.bottom - 48

    @property
    def portrait(self) -> bool:
        return self.h > self.w

    def __repr__(self) -> str:
        return f"Geometry({self.key} {self.w}x{self.h})"


def _even(v: int) -> int:
    return int(v) // 2 * 2


ASPECTS = {
    "16x9": Geometry("16x9", 1920, 1080, top=118, bottom=208, split_at=0.5),
    "9x16": Geometry("9x16", 1080, 1920, top=250, bottom=590, split_at=0.62),
}


def ensure_dirs() -> None:
    for d in (MEDIA, WORK, CLIPS, TTS, AUDIO, EPISODES, OUT, ROOT / ".local"):
        d.mkdir(parents=True, exist_ok=True)



def svg_source(svg: str) -> Path:
    """机制动画迁到逐帧手绘序列后，旧几何源移进了 assets/archive/。

    微课仍按几何动画出片（光栅序列的视频化是另一件事），所以统一「活目录优先、
    归档回落、都没有才抛错」；capture 与 spec 共用，避免一处回落一处直取。
    """
    for candidate in (ASSETS / svg, ASSETS / "archive" / svg):
        if candidate.exists():
            return candidate
    raise FileNotFoundError(f"找不到动画源：{svg}（assets/ 与 assets/archive/ 都没有）")

def svg_ratio(svg_path: Path) -> float | None:
    """根 viewBox 的宽高比。画幅按它把图缩放进图区：不缩的话一张 800×500 的图塞进
    1000×1080 的竖屏图区，浏览器自己 meet 一下就在上下各留 200 多 px 白，看着像漏了一块。"""
    import xml.etree.ElementTree as ET

    vb = (ET.fromstring(svg_path.read_text(encoding="utf-8")).get("viewBox") or "").split()
    if len(vb) != 4:
        return None
    w, h = float(vb[2]), float(vb[3])
    return w / h if h else None


def clip_paths(svg: str, w: int, h: int, fps: int = FPS, theme: str = VIDEO_THEME) -> tuple[Path, Path]:
    """clip 与元数据。缓存键含尺寸、帧率和主题；少一维就会复用错误的帧。"""
    mp4 = CLIPS / f"{svg.removesuffix('.svg')}@{w}x{h}_{fps}fps-{theme}.mp4"
    return mp4, mp4.with_suffix(".json")


@functools.lru_cache(maxsize=1)
def ffmpeg_exe() -> str:
    """系统没有 ffmpeg，用 imageio-ffmpeg 自带的那一个（V1）。"""
    import imageio_ffmpeg

    exe = imageio_ffmpeg.get_ffmpeg_exe()
    if not os.path.exists(exe):
        raise FileNotFoundError(f"imageio-ffmpeg 指向的 ffmpeg 不存在：{exe}")
    return exe


def run(cmd: list[str], *, cwd: Path | None = None, check: bool = True) -> str:
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if check and r.returncode != 0:
        raise RuntimeError(f"命令失败（退出码 {r.returncode}）：{' '.join(str(c) for c in cmd[:6])} …\n{r.stderr[-2000:]}")
    return r.stdout + r.stderr


def ff(*args: str, check: bool = True) -> str:
    return run([ffmpeg_exe(), "-hide_banner", "-y", *args], check=check)


def wav_duration(path: Path) -> float:
    with wave.open(str(path), "rb") as w:
        return w.getnframes() / w.getframerate()


def read_wav(path: Path) -> tuple[NDArray[np.float32], int]:
    """stdlib wave → float32 numpy (n, ch)。不引 soundfile/librosa，仓库的依赖面要保持小。"""
    import numpy as np

    with wave.open(str(path), "rb") as w:
        n, ch, sr, width = w.getnframes(), w.getnchannels(), w.getframerate(), w.getsampwidth()
        raw = w.readframes(n)
    if width != 2:
        raise ValueError(f"只支持 16 bit PCM，{path} 是 {width * 8} bit")
    a = np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768.0
    return a.reshape(-1, ch) if ch > 1 else a.reshape(-1, 1), sr


def write_wav(path: Path, samples, sr: int = SAMPLE_RATE) -> None:
    import numpy as np

    a = np.asarray(samples, dtype=np.float32)
    if a.ndim == 1:
        a = a.reshape(-1, 1)
    clipped = np.clip(a, -1.0, 1.0)
    data = (clipped * 32767.0).astype("<i2").tobytes()
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(a.shape[1])
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(data)


def trim_silence(path: Path, thr_rel: float = 0.02, lead: float = 0.010,
                 tail: float = 0.030) -> float:
    """就地削掉语音容器自带的首尾静音，返回削掉的秒数；削干净了返回 0，所以可以反复跑。

    edge-tts 给的是 mp3，解成 PCM 后头尾各带一段填充：ep02 的 74 条实测**首 170–200 ms、
    尾 520–845 ms**，合计 54.8 s。不削有两笔账对不上——画面在 beat 的 start 那一帧就切，
    话却晚 0.18 s 出口；分镜写 gap=0.30 s，听感却是 1.03 s 的空白。时长表必须由削完的
    语音来量，否则整条流水线跟着一起长。
    阈值按峰值的相对值取（不是绝对 0.01）：轻读的短句绝对幅度小，绝对阈值会把首字削掉。
    """
    import numpy as np

    a, sr = read_wav(path)
    x = np.asarray(a, dtype=np.float32)
    peak = float(np.max(np.abs(x))) if x.size else 0.0
    if peak <= 0.0:
        return 0.0
    active = np.nonzero(np.max(np.abs(x), axis=1) > thr_rel * peak)[0]
    if active.size == 0:
        return 0.0
    i0 = max(0, int(active[0]) - int(lead * sr))
    i1 = min(x.shape[0], int(active[-1]) + int(tail * sr) + 1)
    if i0 == 0 and i1 == x.shape[0]:
        return 0.0
    tmp = path.with_name(path.stem + ".trim.wav")
    write_wav(tmp, x[i0:i1], sr)
    tmp.replace(path)
    return (x.shape[0] - (i1 - i0)) / sr


def sha(*parts: object) -> str:
    h = hashlib.sha256()
    for p in parts:
        h.update(str(p).encode("utf-8"))
        h.update(b"\x00")
    return h.hexdigest()[:20]


def voice_cache_key(text: str, voice: str, rate: str, engine: str) -> str:
    if engine == 'kokoro':
        import kokoro_voice
        import circuit_pronunciation as terms
        extra = (terms.VERSION,) if terms.TOKENS.search(text) else ()
        return sha(text, voice, rate, engine, *kokoro_voice.cache_identity(voice), *extra)
    if engine == "sapi":
        # Old SAPI recordings used the Windows default voice, not the selected one.
        return sha(text, voice, rate, engine, SAPI_NAMES[voice], "explicit-voice-v1")
    return sha(text, voice, rate, engine)


def load_json(path: Path, default=None):
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def save_json(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2, sort_keys=False) + "\n", encoding="utf-8")


def font_source(kind: str) -> tuple[Path, int]:
    """Keep Windows artwork fonts, with explicit Chinese-capable Linux fallbacks."""
    table = {
        "title": ("msyhbd.ttc", "NotoSansCJK-Bold.ttc"),
        "bold": ("msyhbd.ttc", "NotoSansCJK-Bold.ttc"),
        "text": ("msyh.ttc", "NotoSansCJK-Regular.ttc"),
        "mono": ("consola.ttf", "DejaVuSansMono.ttf"),
        "hei": ("simhei.ttf", "NotoSansCJK-Regular.ttc"),
        "handwriting": ("simkai.ttf", "NotoSerifCJK-Regular.ttc"),
    }
    windows_name, linux_name = table[kind]
    linux_dir = ("/usr/share/fonts/truetype/dejavu" if kind == "mono"
                 else "/usr/share/fonts/opentype/noto")
    # Noto CJK TTC face 2 is Simplified Chinese; the default face is Japanese.
    for path, index in ((Path("C:/Windows/Fonts") / windows_name, 0),
                        (Path(linux_dir) / linux_name, 0 if kind == "mono" else 2)):
        if path.is_file():
            return path, index
    raise FileNotFoundError(
        f"No font for {kind!r}; install fonts-noto-cjk and fonts-dejavu-core on Linux"
    )


@functools.lru_cache(maxsize=64)
def font(kind: str, size: int):
    from PIL import ImageFont

    path, index = font_source(kind)
    return ImageFont.truetype(str(path), size, index=index)


def have_tmp_disk(path: Path, need_mb: int) -> None:
    free = shutil.disk_usage(str(path.parent if path.parent.exists() else path)).free / 1e6
    if free < need_mb:
        raise RuntimeError(f"{path} 所在盘只剩 {free:.0f} MB，至少需要 {need_mb} MB")


def rel(p: Path) -> str:
    try:
        return str(p.relative_to(ROOT))
    except ValueError:
        return str(p)
