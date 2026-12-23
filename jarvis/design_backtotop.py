"""Back-to-top button: a small round button that floats in the corner of long pages and glides back to the top.

make_back_to_top makes a paste-in button in the brand colour. It stays out of the way until the visitor has scrolled
a set distance (600px by default), then fades in bottom-right (or bottom-left). A thin ring round the arrow fills up
as they read down the page, so it doubles as a "how far through am I" marker. Tapping it scrolls smoothly to the top
(instantly for people who've asked their phone for less motion) and moves keyboard focus to the top of the page, so
screen reader and keyboard users land in the right place. It is a 48px tap target with a spoken label, clears the
iPhone home bar, can sit higher to clear Alfred's sticky contact bar, and with JavaScript off it is a plain link to
the top of the page. Every colour pair passes WCAG AA. Saves back-to-top.html and back-to-top-preview.html in
Kinetic Web Designs/<name>/web.
"""

import html

import memory
from config import Settings
from design_contrast import AA, colour, fix, ratio
from design_extract import FOLDER
from design_palette import on

NAMES = {"make_back_to_top"}
RING = 2 * 3.14159 * 21  # circumference of the r=21 progress ring


def block(d: dict) -> str:
    e = html.escape
    brand = d["brand"]
    btn = brand if ratio(on(brand), brand) >= AA else fix(brand, on(brand), AA)
    ink = on(btn)
    side = "left" if d["side"] == "left" else "right"
    lift = "5.5rem" if d["above_bar"] else "1rem"
    ring = (f'<svg class="btt-ring" viewBox="0 0 48 48" aria-hidden="true"><circle cx="24" cy="24" r="21"/>'
            f'<circle class="btt-fill" cx="24" cy="24" r="21"/></svg>') if d["ring"] else ""
    return f"""<style>
.btt-top{{position:absolute;top:0;left:0;width:1px;height:1px;overflow:hidden}}
.btt-top:focus{{outline:none}}
.btt{{--btt:{btn};--btt-on:{ink};position:fixed;z-index:9980;{side}:1rem;
bottom:calc({lift} + env(safe-area-inset-bottom));display:grid;place-items:center;width:48px;height:48px;
border-radius:50%;background:var(--btt);color:var(--btt-on);box-shadow:0 4px 14px rgba(0,0,0,.22);
text-decoration:none;transition:opacity .25s,transform .25s,visibility .25s}}
.btt:hover{{transform:translateY(-2px)}}
.btt:focus-visible{{outline:3px solid var(--btt);outline-offset:3px}}
.btt.btt-off{{opacity:0;visibility:hidden;transform:translateY(12px)}}
.btt>svg{{grid-area:1/1}}
.btt-ring{{width:48px;height:48px;transform:rotate(-90deg)}}
.btt-ring circle{{fill:none;stroke-width:3}}
.btt-ring circle:first-child{{stroke:color-mix(in srgb,var(--btt-on) 25%,transparent)}}
.btt-fill{{stroke:var(--btt-on);stroke-linecap:round;stroke-dasharray:{RING:.1f};stroke-dashoffset:{RING:.1f}}}
@media (min-width:900px){{.btt{{bottom:calc(1.5rem + env(safe-area-inset-bottom));{side}:1.5rem}}}}
@media (prefers-reduced-motion:reduce){{.btt{{transition:none}}}}
@media print{{.btt{{display:none}}}}
</style>
<span id="top" class="btt-top" tabindex="-1"></span>
<a class="btt" href="#top" aria-label="{e(d['label'])}" data-after="{d['after']}">
{ring}<svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="2.5" \
stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 19V5M5 12l7-7 7 7"/></svg>
</a>
<script>
(function () {{
  var btn = document.currentScript && document.currentScript.previousElementSibling;
  if (!btn || !btn.classList.contains("btt")) return;
  var after = +btn.dataset.after, fill = btn.querySelector(".btt-fill"), ring = {RING:.1f}, busy = false;
  var calm = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  btn.classList.add("btt-off");
  function update() {{
    busy = false;
    var y = window.scrollY, room = document.documentElement.scrollHeight - window.innerHeight;
    btn.classList.toggle("btt-off", y < after);
    if (fill) fill.style.strokeDashoffset = ring * (1 - (room > 0 ? Math.min(y / room, 1) : 0));
  }}
  window.addEventListener("scroll", function () {{
    if (!busy) {{ busy = true; window.requestAnimationFrame(update); }}
  }}, {{passive: true}});
  btn.addEventListener("click", function (ev) {{
    ev.preventDefault();
    window.scrollTo({{top: 0, behavior: calm ? "auto" : "smooth"}});
    var top = document.getElementById("top");
    if (top) top.focus({{preventScroll: true}});
    if (history.replaceState) history.replaceState(null, "", location.pathname + location.search);
  }});
  update();
}})();
</script>
"""


