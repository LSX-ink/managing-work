"""Tidy: finished TikToks, YouTube Shorts, covers and thumbnails don't stay on the PC.

Owner, 2 Dec 2026: "dont save the tiktoks and the youtube shorts on my pc i download and post from my phone so delete
those from my pc", "even thumbnails dont save on my pc ill download", "but delete after 24 hrs". So each one is sent to
the phone, kept for 24 hours in case it needs downloading again, then deleted. Only these folders, only these kinds of
file: the owner's raw Elgato recordings and long YouTube videos are never touched.
"""
from __future__ import annotations

import time
from pathlib import Path

KEEP_HOURS = 24
VIDEO = {".mp4", ".mov", ".webm"}
IMAGE = {".jpg", ".jpeg", ".png", ".webp"}
SHORT_WORDS = ("tiktok", "short", "reel")
THUMB_WORDS = ("thumbnail", "thumb", "cover")


def _named(p: Path, words) -> bool:
    n = p.name.lower()
    return any(w in n for w in words)


def candidates(home: Path) -> list[Path]:
    """Every finished short-form video, cover and thumbnail the tidy-up looks after, whatever its age."""
    od = home / "OneDrive"
    found: list[Path] = []

    def add(folder: Path, test, deep: bool = False) -> None:
        if folder.is_dir():
            for p in (folder.rglob("*") if deep else folder.iterdir()):
                if p.is_file() and test(p):
                    found.append(p)

    is_video = lambda p: p.suffix.lower() in VIDEO
    is_thumb = lambda p: p.suffix.lower() in IMAGE and _named(p, THUMB_WORDS)
    add(od / "Videos" / "TikTok", lambda p: is_video(p) or is_thumb(p))
    add(od / "Videos" / "YouTube", lambda p: (is_video(p) and _named(p, ("short",))) or is_thumb(p))
    add(od, lambda p: is_video(p) and _named(p, SHORT_WORDS))
    add(od / "Desktop" / ".playwright-mcp", lambda p: (is_video(p) and _named(p, SHORT_WORDS)) or is_thumb(p))
    add(od / "Pictures", is_thumb)
    add(od / "Desktop" / "lowkey-lore-videos", is_video, deep=True)
    add(home / "managing-work" / "jarvis" / "memory" / "Work" / "TikTok", is_video, deep=True)
    for work in (home / "lowkey-lore-work", od / "Desktop" / "lowkey-lore-ref"):
        if work.is_dir():
            for out in work.rglob("out"):
                if out.is_dir():
                    add(out, is_video, deep=True)
    return sorted(set(found))


def due(home: Path, now: float | None = None, hours: float = KEEP_HOURS) -> list[Path]:
    """The ones older than 24 hours."""
    cutoff = (now or time.time()) - hours * 3600
    return [p for p in candidates(home) if p.stat().st_mtime < cutoff]


def run(home: Path | None = None) -> tuple[int, int]:
    """Deletes what's due. Returns (files deleted, bytes freed)."""
    n = freed = 0
    for p in due(home or Path.home()):
        try:
            size = p.stat().st_size
            p.unlink()
            n, freed = n + 1, freed + size
        except OSError:
            pass
    return n, freed
