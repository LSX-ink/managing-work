"""Local tools Jarvis can call: weather, tasks, memory folders, opening URLs, looking at the screen."""

import asyncio
import base64
import io
import webbrowser
from datetime import date, datetime, timedelta
from pathlib import Path
from urllib.parse import urlparse

import httpx

import access
import aboutyou
import alfredmem
import askclaude
import standing
import play
import active_calc
import active_log
import active_outdoors
import active_workout
import agenda
import alerts
import alfred_mail
import alfred_replies
import assistant_day
import assistant_inbox
import assistant_life
import assistant_track
import artstudio_colours
import artstudio_create
import artstudio_photos
import artstudio_qr
import arcade
import arcade_board
import arcade_cards
import arcade_words
import bots
import claudetools
import research
import comms_skills
import browser
import desktop
import calcmaths
import calcmoney
import calcrandom
import calcunits
import career_docs
import career_interview
import career_jobs
import career_plan
import creator_hooks
import creator_ideas
import creator_plan
import creator_scripts
import cooking
import cooking_guide
import calm_evening
import calm_exercises
import calm_log
import calm_mind
import cooking_leftovers
import creatorstats_accounts
import creatorstats_plan
import creatorstats_reports
import creatorstats_stats
import creatorbiz_deals
import creatorbiz_docs
import creatorbiz_money
import creatorbiz_work
import repurpose_formats
import repurpose_plan
import repurpose_subs
import repurpose_tracker
import digitalproducts_copy
import incomestreams_goals
import investlearn_calc
import investlearn_learn
import investlearn_plan
import investlearn_practice
import incomestreams_insights
import incomestreams_streams
import incomestreams_tax
import digitalproducts_ideas
import digitalproducts_make
import digitalproducts_sell
import sidehustle_ideas
import sidehustle_money
import sidehustle_plan
import sidehustle_safety
import sellercalc_fees
import sellercalc_guide
import sellercalc_listing
import sellercalc_stock
import writingincome_blog
import writingincome_book
import writingincome_money
import writingincome_newsletter
import dates
import events_extras
import events_guests
import events_money
import events_plan
import diy_calc
import diy_guide
import diy_projects
import diy_room
import dates_saved
import design
import design_extract
import design_contrast
import design_palette
import design_type
import design_motion
import design_kit
import design_logo
import design_social
import design_layout
import design_audit
import design_components
import design_gradient
import design_mockup
import design_email
import design_icons
import design_images
import design_cards
import design_posts
import design_menu
import design_signature
import design_voucher
import design_sign
import design_loyalty
import design_flyer
import design_appointment
import design_hours
import design_review
import design_carousel
import design_banner
import design_linkpage
import design_highlights
import design_cookies
import design_pages
import design_faq
import design_pricing
import design_testimonials
import design_contact
import design_hero
import design_footer
import design_header
import design_services
import design_steps
import design_stats
import design_gallery
import design_team
import design_cta
import design_compare
import design_areas
import design_signup
import design_notice
import design_trust
import design_products
import design_video
import design_news
import design_versus
import design_map
import design_events
import design_jobs
import design_quickbar
import design_quote
import design_webmenu
import design_offer
import design_tabs
import design_article
import design_story
import design_estimate
import design_casestudy
import design_holiday
import design_backtotop
import design_hotspots
import design_giftcard
import design_panels
import design_reviewask
import design_marquee
import design_finder
import design_pricelist
import design_splitrows
import design_promise
import instagram_dms
import kinetic_briefing
import kinetic_premium
import kinetic_calendar
import kinetic_find
import kinetic_invoices
import kinetic_outreach
import kinetic_reach
import kinetic_sales
import kinetic_site
import skillscan
import docs_tools
import docs_tools_forms
import docs_tools_sheets
import discover_codes
import discover_games
import discover_science
import discover_study
import feeds
import feeds_outdoors
import filing
import finance_budget
import finance_friends
import finance_plan
import finance_pots
import growth_goals
import growth_media
import growth_reflect
import growth_study
import fun
import freelance_clients
import freelance_docs
import freelance_money
import freelance_work
import habits
import helpers
import higgsfield_guide
import homediary
import homehouse
import homekitchen
import homewellbeing
import homeadmin_home
import homeadmin_lists
import homeadmin_papers
import homeadmin_shop
import hudplus
import household_chores
import household_family
import household_meters
import household_stuff
import kids_day
import kids_fun
import kids_logs
import kids_rewards
import languages_practice
import languages_progress
import languages_study
import health
import knowledge
import knowledge_explore
import knowledge_mindmap
import mcpbridge
import media_files
import media_find
import media_pictures
import media_show
import memory
import modes
import modes_debate
import modes_learning
import modes_practice
import money
import motoring_car
import motoring_costs
import motoring_guide
import motoring_theory
import music
import nicheresearch_audience
import nicheresearch_market
import nicheresearch_plan
import nicheresearch_score
import notesearch
import pc
import people_book
import people_lists
import people_occasions
import people_touch
import partyhost_cards
import petsgarden_garden
import petsgarden_guide
import petsgarden_pets
import petsgarden_records
import support_care
import support_day
import support_people
import support_see
import partyhost_draw
import partyhost_quiz
import partyhost_rules
import pctools
import photo_calc
import photo_gear
import photo_ideas
import photo_shoots
import reminders
import routines
import routines_brief
import routines_life
import screen
import voice
import shopping
import skynature_guide
import skynature_journal
import skynature_sky
import showme
import studio_learn
import studio_log
import studio_play
import study_plan
import study_progress
import study_topics
import study_write
import tiktokstudio
import money_research
import sports_games
import sports_live
import sports_scoring
import sports_teams
import techhelp_calc
import techhelp_fix
import techhelp_gadgets
import techhelp_secure
import timers
import trackers
import trackers_life
import trackers_views
import widgets
import thinking
import todo
import travel_guide
import travel_papers
import travel_trips
import videojoin
import webview_food
import webview_listen
import news_bulletin
import webview_look
import webview_places
import webread_explain
import webread_page
import webread_read
import wellness_fitness
import wellness_logs
import wellness_records
import wellness_reminders
import watchlist_books
import watchlist_films
import watchlist_shows
import watchlist_social
import wishes
import words
import worktools_board
import worktools_meetings
import worktools_projects
import worktools_time
import writing_bible
import writing_goals
import writing_helpers
import writing_projects
from config import Settings

