"""Before and after sliders: drag across a photo to see a job before and after (a painted room, a fresh cut).

make_before_after turns 1 to 6 pairs of photos into a paste-in HTML block in the brand colour. Each pair is one frame:
the "after" photo fills it and the "before" photo sits on top, cut off at a brand-colour line with a round handle that
people drag left and right (mouse, finger or the arrow keys, because the handle is a real range slider labelled "Show
more of the before photo"). "Before" and "After" tags sit in the corners, an optional caption goes under each frame,
and the frames sit up to three across on a laptop and one across on a phone. Photos lazy-load with their size set and
need alt text. The slider needs one line of inline script per frame; without it the frame still shows half and half.
Only use real photos of the business's own work. Saves compare.html and compare-preview.html in
Kinetic Web Designs/<name>/web.
"""

import html
import re

import memory
from config import Settings
from design_contrast import AA, colour, fix, ratio
from design_extract import FOLDER
from design_palette import on

NAMES = {"make_before_after"}
MIN_PAIRS, MAX_PAIRS = 1, 6
SRC = re.compile(r"^(https://[^\s\"'<>]+|/[^\s\"'<>]+)$")
SHAPES = {"landscape": (4, 3), "square": (1, 1), "portrait": (4, 5)}


def frame(i: int, p: dict, shape: str) -> str:
    e = html.escape
    w, h = SHAPES[shape]
    size = f'width="{w * 300}" height="{h * 300}"'
    caption = f'\n    <figcaption>{e(p["caption"])}</figcaption>' if p["caption"] else ""
    move = "this.parentNode.style.setProperty('--ba-pos',this.value+'%')"
    return f"""  <li>
  <figure class="ba-card">
    <div class="ba-frame" style="--ba-pos:50%">
      <img class="ba-after" src="{e(p["after"])}" alt="After: {e(p["after_alt"])}" {size} loading="lazy"
           decoding="async">
      <img class="ba-before" src="{e(p["before"])}" alt="Before: {e(p["before_alt"])}" {size} loading="lazy"
           decoding="async">
      <span class="ba-tag ba-tag-before" aria-hidden="true">Before</span>
      <span class="ba-tag ba-tag-after" aria-hidden="true">After</span>
      <span class="ba-line" aria-hidden="true"><span class="ba-knob"></span></span>
      <input class="ba-range" type="range" min="0" max="100" value="50" id="ba-{i}"
             aria-label="Show more of the before photo{e(' (' + p['caption'] + ')') if p['caption'] else ''}"
             oninput="{move}">
    </div>{caption}
  </figure>
  </li>"""


