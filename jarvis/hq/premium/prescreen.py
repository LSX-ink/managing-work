"""Cheap pre-check of a lead before a builder agent starts (owner, 15 Dec 2026: "Quick check first").

One fetch of the homepage, no browser, no AI. It turns down leads that clearly don't fit,
so a turned-down lead costs almost nothing. Anything unclear is still sent to a builder,
which does its own full fit check.

    python -m hq.premium.prescreen "<business name>" "<website url>"

Prints one JSON line: {"verdict": "build" | "hold" | "strong", "reasons": [...], "phone": ..., "emails": [...]}
"""
from __future__ import annotations

import json
import re
import ssl
import sys
import urllib.error
import urllib.request

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0 Safari/537.36")

# Names that are brand dealers, chain hotels, hospital groups or big companies.
NAME_HOLD = [
    r"สาขา|\bbranch\b|\bcolourideas\b|asian paints|suria jerai|magnano|rentokil|initial hygiene|mahindra|maruti suzuki|tata motors|inchcape|mabati|salon de rose|innopest|martinizing|obayashi|deluxe home centre|gomechanic|มหาชน|car park|^abb$|safal group|head office\b",  # a named branch of a chain (Magnano สาขา ..., 16 Dec)
    r"\b(robert walters|lawn love|cannon pest|advance group asia|khun clean|(?:clean|pests|cool|flower|reno|care|digital)rova\b|sweeney'?s garage|marketing corporation|hospital|cloth market|laticrete|tony & jackey|tony and jackey|bangs prime|sharptce|quinlans|recruitment agency|auto group|\(malaysia\) sdn\.? bhd|\(thailand\) co)",  # multinationals, groups and chains held 19 Dec
    r"experience store|flagship store|\bstore locator\b",  # brand chain stores (The Sleep Company, 16 Dec)
    r"\b(acura|infiniti|genesis|toyota|lexus|honda|nissan|mazda|subaru|mitsubishi|suzuki|isuzu|hyundai|kia|proton|perodua|"
    r"ford|chevrolet|cadillac|gmc|jeep|dodge|chrysler|volkswagen|vw|audi|porsche|bmw|mini|mercedes|"
    r"volvo|jaguar|land rover|peugeot|renault|citroen|skoda|seat|cupra|fiat|alfa romeo|maserati|"
    r"ferrari|lamborghini|mclaren|bentley|rolls-royce|tesla|byd|chery|omoda|jaecoo|geely|haval|gwm|mg motor)\b"
    r".*\b(showroom|dealer|dealership|motors? \d?s|3s|4s|sales|centre|center|service centre)\b",
    r"\b4s\b",
    r"^(toyota|honda|nissan|mitsubishi|hyundai|kia|ford|isuzu|suzuki|mazda|chevrolet) [a-z ]+, inc\.?$",  # 20 Dec: "Toyota Mabolo Cebu, Inc."
    r"配對平台|matching platform|hellotoby",  # 20 Dec: service marketplaces (Toby)
    r"\((?:pg|bw|pg bw|kl|perak|johor|penang|selangor|kedah|sabah|sarawak)\) sdn",  # 20 Dec: a branch company of a chain
    # 20 Dec 2026: "Mercedes-Benz Cork": a car brand plus only a town is the brand's own dealer
    r"^(mercedes-benz|bmw|audi|volkswagen|toyota|lexus|porsche|volvo|land rover|jaguar|nissan|honda|hyundai|kia|ford|skoda|renault|peugeot) (?!.*\b(?:specialists?|service|services|repairs?|parts|garage|clinic|independent|centre|center|tyres?|body|keys?)\b)[a-z]+(?: [a-z]+)?$",
    r"\b(hilton|marriott|sheraton|hyatt|shangri-la|traders hotel|intercontinental|holiday inn|ibis|novotel|"
    r"radisson|accor|four seasons|ritz-carlton|westin|crowne plaza|premier inn|travelodge)\b",
    r"\b(max super speciality|apollo hospital|fortis|gleneagles|pantai|parkway|nhs|bupa|spire)\b",
    r"\b(rentokil|mcdonald|kfc|starbucks|subway|domino|pizza hut|costa coffee|tesco|sainsbury|walmart)\b",
    r"\b(council|ministry|government|university|embassy)\b",
]