# Open-Meteo WMO weather codes -> words (https://open-meteo.com/en/docs)
WEATHER_CODES = {
    0: "clear sky", 1: "mainly clear", 2: "partly cloudy", 3: "overcast",
    45: "fog", 48: "freezing fog",
    51: "light drizzle", 53: "drizzle", 55: "heavy drizzle",
    56: "freezing drizzle", 57: "heavy freezing drizzle",
    61: "light rain", 63: "rain", 65: "heavy rain",
    66: "freezing rain", 67: "heavy freezing rain",
    71: "light snow", 73: "snow", 75: "heavy snow", 77: "snow grains",
    80: "light showers", 81: "showers", 82: "violent showers",
    85: "snow showers", 86: "heavy snow showers",
    95: "thunderstorm", 96: "thunderstorm with hail", 99: "thunderstorm with heavy hail",
}

# Longest edge of a screenshot sent to Claude; larger images are downscaled anyway.
SCREEN_MAX_EDGE = 1568
CHAT_CORNERS = ("top-left", "top-right", "bottom-left", "bottom-right")

# Ability modules. Each has tool_definitions() -> list, NAMES (a set of tool names) and
# run_tool(name, args, settings, http) -> str | list, sync or async. Add new abilities here.
ABILITIES = [thinking, todo, habits, money, notesearch, screen, helpers]
# Always in front of Alfred. Every other ability is "deferred": Alfred finds it with tool search when he needs it,
# so hundreds of abilities don't slow down every reply.
ALWAYS_LOADED = {thinking, todo, habits, money, notesearch, screen, helpers, tiktokstudio, alfredmem, askclaude, desktop, standing, play}  # headline abilities, never searched for
ABILITIES += [worktools_projects, worktools_board, worktools_time, worktools_meetings]  # work
ABILITIES += [travel_trips, travel_papers, travel_guide]  # travel
ABILITIES += [modes, modes_practice, modes_learning, modes_debate]  # modes
ABILITIES += [artstudio_colours, artstudio_photos, artstudio_create, artstudio_qr]  # art-studio
ABILITIES += [writing_projects, writing_goals, writing_bible, writing_helpers]  # writing
ABILITIES += [sports_live, sports_teams, sports_scoring, sports_games]  # sports
ABILITIES += [media_show, media_find, media_files, media_pictures]  # files-and-media
ABILITIES += [webview_look, webview_places, webview_listen, webview_food]  # web-in-alfred
ABILITIES += [news_bulletin]  # news bulletin
ABILITIES += [comms_skills]  # communication skills (about 1,000)
ABILITIES += [finance_budget, finance_pots, finance_plan, finance_friends]  # money-plus
ABILITIES += [calcmaths, calcunits, calcmoney, calcrandom]  # calculators
ABILITIES += [dates, dates_saved]  # time-and-dates
ABILITIES += [feeds, feeds_outdoors]  # live-info
ABILITIES += [homekitchen, homehouse, homewellbeing, homediary]  # home-and-life
ABILITIES += [growth_study, growth_goals, growth_media, growth_reflect]  # learning-and-goals
ABILITIES += [fun, words]  # fun and words
ABILITIES += [showme]  # show-me
ABILITIES += [routines, routines_brief, routines_life]  # routines
ABILITIES += [hudplus]  # hud-secrets
ABILITIES += [household_chores, household_stuff, household_meters, household_family]  # household-plus
ABILITIES += [widgets]  # widgets
ABILITIES += [techhelp_gadgets, techhelp_fix, techhelp_secure, techhelp_calc]  # techhelp
ABILITIES += [wellness_logs, wellness_fitness, wellness_records, wellness_reminders]  # health-plus
ABILITIES += [docs_tools, docs_tools_forms, docs_tools_sheets]  # documents
ABILITIES += [discover_science, discover_games, discover_codes, discover_study]  # discover
ABILITIES += [arcade, arcade_board, arcade_words, arcade_cards]  # screen-games
ABILITIES += [knowledge, knowledge_explore, knowledge_mindmap]  # knowledge
ABILITIES += [trackers, trackers_views, trackers_life]  # trackers
ABILITIES += [cooking, cooking_guide, cooking_leftovers]  # cooking
ABILITIES += [people_book, people_touch, people_occasions, people_lists]  # people
ABILITIES += [voice]  # voice
ABILITIES += [kids_rewards, kids_logs, kids_day, kids_fun]  # kids
ABILITIES += [studio_play, studio_learn, studio_log]  # music-studio
ABILITIES += [career_jobs, career_interview, career_docs, career_plan]  # career
ABILITIES += [diy_calc, diy_room, diy_guide, diy_projects]  # diy
ABILITIES += [languages_study, languages_practice, languages_progress]  # languages
ABILITIES += [calm_exercises, calm_mind, calm_log, calm_evening]  # calm
ABILITIES += [partyhost_quiz, partyhost_cards, partyhost_draw, partyhost_rules]  # partyhost
ABILITIES += [photo_calc, photo_shoots, photo_gear, photo_ideas]  # photo
ABILITIES += [skynature_sky, skynature_journal, skynature_guide]  # sky-and-nature
ABILITIES += [webread_read, webread_explain, webread_page]  # webread
ABILITIES += [access]  # access
ABILITIES += [motoring_car, motoring_costs, motoring_guide, motoring_theory]  # motoring
ABILITIES += [assistant_day, assistant_inbox, assistant_life, assistant_track]  # assistant
ABILITIES += [petsgarden_pets, petsgarden_guide, petsgarden_garden, petsgarden_records]  # pets-and-garden
ABILITIES += [watchlist_films, watchlist_shows, watchlist_books, watchlist_social]  # watchlist
ABILITIES += [homeadmin_shop, homeadmin_papers, homeadmin_home, homeadmin_lists]  # homeadmin
ABILITIES += [active_workout, active_log, active_calc, active_outdoors]  # active
ABILITIES += [support_day, support_people, support_care, support_see]  # support
ABILITIES += [events_plan, events_guests, events_money, events_extras]  # events
ABILITIES += [study_plan, study_topics, study_progress, study_write]  # study
ABILITIES += [creator_ideas, creator_hooks, creator_scripts, creator_plan]  # creator ideas
ABILITIES += [creatorstats_accounts, creatorstats_plan, creatorstats_stats, creatorstats_reports]  # creator stats
ABILITIES += [creatorbiz_deals, creatorbiz_work, creatorbiz_money, creatorbiz_docs]  # creator business
ABILITIES += [repurpose_subs, repurpose_formats, repurpose_plan, repurpose_tracker]  # repurpose content
ABILITIES += [digitalproducts_ideas, digitalproducts_make, digitalproducts_copy, digitalproducts_sell]  # digital products
ABILITIES += [sidehustle_ideas, sidehustle_plan, sidehustle_money, sidehustle_safety]  # side hustles
ABILITIES += [incomestreams_streams, incomestreams_insights, incomestreams_goals, incomestreams_tax]  # income streams
ABILITIES += [freelance_clients, freelance_work, freelance_money, freelance_docs]  # freelancing
ABILITIES += [sellercalc_fees, sellercalc_stock, sellercalc_listing, sellercalc_guide]  # seller calculators
ABILITIES += [investlearn_calc, investlearn_learn, investlearn_plan, investlearn_practice]  # investing basics
ABILITIES += [writingincome_newsletter, writingincome_blog, writingincome_book, writingincome_money]  # writing income
ABILITIES += [nicheresearch_score, nicheresearch_audience, nicheresearch_market, nicheresearch_plan]  # niche research
ABILITIES += [tiktokstudio, money_research]  # TikTok studio and money research
ABILITIES += [design, design_extract, design_contrast, design_palette, design_type, design_motion, design_kit, design_logo, design_social,
              design_layout, design_audit, design_components, design_gradient, design_mockup, design_email,
              design_icons, design_images, design_cards, design_posts, design_menu,
              design_signature, design_voucher, design_sign,
              design_loyalty, design_flyer, design_appointment,
              design_hours, design_review,
              design_carousel, design_banner, design_linkpage, design_highlights,
              design_cookies, design_pages, design_faq, design_pricing, design_testimonials,
              design_contact, design_hero, design_footer, design_header,
              design_services, design_steps, design_stats, design_gallery, design_team, design_cta,
              design_compare, design_areas, design_signup, design_notice, design_trust,
              design_products, design_video, design_news, design_versus, design_map, design_events,
              design_jobs, design_quickbar, design_quote, design_webmenu, design_offer, design_tabs,
              design_article, design_story, design_estimate, design_casestudy, design_holiday,
              design_backtotop, design_hotspots, design_giftcard, design_panels,
              design_reviewask, design_marquee, design_finder, design_pricelist, design_splitrows,
              design_promise,
              skillscan]  # design tools