def block(d: dict) -> str:
    e = html.escape
    brand = d["brand"]
    line = brand if ratio(on(brand), brand) >= AA else fix(brand, on(brand), AA)
    accent = brand if ratio(brand, "#ffffff") >= AA else fix(brand, "#ffffff", AA)
    n = len(d["pairs"])
    cols = 1 if n == 1 else 2 if n in (2, 4) else 3
    w, h = SHAPES[d["shape"]]
    frames = "\n".join(frame(i, p, d["shape"]) for i, p in enumerate(d["pairs"], 1))
    intro = f'\n  <p class="ba-intro">{e(d["intro"])}</p>' if d["intro"] else ""
    return f"""<!-- Before and after for {e(d["name"])}: paste this block where the work should show. -->
<section class="before-after" aria-labelledby="ba-title"
         style="--ba-line:{line};--ba-on:{on(line)};--ba-accent:{accent}">
  <style>
    .before-after {{ font-family: system-ui, -apple-system, "Segoe UI", Roboto, sans-serif; color: #18181b;
                    max-width: {[0, 44, 64, 72][cols]}rem; margin: 0 auto; padding: 0 1rem; }}
    .before-after h2 {{ text-align: center; font-size: clamp(1.75rem, 4.5vw, 2.5rem); margin: 0 0 .5rem;
                       text-wrap: balance; }}
    .ba-intro {{ text-align: center; color: #52525b; margin: 0 auto 2.25rem; max-width: 40rem; line-height: 1.6; }}
    .ba-grid {{ list-style: none; margin: 0; padding: 0; display: grid; gap: 1.75rem 1.5rem;
               grid-template-columns: repeat({cols}, minmax(0, 1fr)); }}
    .before-after h2 + .ba-grid {{ margin-top: 1.75rem; }}
    .ba-card {{ margin: 0; }}
    .ba-frame {{ position: relative; overflow: hidden; border-radius: 1.25rem; aspect-ratio: {w} / {h};
                background: #e4e4e7; touch-action: pan-y; }}
    .ba-frame img {{ position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; display: block; }}
    .ba-before {{ clip-path: inset(0 calc(100% - var(--ba-pos)) 0 0); }}
    .ba-tag {{ position: absolute; top: .75rem; padding: .3rem .7rem; border-radius: 99px; font-size: .8rem;
              font-weight: 700; letter-spacing: .04em; text-transform: uppercase; background: rgb(0 0 0 / .72);
              color: #fff; pointer-events: none; }}
    .ba-tag-before {{ left: .75rem; }} .ba-tag-after {{ right: .75rem; }}
    .ba-line {{ position: absolute; top: 0; bottom: 0; left: var(--ba-pos); width: 3px; margin-left: -1.5px;
               background: var(--ba-line); box-shadow: 0 0 0 1px rgb(0 0 0 / .15); pointer-events: none; }}
    .ba-knob {{ position: absolute; top: 50%; left: 50%; width: 2.75rem; height: 2.75rem; margin: -1.375rem;
               border-radius: 50%; background: var(--ba-line); box-shadow: 0 4px 14px rgb(0 0 0 / .3); }}
    .ba-knob::before, .ba-knob::after {{ content: ""; position: absolute; top: 50%; width: 0; height: 0;
                                        margin-top: -.4rem; border: .4rem solid transparent; }}
    .ba-knob::before {{ left: .35rem; border-right-color: var(--ba-on); }}
    .ba-knob::after {{ right: .35rem; border-left-color: var(--ba-on); }}
    .ba-range {{ position: absolute; inset: 0; width: 100%; height: 100%; margin: 0; opacity: 0;
                cursor: ew-resize; }}
    .ba-frame:has(.ba-range:focus-visible) {{ outline: 3px solid var(--ba-accent); outline-offset: 3px; }}
    .ba-card figcaption {{ margin-top: .75rem; text-align: center; font-weight: 600; color: #3f3f46; }}
    @media (max-width: 48rem) {{ .ba-grid {{ grid-template-columns: minmax(0, 1fr); max-width: 34rem;
                                             margin: 0 auto; }} }}
  </style>
  <h2 id="ba-title">{e(d["title"])}</h2>{intro}
  <ul class="ba-grid" role="list">
{frames}
  </ul>
</section>
"""


