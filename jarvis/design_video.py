"""Video sections: a fast, privacy-friendly YouTube or Vimeo player for a business website ("Watch us at work").

make_video_section turns 1 to 3 YouTube or Vimeo links into a paste-in HTML block in the brand colour. Normal embeds
load about a megabyte of player code and set tracking cookies before anyone presses play, which slows the page and
needs cookie consent. This block instead shows only a still picture with a big brand-colour play button inside the
frame (using the iframe "srcdoc" trick, so no extra JavaScript is needed); the real player loads from YouTube's
no-cookie address (or Vimeo with Do Not Track) only when someone presses play, and then starts straight away. YouTube
Shorts are shown upright (9:16), other videos 16:9. Each video gets a title for screen readers, an optional caption and
an optional link to a transcript, frames sit side by side on a laptop and stack on a phone, and every colour pair
passes WCAG AA. Saves video.html and video-preview.html in Kinetic Web Designs/<name>/web.
"""

import html
import re

import memory
from config import Settings
from design_contrast import AA, colour, fix, ratio
from design_extract import FOLDER
from design_palette import on

NAMES = {"make_video_section"}
MAX_VIDEOS = 3
YT = re.compile(r"^https://(?:www\.|m\.)?(?:youtube\.com/(?:watch\?(?:.*&)?v=|shorts/|embed/|live/)|youtu\.be/)"
                r"([A-Za-z0-9_-]{11})(?:[?&#/].*)?$")
VIMEO = re.compile(r"^https://(?:www\.|player\.)?vimeo\.com/(?:video/)?(\d{5,12})(?:[?#/].*)?$")
SRC = re.compile(r"^(https://[^\s\"'<>]+|/[^\s\"'<>]+)$")
LINK = re.compile(r"^(https://[^\s\"'<>]+|/[^\s\"'<>]*)$")