ABILITIES += [alfred_mail, alfred_replies]  # Alfred's own email account and reply drafts for new mail
ABILITIES += [kinetic_site]  # the Kinetic website: sign-ups, briefs, email series, ad plans
ABILITIES += [kinetic_find, kinetic_sales, kinetic_outreach, kinetic_invoices]  # Kinetic Web Designs: find clients, quote, track outreach, invoice
ABILITIES += [kinetic_briefing, kinetic_calendar]  # Kinetic: morning money briefing, content calendar
ABILITIES += [kinetic_premium]  # Kinetic end to end: a premium mock-up by voice, today's DMs to the phone
ABILITIES += [kinetic_reach]  # Kinetic: trade of the week and its base mock-up, walk-in routes, mock-up videos
ABILITIES += [instagram_dms]  # Kinetic: replies to Instagram DMs from people who message first
ABILITIES += [browser]  # Alfred's own web browser (Playwright)
ABILITIES += [desktop]  # owner, 24 Nov 2026: close the user's real browser tabs, read the screen, type, click, search
ABILITIES += [mcpbridge]  # the MCP servers from the Claude desktop app
ABILITIES += [videojoin]  # join video clips (Higgsfield) into one film
ABILITIES += [alfredmem]  # Alfred's own long-term memory (Claude Mem)
ABILITIES += [play]  # owner, 24 Nov 2026: "play X" plays, not just searches
ABILITIES += [standing]  # owner, 24 Nov 2026: what he's told to stop, sticks
ABILITIES += [askclaude]  # owner, 24 Nov 2026: Alfred can ask Claude (read-only) when he is stuck
ABILITIES += [bots, higgsfield_guide]  # every bot in one window, and the Higgsfield guide
ABILITIES += [research]  # owner, 22 Dec 2026: deep research, several searches, clean page text, numbered sources
ABILITIES += [claudetools]  # Claude's free tools: web search/fetch on every route, Word/Excel/PowerPoint/PDF