# Page text that shows a chain, franchise or corporate group.
PAGE_HOLD = [
    (r"franchise (holder|partner|opportunit)|become a franchisee|franchising", "franchise"),
    (r"authori[sz]ed (dealer|distributor)|official (dealer|distributor|importer)|channel partner|certified .{0,20}dealer|(official|exclusive|sole) (and exclusive )?(distributor|importer|agent)|ตัวแทนจำหน่าย|ผู้จัดจำหน่าย.{0,40}อย่างเป็นทางการ", "brand dealer/distributor"),
    (r"\b(nasdaq|nyse)\b|stock exchange|listed on the (london|nairobi|nigerian|bombay|national) ", "listed company"),
    (r"(group companies|member of the .{0,30} group|a subsidiary of|our group of companies|multinational)", "part of a group"),
    (r"(\d{2,})\+? (locations|branches|stores|outlets|offices) ", "many locations"),
    (r"multiple (outlets|branches|stores)|other branches|our (outlets|branches)\b|\b(2[0-9]|3[0-9]) outlet", "several branches"),
    (r"(nationwide|across the (us|usa|uk|country)) .{0,40}(locations|branches|offices)|coast to coast|headquartered in", "nationwide chain"),
]

# Signs their current site already does more than a one-page concept can.
STRONG = [
    (r"servicetitan|housecall ?pro|jobber\.com|schedulista|calendly\.com|acuityscheduling|simplybook|"
     r"setmore|fresha\.com|booksy|square ?appointments|/appointment|/book[\"'/]|book online|online booking", "online booking"),
    (r"ebizautos|dealer\.com|dealerinspire|dealersocket|autotrader.{0,20}widget|/inventory|vehicle-search", "live stock / dealer platform"),
    (r"add to cart|woocommerce|shopify|/cart\b|/shop\b", "online shop"),
    (r"customer portal|my account|log ?in to your account|/login\b", "customer portal"),
    (r"finance calculator|payment calculator|credit application|instant (online )?quote", "finance/quote tool"),
    (r"three\.js|vanta|gsap|framer-motion|webflow\.com", "modern animated build"),
]

# One of these alone means a one-page concept can't replace their site.
DECISIVE = re.compile(r"servicetitan|a service of biznitos|housecall ?pro|ebizautos|dealer\.com|dealerinspire|dealersocket|powered by carsireland|carsireland genesis", re.I)
# Pages worth one extra fetch each: where groups, franchises and branches show up.
SUBPAGE = re.compile(r'href=["\']([^"\'#]*(?:about|background|who-we-are|our-story|partners|locations|branches|service-locations|group)[^"\'#]*)["\']', re.I)

TEL = re.compile(r'href=["\']tel:([^"\']+)', re.I)
MAILTO = re.compile(r'href=["\']mailto:([^"\'?]+)', re.I)


def fetch(url: str, timeout: int = 20) -> tuple[int, str, str]:
    """Return (status, final url, html). Status 0 means it couldn't be reached."""
    if not re.match(r"https?://", url or "", re.I):
        url = "https://" + (url or "")
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "en-GB,en;q=0.9"})
    ctx = ssl.create_default_context()
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=ctx) as r:
            raw = r.read(1_500_000)
            enc = r.headers.get_content_charset() or "utf-8"
            return r.status, r.geturl(), raw.decode(enc, "replace")
    except urllib.error.HTTPError as e:
        return e.code, url, ""
    except Exception:
        return 0, url, ""


def quick_hold(name: str, url: str) -> str:
    """18 Dec 2026: the no-network part of screen(): why a lead is plainly a chain, dealer or branch, or "".
    The build queue uses it so builders never claim Rentokil branches or brand dealers."""
    low_name = (name or "").lower()
    if any(re.search(pat, low_name) for pat in NAME_HOLD):
        return f"name looks like a brand dealer/chain/group: {name}"
    if url and re.search(r"utm_source=locator|/(stores?|locations?|branches|local-branches)/|-dealers-nearme\.|dealers-auto\.", url, re.I):
        return "website is a brand's store-locator page"
    why = url_hold(url)
    if why:
        return why
    return ""


# 20 Dec 2026: a council (miamibeachfl.gov for "Muscle Beach"), a city page of a multi-city chain
# (reliantpest.com/tomball-tx/) and a "motor group" domain were all claimed by builders
_GOV = re.compile(r"^https?://(?:[^/]+\.)?[^/.]+\.gov(?:\.[a-z]{2})?(?:[:/]|$)|\.gov\.uk(?:[:/]|$)|\.govt\.nz(?:[:/]|$)", re.I)
_CITY_PAGE = re.compile(r"^https?://[^/]+/[a-z-]+-(?:al|ak|az|ar|ca|co|ct|de|fl|ga|hi|id|il|in|ia|ks|ky|la|me|md|ma|mi|"
                        r"mn|ms|mo|mt|ne|nv|nh|nj|nm|ny|nc|nd|oh|ok|or|pa|ri|sc|sd|tn|tx|ut|vt|va|wa|wv|wi|wy)/?(?:[?#]|$)", re.I)
_GROUP_DOMAIN = re.compile(r"^https?://(?:www\.)?[^/]*(?:motorgroup|motorsgroup|autogroup|-group)\.", re.I)


