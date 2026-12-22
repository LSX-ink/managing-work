"""Saves Claude's work log into Alfred's own long-term memory (owner, 24 Nov 2026: "connect alfred to the
conversation and everything we do here"). Usage: python alfred_sync.py <file with notes separated by lines of ===>"""
import sys
sys.path.insert(0, r"C:\Users\Thato\managing-work-hq\jarvis")
import config
import alfredmem

s = config.load() if hasattr(config, "load") else config.Settings()
alfredmem.ensure_running(s)
text = open(sys.argv[1], encoding="utf-8").read()
for block in [b.strip() for b in text.split("\n===\n") if b.strip()]:
    title, _, body = block.partition("\n")
    print(alfredmem.save(s, body.strip()[:3900], title.strip()[:120])[:120])