def defer(tool: dict) -> dict:
    return {**tool, "defer_loading": True}


def client_tool_definitions(settings: Settings) -> list[dict]:
    """Custom tools that run on this machine."""
    tools = [
        {
            "name": "get_weather",
            "description": "Current weather for a city, plus a forecast for the coming days when asked (tomorrow, "
                           "the weekend, the week). Defaults to the user's home city when no city is given.",
            "input_schema": {
                "type": "object",
                "properties": {
                    "city": {"type": "string", "description": "City name, e.g. 'London'."},
                    "days": {"type": "integer", "description": "Days of forecast including today, 1 to 7. Default 1."},
                },
                "additionalProperties": False,
            },
        },
        {
            "name": "get_tasks",
            "description": "The user's open to-do items from their Markdown task list.",
            "input_schema": {"type": "object", "properties": {}, "additionalProperties": False},
        },
        {
            "name": "open_url",
            "description": "Open a web page in the user's own browser so they can see it. Only http(s) URLs.",
            "input_schema": {
                "type": "object",
                "properties": {"url": {"type": "string", "description": "Full http(s) URL."}},
                "required": ["url"],
                "additionalProperties": False,
            },
        },
    ]
    tools.append({
        "name": "move_chat_panel",
        "description": "Move the chat panel (the conversation and typing box) on the user's screen to a corner, "
                       "or back to the centre. The page remembers it.",
        "input_schema": {
            "type": "object",
            "properties": {"position": {"type": "string", "enum": [*CHAT_CORNERS, "centre"]}},
            "required": ["position"],
            "additionalProperties": False,
        },
    })
    tools.append({
        "name": "listen_for_name",
        "description": "Turn name-only listening on or off. On: you ignore speech that doesn't use your name "
                       "(handy with the TV on or guests talking), except follow-ups within 20 seconds of your "
                       "reply. Off: you answer everything you hear. The page remembers it.",
        "input_schema": {
            "type": "object",
            "properties": {"on": {"type": "boolean"}},
            "required": ["on"],
            "additionalProperties": False,
        },
    })
    tools += aboutyou.tool_definitions()
    tools += memory.tool_definitions()
    tools.append(wishes.tool_definition())
    tools += timers.tool_definitions()
    tools += reminders.tool_definitions()
    tools += agenda.tool_definitions()
    tools += health.tool_definitions()
    tools += shopping.tool_definitions()
    for module in ABILITIES:
        tools += [defer(t) for t in module.tool_definitions()] if module not in ALWAYS_LOADED else module.tool_definitions()
    if settings.email_enabled:
        tools.append({
            "name": "check_inbox",
            "description": "The newest emails in the user's inbox (sender, subject, when), to answer 'anything "
                           "important?' or 'did X email me?'. Summarise: pick out what matters and skip adverts "
                           "and newsletters. Read-only; nothing is marked as read.",
            "input_schema": {
                "type": "object",
                "properties": {"hours": {"type": "integer", "description": "How far back, 1 to 168. Default 24."}},
                "additionalProperties": False,
            },
        })
        tools.append({
            "name": "check_deliveries",
            "description": "Order and delivery emails (Deliveroo, Just Eat, Uber Eats, Amazon, couriers) from the "
                           "user's inbox in the last few days, with when they arrived.",
            "input_schema": {
                "type": "object",
                "properties": {"days": {"type": "integer", "description": "How many days back, 1 to 14. Default 3."}},
                "additionalProperties": False,
            },
        })
        tools += filing.tool_definitions()
    if settings.enable_pc:
        tools += pc.tool_definitions()
        tools += [defer(t) for t in pctools.tool_definitions()]  # pc-control
        tools.append(music.tool_definition())
    if settings.enable_screen and not settings.enable_computer:  # the computer toolset has its own screenshot
        tools.append({
            "name": "look_at_screen",
            "description": "Take a screenshot of the user's screen so you can see what they are looking at.",
            "input_schema": {"type": "object", "properties": {}, "additionalProperties": False},
        })
    return tools