def url_hold(url: str) -> str:
    if not url:
        return ""
    if _GOV.search(url):
        return "website is a government or council site"
    if _CITY_PAGE.search(url):
        return "website is one city's page of a multi-city business"
    if _GROUP_DOMAIN.search(url):
        return "website belongs to a motor or business group"
    return ""


def screen(name: str, url: str) -> dict:
    reasons: list[str] = []
    low_name = (name or "").lower()
    for pat in NAME_HOLD:
        if re.search(pat, low_name):
            return {"verdict": "hold", "reasons": [f"name looks like a brand dealer/chain/group: {name}"],
                    "phone": None, "emails": []}

    if url and re.search(r"utm_source=locator|/(stores?|locations?|branches|local-branches)/|-dealers-nearme\.|dealers-auto\.", url, re.I):
        # the Google listing points at a brand's store locator: one shop of a chain (Sleep Company, Asian Paints)
        return {"verdict": "hold", "reasons": ["website is a brand's store-locator page"], "phone": None, "emails": []}
    if url_hold(url):
        return {"verdict": "hold", "reasons": [url_hold(url)], "phone": None, "emails": []}

    if not url or re.search(r"linktr\.ee|facebook\.com|instagram\.com|wa\.me|business\.site", url, re.I):
        # No real website: still worth building, the builder works from Google/Instagram.
        return {"verdict": "build", "reasons": ["no own website"], "phone": None, "emails": []}

    status, final, html = fetch(url)
    if status in (401, 403, 429, 503) and not html:
        return {"verdict": "hold", "reasons": [f"site blocks automated access (HTTP {status})"], "phone": None, "emails": []}
    if status == 0 or status >= 400:
        # Dead or broken site: a strong reason to build, not to skip.
        return {"verdict": "build", "reasons": [f"site unreachable (HTTP {status})"], "phone": None, "emails": []}
    low = html.lower()
    if re.search(r"cf-challenge|just a moment\.\.\.|captcha|access denied", low) and len(low) < 20000:
        return {"verdict": "hold", "reasons": ["site blocks automated access (bot check)"], "phone": None, "emails": []}

    text = re.sub(r"<script.*?</script>|<style.*?</style>", " ", low, flags=re.S)
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"\s+", " ", text)

    # Up to 3 about/locations/partners pages, fetched cheaply, for chain and group signs.
    from urllib.parse import urljoin, urlparse
    host = urlparse(final).netloc
    seen, extra = set(), []
    for href in SUBPAGE.findall(html):
        u = urljoin(final, href)
        if urlparse(u).netloc != host or u in seen:
            continue
        seen.add(u)
        st, _, h = fetch(u, timeout=15)
        if st == 200 and h:
            extra.append(h.lower())
        if len(seen) >= 3:
            break
    for h in extra:
        t = re.sub(r"<script.*?</script>|<style.*?</style>", " ", h, flags=re.S)
        text += " " + re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", t))

    hold = [label for pat, label in PAGE_HOLD if re.search(pat, text)]
    if hold:
        return {"verdict": "hold", "reasons": hold, "phone": None, "emails": []}

    strong = sorted({label for pat, label in STRONG if re.search(pat, low)})
    years = [int(y) for y in re.findall(r"(?:©|&copy;|copyright)\s*(?:\d{4}\s*[-–]\s*)?(20\d\d)", low)]
    recent = bool(years) and max(years) >= 2026
    has_viewport = 'name="viewport"' in low or "name='viewport'" in low
    tels = TEL.findall(html)
    emails = sorted({m.strip() for m in MAILTO.findall(html)})

    # Wix and similar builders put shop/login code on every page, so those signs don't count there.
    if re.search(r"wixstatic|wix\.com|godaddy|websitebuilder|weebly|site123", low):
        strong = [x for x in strong if x not in ("online shop", "customer portal")]
    if not has_viewport:
        reasons.append("not mobile-friendly (no viewport)")
    if not tels:
        reasons.append("no tap-to-call link")
    count = len(strong)  # a 2026 copyright alone proves little, so it isn't counted
    if recent:
        strong.append("copyright 2026")

    if DECISIVE.search(low) and tels:
        return {"verdict": "strong", "reasons": ["booking/stock platform"] + strong, "phone": tels[0], "emails": emails}
    # Strong only when several signs agree, so borderline sites still get a builder.
    if count >= 3 and has_viewport and tels:
        return {"verdict": "strong", "reasons": strong, "phone": tels[0], "emails": emails}
    return {"verdict": "build", "reasons": reasons + strong, "phone": tels[0] if tels else None, "emails": emails}


def main(argv: list[str]) -> int:
    if len(argv) < 3:
        print(__doc__)
        return 2
    print(json.dumps(screen(argv[1], argv[2]), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