def parse(url: str) -> dict:
    """Work out the service, video id, player address and shape from a share link."""
    m = YT.match(url)
    if m:
        vid = m.group(1)
        return {"service": "youtube", "id": vid, "upright": "/shorts/" in url,
                "player": f"https://www.youtube-nocookie.com/embed/{vid}?autoplay=1&rel=0",
                "thumb": f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg"}
    m = VIMEO.match(url)
    if m:
        vid = m.group(1)
        return {"service": "vimeo", "id": vid, "upright": False,
                "player": f"https://player.vimeo.com/video/{vid}?autoplay=1&dnt=1", "thumb": ""}
    raise ValueError(f"'{url[:60]}' isn't a YouTube or Vimeo link I can use; paste the share link, e.g. "
                     "https://youtu.be/... or https://vimeo.com/123456789.")


def inner(v: dict, btn: str, btn_on: str) -> str:
    """The tiny page shown inside the frame before play: the still, a play button and the real player link."""
    e = html.escape
    return (
        "<style>*{margin:0;padding:0}html,body{height:100%;overflow:hidden;background:#000}"
        "a{position:absolute;inset:0;display:grid;place-items:center;text-decoration:none}"
        "img{position:absolute;inset:0;width:100%;height:100%;object-fit:cover}"
        f"span{{position:relative;width:76px;height:76px;border-radius:50%;background:{btn};display:grid;"
        "place-items:center;box-shadow:0 8px 30px rgb(0 0 0/.35);transition:transform .2s}"
        f"span::after{{content:'';margin-left:6px;border-style:solid;border-width:14px 0 14px 22px;"
        f"border-color:transparent transparent transparent {btn_on}}}"
        "a:hover span,a:focus-visible span{transform:scale(1.08)}"
        f"a:focus-visible{{outline:4px solid {btn_on};outline-offset:-8px}}</style>"
        f'<a href="{e(v["player"])}" aria-label="Play video: {e(v["title"])}">'
        f'<img src="{e(v["poster"])}" alt=""><span></span></a>')


def frame(v: dict, btn: str, btn_on: str) -> str:
    e = html.escape
    ratio_css = "9 / 16" if v["upright"] else "16 / 9"
    caption = f'\n    <figcaption>{e(v["caption"])}' if v["caption"] else ""
    if v["transcript"]:
        words = f' <a href="{e(v["transcript"])}">Read the transcript</a>'
        caption = (caption + words) if caption else f"\n    <figcaption>{words.strip()}"
    if caption:
        caption += "</figcaption>"
    return f"""  <figure class="vd-item{' vd-upright' if v['upright'] else ''}">
    <div class="vd-frame" style="aspect-ratio:{ratio_css}">
      <iframe title="{e(v["title"])}" src="{e(v["player"])}" srcdoc="{e(inner(v, btn, btn_on))}"
              loading="lazy" allow="autoplay; encrypted-media; picture-in-picture; fullscreen"
              allowfullscreen referrerpolicy="strict-origin-when-cross-origin"></iframe>
    </div>{caption}
  </figure>"""


def block(d: dict) -> str:
    e = html.escape
    brand = d["brand"]
    btn = brand if ratio(on(brand), brand) >= AA else fix(brand, on(brand), AA)
    accent = brand if ratio(brand, "#ffffff") >= AA else fix(brand, "#ffffff", AA)
    n = len(d["videos"])
    all_upright = all(v["upright"] for v in d["videos"])
    width = 60 if n == 1 and not all_upright else 24 * n + 4 if all_upright else 72
    frames = "\n".join(frame(v, btn, on(btn)) for v in d["videos"])
    intro = f'\n  <p class="vd-intro">{e(d["intro"])}</p>' if d["intro"] else ""
    return f"""<!-- Video for {e(d["name"])}: paste this block where the video should show. -->
<section class="videos" aria-labelledby="vd-title" style="--vd-accent:{accent}">
  <style>
    .videos {{ font-family: system-ui, -apple-system, "Segoe UI", Roboto, sans-serif; color: #18181b;
              max-width: {width}rem; margin: 0 auto; padding: 0 1rem; }}
    .videos h2 {{ text-align: center; font-size: clamp(1.75rem, 4.5vw, 2.5rem); margin: 0 0 .5rem;
                 text-wrap: balance; }}
    .vd-intro {{ text-align: center; color: #52525b; margin: 0 auto; max-width: 40rem; line-height: 1.6; }}
    .vd-grid {{ margin-top: 2rem; display: flex; flex-wrap: wrap; gap: 1.5rem; justify-content: center; }}
    .vd-item {{ margin: 0; flex: 1 1 18rem; max-width: 100%; }}
    .vd-upright {{ flex: 0 1 20rem; }}
    .vd-frame {{ position: relative; width: 100%; border-radius: 1.25rem; overflow: hidden; background: #000;
                box-shadow: 0 18px 45px rgb(0 0 0 / .16); }}
    .vd-frame iframe {{ position: absolute; inset: 0; width: 100%; height: 100%; border: 0; }}
    .vd-item figcaption {{ margin-top: .75rem; text-align: center; color: #3f3f46; line-height: 1.5; }}
    .vd-item figcaption a {{ color: var(--vd-accent); font-weight: 700; }}
    .vd-item a:focus-visible {{ outline: 3px solid var(--vd-accent); outline-offset: 3px; border-radius: 4px; }}
  </style>
  <h2 id="vd-title">{e(d["title"])}</h2>{intro}
  <div class="vd-grid">
{frames}
  </div>
</section>
"""


def run(settings: Settings, args: dict) -> str:
    clean = lambda v: " ".join(str(v or "").split())  # noqa: E731
    name = clean(args.get("name"))
    if not name:
        raise ValueError("Give the business name for the video section.")
    brand = colour(args.get("colour") or "")
    raw = args.get("videos") or []
    if isinstance(raw, (str, dict)):
        raw = [raw]
    if not isinstance(raw, list) or not 1 <= len(raw) <= MAX_VIDEOS:
        raise ValueError(f"Give 1 to {MAX_VIDEOS} videos.")
    videos = []
    for i, item in enumerate(raw, 1):
        item = item if isinstance(item, dict) else {"url": item}
        v = parse(clean(item.get("url")))
        title = clean(item.get("title"))[:100]
        if not title:
            raise ValueError(f"Give video {i} a short title (what it shows), e.g. 'Fitting a new kitchen in a day'.")
        poster = clean(item.get("poster")) or v["thumb"]
        if not poster:
            raise ValueError(f"Vimeo video {i} needs a poster picture (https:// or /img/...); Vimeo doesn't share "
                             "one without an account key.")
        if not SRC.match(poster):
            raise ValueError(f"Give video {i}'s poster as a https:// address or a site path like /img/still.webp.")
        transcript = clean(item.get("transcript"))
        if transcript and not LINK.match(transcript):
            raise ValueError(f"Give video {i}'s transcript as https://... or a site path like /transcript.")
        caption = clean(item.get("caption"))
        if len(caption) > 120:
            raise ValueError(f"Keep video {i}'s caption under 120 letters.")
        videos.append({**v, "title": title, "poster": poster, "transcript": transcript, "caption": caption})
    d = {"name": name, "brand": brand, "videos": videos, "title": clean(args.get("title"))[:80] or "See us at work",
         "intro": clean(args.get("intro"))[:240]}
    code = block(d)
    preview = (f"<!doctype html>\n<html lang=\"en\">\n<head>\n<meta charset=\"utf-8\">\n<meta name=\"viewport\" "
               f"content=\"width=device-width, initial-scale=1\">\n<title>{html.escape(name)} | Video</title>\n"
               "</head>\n<body style=\"margin:0;padding:56px 0;background:#fff\">\n" + code + "</body>\n</html>\n")
    (memory.root(settings) / FOLDER).mkdir(parents=True, exist_ok=True)
    path = memory.folder(settings, f"{FOLDER}/{memory.safe_name(name, 'folder name')}/web", create=True)
    (path / "video.html").write_text(code, encoding="utf-8")
    (path / "video-preview.html").write_text(preview, encoding="utf-8")
    where = path.relative_to(memory.root(settings)).as_posix()
    tips = []
    if not any(v["transcript"] for v in videos):
        tips.append("Add captions on YouTube or Vimeo, or a transcript link, so people who can't listen can follow.")
    word = "video" if len(videos) == 1 else "videos"
    return (f"Made a video section for {name} with {len(videos)} {word} in {where}: video.html to paste into the page "
            "and video-preview.html to check it. Only a still picture loads until someone presses play, so the page "
            "stays fast and no YouTube cookies are set before then. " + " ".join(tips)).strip()


def tool_definitions() -> list[dict]:
    return [{
        "name": "make_video_section",
        "description": "Make a paste-in video section for a website in the brand colour from 1-3 YouTube (incl. "
                       "Shorts) or Vimeo links: a still picture with a big play button that loads the real player "
                       "only when pressed (fast page, no tracking cookies before play), with a title, optional "
                       "caption and transcript link. Side by side on laptops, stacked on phones, no extra "
                       "JavaScript. Saves video.html and a preview in Kinetic Web Designs/<name>/web. Answer in "
                       "plain words.",
        "input_schema": {
            "type": "object",
            "properties": {
                "name": {"type": "string", "description": "Business name (the folder)."},
                "colour": {"type": "string", "description": "Brand colour, e.g. '#c2410c'."},
                "title": {"type": "string", "description": "Heading (default 'See us at work')."},
                "intro": {"type": "string"},
                "videos": {"type": "array", "description": "1-3 videos.", "items": {
                    "type": "object", "properties": {
                        "url": {"type": "string", "description": "YouTube or Vimeo share link."},
                        "title": {"type": "string", "description": "What the video shows."},
                        "poster": {"type": "string", "description": "Still picture (needed for Vimeo)."},
                        "caption": {"type": "string"},
                        "transcript": {"type": "string", "description": "Optional transcript page link."}},
                    "required": ["url", "title"]}},
            },
            "required": ["name", "colour", "videos"],
            "additionalProperties": False,
        },
    }]


async def run_tool(name: str, args: dict, settings: Settings, http=None) -> str:
    try:
        return run(settings, args)
    except (TypeError, ValueError) as e:
        return str(e)