async def get_weather(http: httpx.AsyncClient, city: str, days: int = 1) -> str:
    if not city:
        return "No city given and no home city configured (set JARVIS_CITY)."
    geo = await http.get(
        "https://geocoding-api.open-meteo.com/v1/search",
        params={"name": city, "count": 1, "language": "en", "format": "json"},
    )
    geo.raise_for_status()
    places = geo.json().get("results") or []
    if not places:
        return f"Could not find a place called {city!r}."
    place = places[0]
    forecast = await http.get(
        "https://api.open-meteo.com/v1/forecast",
        params={
            "latitude": place["latitude"],
            "longitude": place["longitude"],
            "current": "temperature_2m,apparent_temperature,weather_code,wind_speed_10m,precipitation",
            "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max",
            "forecast_days": days,
            "timezone": "auto",
        },
    )
    forecast.raise_for_status()
    data = forecast.json()
    now, daily = data["current"], data["daily"]
    sky = WEATHER_CODES.get(now["weather_code"], "unknown conditions")
    ahead = "".join(
        f" {day}: {WEATHER_CODES.get(daily['weather_code'][i], 'unknown conditions')}, high {daily['temperature_2m_max'][i]}°C, "
        f"low {daily['temperature_2m_min'][i]}°C, {daily['precipitation_probability_max'][i]}% chance of rain."
        for i, day in enumerate((date.fromisoformat(d).strftime("%A") for d in daily["time"][1:]), start=1)
    ) if days > 1 else ""
    return (
        f"{place['name']}, {place.get('country', '')}: {now['temperature_2m']}°C "
        f"(feels like {now['apparent_temperature']}°C), {sky}, wind {now['wind_speed_10m']} km/h. "
        f"Today: high {daily['temperature_2m_max'][0]}°C, low {daily['temperature_2m_min'][0]}°C, "
        f"{daily['precipitation_probability_max'][0]}% chance of rain.{ahead}"
    )