def run(settings: Settings, args: dict) -> str:
    clean = lambda v: " ".join(str(v or "").split())  # noqa: E731
    name = clean(args.get("name"))[:60]
    if not name:
        raise ValueError("Give the business name for the back-to-top button.")
    brand = colour(args.get("colour") or "")
    side = clean(args.get("side")).lower() or "right"
    if side not in ("left", "right"):
        raise ValueError("Give the side as 'right' (default) or 'left'.")
    after = args.get("show_after", 600)
    if isinstance(after, bool) or not isinstance(after, int) or not 0 <= after <= 5000:
        raise ValueError("Give show_after as a whole number of pixels from 0 to 5000 (600 is about one screen).")
    label = clean(args.get("label"))[:40] or "Back to top"
    ring = args.get("progress_ring", True) is not False
    above_bar = args.get("above_contact_bar") is True
    d = {"brand": brand, "side": side, "after": after, "label": label, "ring": ring, "above_bar": above_bar}
    html_block = block(d)
    filler = "".join(f"<h2>Section {i}</h2><p>{'Some example text for a long page. ' * 30}</p>\n" for i in range(1, 9))
    preview = ("<!doctype html>\n<html lang=\"en\">\n<head>\n<meta charset=\"utf-8\">\n<meta name=\"viewport\" "
               "content=\"width=device-width, initial-scale=1\">\n"
               f"<title>{html.escape(name)} | Back to top</title>\n</head>\n<body style=\"margin:0;padding:1rem;"
               f"font:1rem/1.6 system-ui,sans-serif;max-width:44rem;margin:auto;position:relative\">\n"
               f"{html_block}<h1>{html.escape(name)}</h1>\n{filler}</body>\n</html>\n")
    (memory.root(settings) / FOLDER).mkdir(parents=True, exist_ok=True)
    path = memory.folder(settings, f"{FOLDER}/{memory.safe_name(name, 'folder name')}/web", create=True)
    (path / "back-to-top.html").write_text(html_block, encoding="utf-8")
    (path / "back-to-top-preview.html").write_text(preview, encoding="utf-8")
    where = path.relative_to(memory.root(settings)).as_posix()
    extra = " with a reading-progress ring" if ring else ""
    lifted = " It sits higher on phones to clear the sticky contact bar." if above_bar else ""
    return (f"Made a back-to-top button for {name}{extra} in {where}: back-to-top.html to paste just after the "
            f"opening <body> tag and back-to-top-preview.html to try it. It appears bottom-{side} after "
            f"{after}px of scrolling and glides back up (instantly for people who prefer less motion).{lifted}")


def tool_definitions() -> list[dict]:
    return [{
        "name": "make_back_to_top",
        "description": "Make a paste-in back-to-top button for long web pages in the brand colour: a round 48px "
                       "button bottom-right or left that fades in after scrolling, with an optional ring that fills "
                       "as you read down the page, smooth scroll (instant with reduced motion), focus moved to the "
                       "top for keyboard users, and a plain #top link without JavaScript. Can sit higher to clear the "
                       "sticky contact bar. Saves back-to-top.html and a preview in Kinetic Web Designs/<name>/web. "
                       "Answer in plain words.",
        "input_schema": {
            "type": "object",
            "properties": {
                "name": {"type": "string", "description": "Business name (the folder)."},
                "colour": {"type": "string", "description": "Brand colour, e.g. '#1d4ed8'."},
                "side": {"type": "string", "description": "'right' (default) or 'left'."},
                "show_after": {"type": "integer", "description": "Pixels scrolled before it shows (default 600)."},
                "label": {"type": "string", "description": "Spoken label (default 'Back to top')."},
                "progress_ring": {"type": "boolean", "description": "Show the reading-progress ring (default on)."},
                "above_contact_bar": {"type": "boolean", "description": "Sit higher on phones to clear a sticky "
                                                                        "contact bar."},
            },
            "required": ["name", "colour"],
            "additionalProperties": False,
        },
    }]


async def run_tool(name: str, args: dict, settings: Settings, http=None) -> str:
    try:
        return run(settings, args)
    except (TypeError, ValueError) as e:
        return str(e)