def run(settings: Settings, args: dict) -> str:
    clean = lambda v: " ".join(str(v or "").split())  # noqa: E731
    name = clean(args.get("name"))
    if not name:
        raise ValueError("Give the business name for the before and after section.")
    brand = colour(args.get("colour") or "")
    shape = clean(args.get("shape")) or "landscape"
    if shape not in SHAPES:
        raise ValueError(f"Shape can be {', '.join(SHAPES)}.")
    raw = args.get("pairs") or []
    if not isinstance(raw, list) or not MIN_PAIRS <= len(raw) <= MAX_PAIRS:
        raise ValueError(f"Give {MIN_PAIRS} to {MAX_PAIRS} before and after pairs.")
    pairs = []
    for i, item in enumerate(raw, 1):
        if not isinstance(item, dict):
            raise ValueError(f"Pair {i} needs a before photo and an after photo.")
        before, after = clean(item.get("before")), clean(item.get("after"))
        if not before or not after:
            raise ValueError(f"Pair {i} needs both a before photo and an after photo.")
        for photo in (before, after):
            if not SRC.match(photo):
                raise ValueError(f"Give pair {i}'s photos as https:// addresses or site paths like /img/hall.webp.")
        if before == after:
            raise ValueError(f"Pair {i} uses the same photo twice; the before and after must be different.")
        what = clean(item.get("alt"))
        before_alt = clean(item.get("before_alt")) or what
        after_alt = clean(item.get("after_alt")) or what
        if not before_alt or not after_alt:
            raise ValueError(f"Say what pair {i} shows (alt), e.g. 'hallway with old wallpaper' and 'hallway "
                             "painted sage green', so people who can't see the photos know.")
        caption = clean(item.get("caption"))
        if len(caption) > 80:
            raise ValueError(f"Keep pair {i}'s caption under 80 letters.")
        pairs.append({"before": before, "after": after, "before_alt": before_alt[:150], "after_alt": after_alt[:150],
                      "caption": caption})
    d = {"name": name, "brand": brand, "shape": shape, "pairs": pairs,
         "title": clean(args.get("title"))[:80] or "Before and after", "intro": clean(args.get("intro"))[:240]}
    code = block(d)
    preview = (f"<!doctype html>\n<html lang=\"en\">\n<head>\n<meta charset=\"utf-8\">\n<meta name=\"viewport\" "
               f"content=\"width=device-width, initial-scale=1\">\n<title>{html.escape(name)} | Before and after"
               "</title>\n</head>\n<body style=\"margin:0;padding:56px 0;background:#fff\">\n" + code
               + "</body>\n</html>\n")
    (memory.root(settings) / FOLDER).mkdir(parents=True, exist_ok=True)
    path = memory.folder(settings, f"{FOLDER}/{memory.safe_name(name, 'folder name')}/web", create=True)
    (path / "compare.html").write_text(code, encoding="utf-8")
    (path / "compare-preview.html").write_text(preview, encoding="utf-8")
    where = path.relative_to(memory.root(settings)).as_posix()
    word = "pair" if len(pairs) == 1 else "pairs"
    return (f"Made a before and after section for {name} with {len(pairs)} {word} in {where}: compare.html to paste "
            "into the page and compare-preview.html to try the sliders. Take both photos from the same spot and in "
            "the same light so the slide lines up, and only use real photos of the business's own work.")


def tool_definitions() -> list[dict]:
    return [{
        "name": "make_before_after",
        "description": "Make a paste-in before and after section for a website in the brand colour: 1-6 photo "
                       "pairs, each a frame people drag across (mouse, finger or arrow keys) to compare the job "
                       "before and after, with Before/After tags and an optional caption. Great for painters, "
                       "cleaners, barbers, builders and gardeners. Up to 3 across on laptops, 1 on phones. Saves "
                       "compare.html and a preview in Kinetic Web Designs/<name>/web. Answer in plain words.",
        "input_schema": {
            "type": "object",
            "properties": {
                "name": {"type": "string", "description": "Business name (the folder)."},
                "colour": {"type": "string", "description": "Brand colour, e.g. '#c2410c'."},
                "title": {"type": "string", "description": "Heading (default 'Before and after')."},
                "intro": {"type": "string"},
                "shape": {"type": "string", "enum": list(SHAPES), "description": "Photo shape, default landscape."},
                "pairs": {"type": "array", "description": "1-6 pairs of real photos.", "items": {
                    "type": "object", "properties": {
                        "before": {"type": "string", "description": "Before photo (https or /img/...)."},
                        "after": {"type": "string", "description": "After photo, taken from the same spot."},
                        "alt": {"type": "string", "description": "What the photos show, used for both."},
                        "before_alt": {"type": "string"}, "after_alt": {"type": "string"},
                        "caption": {"type": "string", "description": "e.g. 'Hallway repaint, Moseley'."}},
                    "required": ["before", "after"]}},
            },
            "required": ["name", "colour", "pairs"],
            "additionalProperties": False,
        },
    }]


async def run_tool(name: str, args: dict, settings: Settings, http=None) -> str:
    try:
        return run(settings, args)
    except (TypeError, ValueError) as e:
        return str(e)