def inbox_text(settings: Settings, hours: int = 24) -> str:
    """The newest inbox emails, newest first, for Alfred to summarise."""
    cutoff = datetime.now().astimezone() - timedelta(hours=hours)
    mails = [m for m in alerts.fetch_mail(settings, days=max(1, -(-hours // 24)), limit=60)
             if not m.date or m.date >= cutoff]
    if not mails:
        return f"No emails in the last {hours} hours."
    lines = [f"- {m.date:%a %H:%M} " if m.date else "- " for m in mails]
    return f"{len(mails)} emails in the last {hours} hours, newest first:\n" + "\n".join(
        f"{when}from {m.sender}: {m.subject or '(no subject)'}" for when, m in reversed(list(zip(lines, mails))))


def read_open_tasks(tasks_file: str) -> list[str]:
    """Unchecked Markdown checkboxes (`- [ ] ...`) from a file, e.g. an Obsidian note."""
    if not tasks_file:
        return []
    path = Path(tasks_file).expanduser()
    if not path.is_file():
        return []
    tasks = []
    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        for prefix in ("- [ ]", "* [ ]"):
            if stripped.startswith(prefix):
                text = stripped[len(prefix):].strip()
                if text:
                    tasks.append(text)
    return tasks


def get_tasks(settings: Settings) -> str:
    return todo.text(settings)


def is_safe_url(url: str) -> bool:
    parsed = urlparse(url)
    return parsed.scheme in {"http", "https"} and bool(parsed.netloc)


async def open_url(url: str) -> str:
    import names  # owner, 24 Nov 2026: "chef modzo.com" opened the wrong site; our own sites are put right
    url = names.fix_url(url)
    if not is_safe_url(url):
        return f"Refused to open {url!r}: only http(s) URLs are allowed."
    await asyncio.to_thread(webbrowser.open, url)
    return f"Opened {url} in the user's browser."


def capture_screen_jpeg() -> bytes:
    from PIL import Image, ImageGrab  # imported lazily: optional on headless machines

    image = ImageGrab.grab(all_screens=True).convert("RGB")
    image.thumbnail((SCREEN_MAX_EDGE, SCREEN_MAX_EDGE), Image.LANCZOS)
    buf = io.BytesIO()
    image.save(buf, format="JPEG", quality=80)
    return buf.getvalue()


async def look_at_screen() -> list[dict]:
    jpeg = await asyncio.to_thread(capture_screen_jpeg)
    return [
        {
            "type": "image",
            "source": {"type": "base64", "media_type": "image/jpeg", "data": base64.b64encode(jpeg).decode()},
        },
        {"type": "text", "text": "Screenshot of the user's screen, taken just now."},
    ]


async def run_tool(name: str, args: dict, settings: Settings, http: httpx.AsyncClient, page=None) -> str | list[dict]:
    """Execute one client tool. Raises on failure; the caller reports it as an error result.

    A result that is a screen.Shown also pops its card up on the Alfred screen.
    """
    result = await _run_tool(name, args, settings, http, page)
    if isinstance(result, screen.Shown):
        if page:
            await page({"type": "popup", "card": result.card})
        elif result.card.get("kind") != "close":
            return f"{result} (The Alfred page isn't open, so nothing popped up.)"
        return str(result)
    return result


async def _run_tool(name: str, args: dict, settings: Settings, http: httpx.AsyncClient, page=None) -> str | list[dict]:
    if name == "get_weather":
        days = min(max(int(args.get("days") or 1), 1), 7)
        return await get_weather(http, args.get("city") or settings.city, days)
    if name == "get_tasks":
        return get_tasks(settings)
    if name == "open_url":
        return await open_url(args["url"])
    if name in filing.NAMES and settings.email_enabled:
        return await filing.run_tool(name, args, settings)
    if name in aboutyou.NAMES:
        result = await asyncio.to_thread(aboutyou.run_tool, name, args, settings)
        if name == "remember_about_user" and result == "Remembered.":
            await asyncio.to_thread(alfredmem.remember_fact, settings, aboutyou._clean(args["fact"]))
        return result
    if name == "check_inbox" and settings.email_enabled:
        hours = min(max(int(args.get("hours") or 24), 1), 168)
        return await asyncio.to_thread(inbox_text, settings, hours)
    if name in health.NAMES:
        return await asyncio.to_thread(health.run_tool, name, settings)
    if name in agenda.NAMES:
        days = min(max(int(args.get("days") or 1), 1), 31)
        return await agenda.upcoming(http, settings, days)
    for module in ABILITIES:
        if name in module.NAMES:
            if asyncio.iscoroutinefunction(module.run_tool):
                return await module.run_tool(name, args, settings, http)
            return await asyncio.to_thread(module.run_tool, name, args, settings, http)
    if name in shopping.NAMES:
        return await asyncio.to_thread(shopping.run_tool, args, settings)
    if name in reminders.NAMES:
        return await asyncio.to_thread(reminders.run_tool, name, args, settings)
    if name in timers.NAMES:
        return timers.run_tool(name, args, settings)
    if name == "listen_for_name":
        if not page:
            return "The Jarvis page isn't open."
        await page({"type": "wakeword", "on": bool(args.get("on"))})
        return ("Now only answering when called by name (follow-ups within 20 seconds are fine)."
                if args.get("on") else "Now answering everything I hear.")
    if name == "move_chat_panel":
        position = args.get("position")
        if position not in (*CHAT_CORNERS, "centre"):
            raise ValueError("Pick top-left, top-right, bottom-left, bottom-right or centre.")
        if not page:
            return "The Jarvis page isn't open, so there's no chat panel to move."
        await page({"type": "chat", "corner": position})
        return f"Moved the chat panel to the {position.replace('-', ' ')}."
    if name == "request_new_ability":
        return await wishes.request(http, settings, args["title"], args["details"])
    if name == "download_file":
        try:
            path = await memory.download(settings, http, args["folder"], args["url"], args.get("filename") or "")
        except httpx.HTTPError as e:
            raise ValueError(f"The download failed: {e}") from None
        said = f"Downloaded {path.name} ({path.stat().st_size:,} bytes) into the {path.parent.name} folder."
        return screen.Shown(said + " It's on the screen.", screen.file_card(settings, path))
    if name == "open_memory_folder":
        path = (await asyncio.to_thread(memory.folder, settings, args["folder"])).resolve()
        six = {n.lower() for n in memory.names(settings)}
        inner = path.parent != memory.root(settings).resolve() or path.name.lower() not in six  # a star, not a wolf part
        if args.get("on_pc") or inner or not settings.theme.startswith("hud"):  # the HUD panel shows the six
            if inner and page:  # its star on the HUD flares as it opens
                await page({"type": "memory", "star": path.relative_to(memory.root(settings).resolve()).as_posix()})
            await asyncio.to_thread(pc.launch, path)
            return f"Opened the {path.name} folder in File Explorer."
        if not page:
            return "The Jarvis page isn't open, so there's nowhere to show the folder."
        await page({"type": "memory", "open": path.name})
        return f"Opened the {path.name} folder on the HUD."
    if name in ("save_to_memory", "read_memory", "create_memory_folder", "delete_memory_folder", "read_document"):
        return await asyncio.to_thread(memory.run_tool, name, args, settings)
    if name == "check_deliveries" and settings.email_enabled:
        days = min(max(int(args.get("days") or 3), 1), 14)
        return await asyncio.to_thread(alerts.recent_deliveries, settings, days)
    if name == "look_at_screen" and settings.enable_screen:
        return await look_at_screen()
    if name == "apple_music" and settings.enable_pc:
        return await music.apple_music(http, settings, args["query"], args.get("kind") or "song")
    if name in pctools.NAMES and settings.enable_pc:
        return await asyncio.to_thread(pctools.run_tool, name, args, settings)
    if name in pc.NAMES and settings.enable_pc:
        return await asyncio.to_thread(pc.run, name, args)
    raise ValueError(f"Unknown tool: {name}")
