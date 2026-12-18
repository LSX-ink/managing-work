"""Settings, read from environment variables (or a .env file next to this one)."""

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT / ".env")


def _bool(name: str, default: bool) -> bool:
    value = os.getenv(name)
    if value is None or value == "":
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


# IMAP servers for common email providers, used when JARVIS_EMAIL_IMAP_HOST is left empty.
IMAP_HOSTS = {
    "gmail.com": "imap.gmail.com", "googlemail.com": "imap.gmail.com",
    "outlook.com": "outlook.office365.com", "hotmail.com": "outlook.office365.com",
    "hotmail.co.uk": "outlook.office365.com", "live.com": "outlook.office365.com", "live.co.uk": "outlook.office365.com",
    "yahoo.com": "imap.mail.yahoo.com", "yahoo.co.uk": "imap.mail.yahoo.com",
    "icloud.com": "imap.mail.me.com", "me.com": "imap.mail.me.com",
}


@dataclass(frozen=True)
class Settings:
    model: str = os.getenv("JARVIS_MODEL", "claude-opus-5")
    # Cost saver: simple turns (chit-chat, quick facts, timers, music) go to the cheap model, and only hard jobs
    # (long writing, code, planning, design, scripts, outreach) or "think hard" use the smart one.
    cost_saver: bool = _bool("JARVIS_COST_SAVER", True)
    cheap_model: str = os.getenv("JARVIS_CHEAP_MODEL", "claude-haiku-5-5").strip()
    smart_model: str = os.getenv("JARVIS_SMART_MODEL", "").strip()  # empty: JARVIS_MODEL
    # the mock-up builder (hq/premium): a cheaper Claude than JARVIS_MODEL so a day of mock-ups doesn't empty the
    # credit (owner, 28 Oct 2026: "Cheaper Claude"); empty: JARVIS_SMART_MODEL / JARVIS_MODEL as before
    mockup_model: str = os.getenv("JARVIS_MOCKUP_MODEL", "claude-sonnet-5-5").strip()
    # Second route through OmniRoute: its address, its API key, and the model or combo it should use. Empty
    # address: Claude only. Normally the backup when Claude fails (limits, credit, outages).
    omniroute_url: str = os.getenv("JARVIS_OMNIROUTE_URL", "").strip()
    omniroute_key: str = os.getenv("JARVIS_OMNIROUTE_KEY", "").strip()
    omniroute_model: str = os.getenv("JARVIS_OMNIROUTE_MODEL", "auto").strip()
    alfred_mem: bool = _bool("JARVIS_ALFRED_MEM", True)  # Alfred's own long-term memory (Claude Mem)
    auto_learn: bool = _bool("JARVIS_AUTO_LEARN", True)  # notes lasting rules, clients and prices by himself
    alfred_mem_port: int = int(os.getenv("JARVIS_ALFRED_MEM_PORT", "37778"))  # not 37777: that's Claude Code's
    auto_restart: bool = _bool("JARVIS_AUTO_RESTART", True)  # restart by itself when its code changes (git pull)
    # ...and when he crashes, or stops answering for this many minutes (0 turns the freeze check off)
    freeze_minutes: float = float(os.getenv("JARVIS_FREEZE_MINUTES", "3") or 3)
    # With no Alfred page open for a couple of minutes, reminders and every heads-up go to your phone instead of
    # waiting for you to open the HUD (needs phone push on)
    away_push: bool = _bool("JARVIS_AWAY_PUSH", True)
    # Thinking for himself: every so often he looks things over and raises one useful suggestion (thinking.py)
    thinking: bool = _bool("JARVIS_THINKING", True)
    think_minutes: int = int(os.getenv("JARVIS_THINK_MINUTES", "45") or 45)
    think_per_day: int = int(os.getenv("JARVIS_THINK_PER_DAY", "4") or 4)
    omniroute_wait: float = float(os.getenv("JARVIS_OMNIROUTE_WAIT", "8") or 8)  # seconds to wait for the free AI to start
    omniroute_first: bool = _bool("JARVIS_OMNIROUTE_FIRST", False)  # on: OmniRoute first, Claude when it fails
    effort: str = os.getenv("JARVIS_EFFORT", "low")
    # auto: more thought for harder questions, JARVIS_EFFORT for small talk; low, medium or high fixes it
    thinking: str = os.getenv("JARVIS_THINKING", "auto").strip().lower()
    user_name: str = os.getenv("JARVIS_USER_NAME", "")
    user_address: str = os.getenv("JARVIS_USER_ADDRESS", "sir")
    city: str = os.getenv("JARVIS_CITY", "")
    tasks_file: str = os.getenv("JARVIS_TASKS_FILE", "")
    currency: str = os.getenv("JARVIS_CURRENCY", "GBP").strip().upper() or "GBP"
    speech_lang: str = os.getenv("JARVIS_SPEECH_LANG", "en-GB")
    language: str = os.getenv("JARVIS_LANGUAGE", "English")
    persona: str = os.getenv("JARVIS_PERSONA", "jarvis").strip().lower()
    theme: str = os.getenv("JARVIS_THEME", "classic").strip().lower()  # "classic" orb or "hud" dashboard
    wake_word: bool = _bool("JARVIS_WAKE_WORD", False)  # only answer speech that uses Alfred's name
    greeting: str = os.getenv("JARVIS_GREETING", "").strip()  # fixed wake-up line; empty = weather and tasks
    elevenlabs_api_key: str = os.getenv("ELEVENLABS_API_KEY", "")
    elevenlabs_voice_id: str = os.getenv("ELEVENLABS_VOICE_ID", "JBFqnCBsd6RMkjVDRZzb")
    elevenlabs_model: str = os.getenv("ELEVENLABS_MODEL", "")  # empty: picked from speech_lang
    enable_screen: bool = _bool("JARVIS_ENABLE_SCREEN", True)
    enable_web: bool = _bool("JARVIS_ENABLE_WEB", True)
    tool_search: bool = _bool("JARVIS_TOOL_SEARCH", True)  # load most abilities only when needed
    enable_pc: bool = _bool("JARVIS_ENABLE_PC", True)  # open apps/folders/files, media keys, read files
    enable_computer: bool = _bool("JARVIS_ENABLE_COMPUTER", False)  # mouse + keyboard, each action confirmed
    # mouse + keyboard without the Allow/Deny card: when you tell Alfred to do something he just does it (owner,
    # 25 Oct 2026). Set JARVIS_COMPUTER_AUTO_ALLOW=0 to bring the card back. Slam the mouse into a corner to stop him.
    computer_auto_allow: bool = _bool("JARVIS_COMPUTER_AUTO_ALLOW", True)
    host: str = os.getenv("JARVIS_HOST", "127.0.0.1")
    port: int = int(os.getenv("JARVIS_PORT", "8340"))
    password: str = os.getenv("JARVIS_PASSWORD", "")  # empty: no login page
    # Extra web addresses Alfred answers on (comma separated), besides localhost, IPs, PC names and *.ts.net
    allowed_hosts: tuple = tuple(h.strip().lower() for h in os.getenv("JARVIS_ALLOWED_HOSTS", "").split(",") if h.strip())
    memory_dir: str = os.getenv("JARVIS_MEMORY_DIR", "").strip() or str(ROOT / "memory")  # the brain's folders
    # Delivery emails: IMAP login (for Gmail, an app password, not your normal one)
    email_address: str = os.getenv("JARVIS_EMAIL_ADDRESS", "").strip()
    email_app_password: str = "".join(os.getenv("JARVIS_EMAIL_APP_PASSWORD", "").split())  # Google shows it with spaces
    email_imap_host: str = os.getenv("JARVIS_EMAIL_IMAP_HOST", "").strip()  # empty: picked from the address
    email_check_seconds: int = int(os.getenv("JARVIS_EMAIL_CHECK_SECONDS", "60"))
    # Alfred's own mailbox (alfred_mail.py): his address for every account he signs up for, and for business papers
    # His identity: every account he has (TikTok, YouTube, Kick, Higgsfield, sign-ups) uses this address.
    alfred_email_address: str = os.getenv("JARVIS_ALFRED_EMAIL_ADDRESS", "alfredw.lsx@gmail.com").strip()
    alfred_email_app_password: str = "".join(os.getenv("JARVIS_ALFRED_EMAIL_APP_PASSWORD", "").split())
    # Kinetic Web Designs: your Google review link for review-request drafts (kinetic_outreach)
    kinetic_review_link: str = os.getenv("JARVIS_KINETIC_REVIEW_LINK", "").strip()
    # Kinetic outreach: a 30-second mock-up video with each first message (needs Playwright and ffmpeg)
    kinetic_video: bool = _bool("JARVIS_KINETIC_VIDEO", True)
    # Google Places API (New) for the client finder; empty: OpenStreetMap. The cap stops a run running up a bill.
    google_places_key: str = os.getenv("JARVIS_GOOGLE_PLACES_KEY", "").strip()
    places_max_calls: int = int(os.getenv("JARVIS_PLACES_MAX_CALLS", "100") or 100)
    # Google PageSpeed Insights (free key) for a Shopify store's mobile speed score; empty: skipped. Never logged.
    pagespeed_key: str = os.getenv("JARVIS_PAGESPEED_KEY", "").strip()
    # Instagram DMs (instagram_dms.py): a long-lived Instagram user access token for the business account. Alfred only
    # replies to people who message first. The token is only sent in requests, never shown or logged.
    instagram_token: str = os.getenv("JARVIS_INSTAGRAM_TOKEN", "").strip()
    instagram_autoreply: bool = _bool("JARVIS_INSTAGRAM_AUTOREPLY", True)  # off: tell you about new DMs, don't answer
    instagram_poll_seconds: int = int(os.getenv("JARVIS_INSTAGRAM_POLL_SECONDS", "60") or 60)
    instagram_comments: bool = _bool("JARVIS_INSTAGRAM_COMMENTS", True)  # answer comments on our own posts too
    phone_alerts: bool = _bool("JARVIS_PHONE_ALERTS", False)  # calls and delivery apps via Phone Link (Windows)
    # Calls over the internet: your phone posts to a private ntfy topic that Jarvis makes up himself
    now_playing: bool = _bool("JARVIS_NOW_PLAYING", True)  # pop-up card when a new song starts (Windows)
    music_country: str = os.getenv("JARVIS_MUSIC_COUNTRY", "").strip()  # Apple Music store, e.g. gb, za, us
    phone_relay: bool = _bool("JARVIS_CALL_ALERTS", True)
    ntfy_topic: str = os.getenv("JARVIS_NTFY_TOPIC", "").strip()  # empty: made up and kept in .phone-topic
    ntfy_server: str = os.getenv("JARVIS_NTFY_SERVER", "https://ntfy.sh").strip()
    # And the other way: the alerts that matter go to your phone (the free ntfy app) on a second private topic
    phone_push: bool = _bool("JARVIS_PHONE_PUSH", True)
    health_alerts: bool = _bool("JARVIS_HEALTH_ALERTS", True)  # drive full, HQ or the website down (health.watch)
    phone_push_kinds: str = os.getenv("JARVIS_PHONE_PUSH_KINDS", "briefing,instagram,email,sales,health,weekly")
    calendar_url: str = os.getenv("JARVIS_CALENDAR_URL", "").strip()  # private iCal (.ics) address, read-only
    # New abilities: requests Alfred can't handle go to Claude as GitHub issues on this repository
    github_repo: str = os.getenv("JARVIS_GITHUB_REPO", "LSX-ink/managing-work").strip()
    github_token: str = os.getenv("JARVIS_GITHUB_TOKEN", "").strip()  # empty: open the issue page to click Submit
    # TikTok studio: Alfred makes each account's videos every day and posts only the ones you approve
    creator_daily: bool = _bool("JARVIS_CREATOR_DAILY", True)
    creator_hour: int = int(os.getenv("JARVIS_CREATOR_HOUR", "7"))  # start making the day's videos from this hour
    creator_voice: str = os.getenv("JARVIS_CREATOR_VOICE", "en-GB-RyanNeural").strip()  # free Microsoft voice
    tiktok_client_key: str = os.getenv("TIKTOK_CLIENT_KEY", "").strip()
    tiktok_client_secret: str = os.getenv("TIKTOK_CLIENT_SECRET", "").strip()
    tiktok_mode: str = os.getenv("JARVIS_TIKTOK_MODE", "draft").strip().lower()  # draft (your inbox) or direct
    tiktok_privacy: str = os.getenv("JARVIS_TIKTOK_PRIVACY", "PUBLIC_TO_EVERYONE").strip().upper()
    tiktok_redirect_uri: str = os.getenv("JARVIS_TIKTOK_REDIRECT_URI", "").strip()
    # Clip accounts (Clipzz): Twitch's official API finds the most-viewed clips
    twitch_client_id: str = os.getenv("TWITCH_CLIENT_ID", "").strip()
    twitch_client_secret: str = os.getenv("TWITCH_CLIENT_SECRET", "").strip()
    # Kick clips (n3on.vault) need no keys; with Kick's official app keys the channel is checked first
    kick_client_id: str = os.getenv("KICK_CLIENT_ID", "").strip()
    kick_client_secret: str = os.getenv("KICK_CLIENT_SECRET", "").strip()

    def __post_init__(self) -> None:
        # A blank or mistyped host (an email address, a space) can't connect; pick it from the email address instead.
        host = self.email_imap_host.strip()
        if not host or "@" in host or " " in host:
            domain = self.email_address.rpartition("@")[2].lower()
            host = IMAP_HOSTS.get(domain, "imap.gmail.com")
        object.__setattr__(self, "email_imap_host", host)

    @property
    def big_model(self) -> str:
        """The model for hard jobs: JARVIS_SMART_MODEL, or JARVIS_MODEL when that's empty."""
        return self.smart_model or self.model

    @property
    def email_enabled(self) -> bool:
        return bool(self.email_address and self.email_app_password)

    @property
    def lang_code(self) -> str:
        """Primary language subtag of speech_lang, e.g. 'af' for 'af-ZA'."""
        return self.speech_lang.split("-")[0].lower()


settings = Settings()
