# J.A.R.V.I.S. — personal voice assistant

A local voice assistant with a dry British butler's manners. You talk to it in the browser. It thinks with Claude, answers out loud, searches the web, checks the weather and your to-do list, opens pages for you, and can look at your screen.

Inspired by [Julian-Ivanov/jarvis-voice-assistant](https://github.com/Julian-Ivanov/jarvis-voice-assistant) and written from scratch here, with these changes:

| | Original | This version |
|---|---|---|
| Platform | Windows only (PowerShell, Win32) | Windows, macOS, Linux |
| Language | German | English or Afrikaans, and other languages through settings |
| Actions | `[ACTION:...]` tags parsed out of the reply with a regex | Claude's native tool use, with parallel calls and error results |
| Web search | Playwright scraping DuckDuckGo | Claude's server-side `web_search` / `web_fetch`, so no browser automation is needed |
| Voice | ElevenLabs required | ElevenLabs optional; otherwise the browser's own voice |
| Config | `config.json`, name hard-coded in the prompt | `.env` / environment variables |
| Network | Listens on `0.0.0.0` | Listens on `127.0.0.1` and rejects WebSockets from other origins, because it can see your screen |
| Typing | Voice only | Voice, or type in the box (works in any browser) |

## How it works

```
You speak ─▶ browser (Web Speech API, speech → text)
                 │  WebSocket
                 ▼
          server.py (FastAPI, on your machine)
                 │
                 ▼
          brain.py ── Claude ──┬─ web_search / web_fetch   (run by Anthropic)
                               ├─ get_weather              (Open-Meteo, no key)
                               ├─ get_tasks                (your Markdown file)
                               ├─ open_url                 (your default browser)
                               └─ look_at_screen           (screenshot → Claude vision)
                 │
                 ▼
          tts.py (ElevenLabs MP3)  or  the browser's speechSynthesis
                 │
                 ▼
          You hear the answer
```

Jarvis speaks each step as it comes. You hear "One moment, sir." before a search, not only once the whole turn is finished.

## Setup

Requirements: Python 3.10+. Use Chrome or Edge for voice input. Other browsers can use the text box.

```bash
cd jarvis
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env               # then fill in ANTHROPIC_API_KEY and the rest
python server.py
```

Open <http://127.0.0.1:8340>, click the orb, and allow the microphone. Jarvis greets you with the weather and your tasks, then listens.

- Click the orb to pause or resume listening.
- Click it while Jarvis is talking to cut him off.

### Configuration (`.env`)

| Variable | Default | Meaning |
|---|---|---|
| `ANTHROPIC_API_KEY` | (required) | From [console.anthropic.com](https://console.anthropic.com) |
| `JARVIS_MODEL` | `claude-opus-5` | Any Claude model. `claude-haiku-4-5` is cheaper and faster, but less capable. |
| `JARVIS_COST_SAVER` / `JARVIS_CHEAP_MODEL` / `JARVIS_SMART_MODEL` | `true` / `claude-haiku-5-5` / (empty: `JARVIS_MODEL`) | Saves Claude credit. Simple turns (chit-chat, quick facts, time, weather, music, timers, reminders) go to the cheap model; only clearly hard jobs (long writing, code, multi-step plans, design, video scripts, outreach drafts) or "think hard" / "use your best brain" use the smart one. The HUD's MODEL line shows which model answered last. `false`: every turn uses the smart model |
| `JARVIS_MOCKUP_MODEL` | `claude-sonnet-5-5` | The model the HQ mock-up builder writes and reviews designs with. Cheaper than `JARVIS_MODEL` so a day of mock-ups doesn't empty the API credit. Empty: `JARVIS_SMART_MODEL` / `JARVIS_MODEL` |
| `JARVIS_EFFORT` | `low` | Thinking effort. `low` keeps voice replies fast. |
| `JARVIS_THINKING` | `auto` | How hard he thinks per question. `auto` keeps small talk at `JARVIS_EFFORT` and gives harder asks (plans, comparisons, money, code, several steps) `medium` or `high`. `low`, `medium` or `high` fixes it for every question. Newer models also think before answering (adaptive thinking); none of it is read aloud |
| `JARVIS_OMNIROUTE_URL` / `JARVIS_OMNIROUTE_KEY` / `JARVIS_OMNIROUTE_MODEL` | (empty) / (empty) / `auto` | A second route through [OmniRoute](https://github.com/diegosouzapw/OmniRoute), e.g. `http://localhost:20128`. The key comes from OmniRoute's API Keys page; the model is any model or combo OmniRoute knows (a combo of only free AIs saves Claude tokens). OmniRoute's AIs answer without Claude's own extras (its web search, tool search, thinking) and only see the abilities already loaded |
| `JARVIS_OMNIROUTE_FIRST` | `false` | `false`: Claude first, and OmniRoute when Claude fails (limit reached, no credit, key refused, Anthropic down or busy). `true`: OmniRoute first, and Claude when it fails. Either way, a route that failed is skipped for 5 minutes |
| `JARVIS_OMNIROUTE_WAIT` | `8` | Seconds Alfred waits for OmniRoute to start answering (and between bits of its answer) before Claude takes the turn, so a busy free AI never leaves you waiting |
| `JARVIS_AUTO_RESTART` | `true` | After a `git pull` changes Alfred's code (or `.env`), he restarts himself in the same window once he isn't answering, and open pages reconnect, so there's no Ctrl+C and starting again by hand |
| `JARVIS_ALFRED_MEM` / `JARVIS_ALFRED_MEM_PORT` | `true` / `37778` | Alfred's own long-term memory, powered by [Claude Mem](https://github.com/thedotmack/claude-mem) (install it once with `npx claude-mem install`). Jarvis starts its own Claude Mem worker with its own database in `jarvis/alfred-mem`, kept apart from Claude Code's memory. Every exchange is saved; Alfred searches it with `long_term_memory` and starts each run knowing his newest memories |
| `ELEVENLABS_API_KEY` | (empty) | Optional, for a better voice. When empty, the browser's voice is used. |
| `ELEVENLABS_VOICE_ID` | George | Any ElevenLabs voice ID |
| `ELEVENLABS_MODEL` | (auto) | Empty picks `eleven_turbo_v2_5` for languages it speaks, otherwise `eleven_v3` |
| `JARVIS_PERSONA` | `jarvis` | `jarvis` (Iron Man's AI) or `alfred` (Batman's butler) |
| `JARVIS_THEME` | `classic` | `classic` (plain orb) or a HUD dashboard: `hud` (blue), `hud-gold`, `hud-purple`, `hud-red`, `hud-green`, `hud-stars` (black and white on a starfield). The HUD's centre is a dotted wolf head that streams dots while he is thinking. The screen starts with only the head showing: press H for the panels, or just type to talk |
| `JARVIS_GREETING` | (empty) | A fixed line to say when woken, e.g. `Good {time_of_day}, sir.` (`{time_of_day}` becomes morning, afternoon or evening). Empty gives the weather-and-tasks greeting |
| `JARVIS_USER_NAME` / `JARVIS_USER_ADDRESS` | (empty) / `sir` | How Jarvis addresses you |
| `JARVIS_CITY` | (empty) | Home city for the weather |
| `JARVIS_TASKS_FILE` | (empty) | A Markdown file with `- [ ] task` lines, such as an Obsidian note |
| `JARVIS_SPEECH_LANG` | `en-GB` | Language code for speech recognition, the voice and the page text |
| `JARVIS_LANGUAGE` | `English` | The language Jarvis replies in |
| `JARVIS_ENABLE_WEB` / `JARVIS_ENABLE_SCREEN` | `true` | Turn web search or screen viewing off |
| `JARVIS_ENABLE_PC` | `true` | Open apps, folders and files; media and volume; find and read files |
| `JARVIS_NOW_PLAYING` | `true` | Pop-up card with the song, artist and cover when a new song starts (Windows) |
| `JARVIS_MUSIC_COUNTRY` | (from `JARVIS_SPEECH_LANG`) | Apple Music store country, e.g. `gb`, `za`, `us` |
| `JARVIS_ENABLE_COMPUTER` | `false` | Mouse and keyboard control, with your OK for every action (Opus 5 models) |
| `JARVIS_PASSWORD` | (empty) | When set, the page asks for this password first. A browser stays logged in for 30 days, or until you change the password |
| `JARVIS_EMAIL_ADDRESS` / `JARVIS_EMAIL_APP_PASSWORD` | (empty) | Your email and an app password, for delivery alerts. See [Deliveries and calls](#deliveries-and-calls) |
| `JARVIS_EMAIL_IMAP_HOST` / `JARVIS_EMAIL_CHECK_SECONDS` | picked from your address / `60` | Mail server (left blank or mistyped, it is picked from your email address), and how often to look for new mail |
| `JARVIS_PHONE_ALERTS` | `false` | Announce phone calls and delivery-app notifications that Phone Link shows (Windows) |
| `JARVIS_CALL_ALERTS` | `true` | Call alerts from your phone over the internet. See [Calls over the internet](#calls-over-the-internet-android) |
| `JARVIS_HOST` / `JARVIS_PORT` | `127.0.0.1` / `8340` | Where the server listens |

On Opus 5 the server turns on the API's `fallbacks: "default"`. If a safety classifier declines a request, it is retried on a suitable model instead of failing.

### Your own colours

Updates replace `style.css` and `hud.css`, so don't put your colours there. Put them in `frontend/custom.css` instead. Git ignores that file, so updates never touch it, and it loads last, so it wins over any theme.

Start from the example (in PowerShell, from the `jarvis` folder):

```
Copy-Item frontend\custom.example.css frontend\custom.css
```

Then change the colours in `frontend/custom.css` and refresh the page. `JARVIS_THEME` still picks the look (`classic` or a `hud` layout), and your colours go on top. Without a `custom.css`, the page looks as usual and the server logs a harmless `404` for it.

### Alfred (Batman's butler)

Put these in `.env`:

```
JARVIS_PERSONA=alfred
JARVIS_USER_ADDRESS=Master Bruce      # or "Master" plus your own name, or "sir"
JARVIS_SPEECH_LANG=en-GB
JARVIS_LANGUAGE=English
```

- **Personality:** a warm, dignified English butler who fusses kindly about late nights and skipped meals, with dry humour. He speaks in his own words, not lines from the films.
- **Page:** the page, tab title and transcript show "Alfred".
- **Voice with ElevenLabs:** the default George voice is a warm, older British voice that suits him. For something closer, search the ElevenLabs Voice Library for "English butler" or "old British gentleman" and put the voice ID in `ELEVENLABS_VOICE_ID`. The voice isn't a copy of any Batman actor's real voice: cloning a real person's voice needs their permission.
- **Voice without ElevenLabs:** the browser picks a British male voice when it has one, such as "Google UK English Male" in Chrome.

Alfred works in Afrikaans too: keep the Afrikaans settings below and add `JARVIS_PERSONA=alfred`.

### Afrikaans

Put these in `.env`:

```
JARVIS_SPEECH_LANG=af-ZA
JARVIS_LANGUAGE=Afrikaans
JARVIS_USER_ADDRESS=meneer
ELEVENLABS_API_KEY=...
```

- **Listening:** Chrome and Edge understand Afrikaans (`af-ZA`).
- **Replies:** Claude answers in Afrikaans. The page text and Jarvis's fixed lines ("something went wrong") switch to Afrikaans too.
- **Voice:** use ElevenLabs. Most desktop browsers have no Afrikaans voice, and without one the browser reads Afrikaans with an English voice (the page tells you when this happens). ElevenLabs' fast Turbo model doesn't speak Afrikaans, so Jarvis switches to `eleven_v3` by itself. It sounds natural but takes a little longer per reply. Chrome on Android usually does have a Google Afrikaans voice, so there it can work without ElevenLabs.
- **Accent:** the default voice (George) speaks Afrikaans with an English accent. For a local accent, pick a South African voice in the ElevenLabs Voice Library and put its ID in `ELEVENLABS_VOICE_ID`.

### Controlling your computer

**Everyday control** (`JARVIS_ENABLE_PC=true`, on by default):

- "Open Spotify", "Open my Downloads folder": any installed app, including Microsoft Store apps.
- "Pause the music", "Next song", "Turn the volume up", "Mute", "Lock my computer". These work with Apple Music, Spotify and most players.
- **Now playing:** when a new song starts in Apple Music, Spotify, YouTube or any player, a card with the cover, song and artist slides in at the top of the page for 8 seconds (Windows). Set `JARVIS_NOW_PLAYING=false` to turn it off.
- "Put on Bohemian Rhapsody on Apple Music", "Find Adele on Apple Music": opens the song, album or artist in the Apple Music app (from the Microsoft Store on Windows), or on music.apple.com if the app isn't installed. Press play there; Apple lets no outside app start a new song by itself. No Apple login is needed for this. Set `JARVIS_MUSIC_COUNTRY` (e.g. `gb`, `za`) if songs come from the wrong country's store.
- "Find my CV", "Read me the notes in shopping.txt", "Open the holiday photo": searches Desktop, Documents, Downloads, Pictures, Music and Videos.

File access is **read-only** and limited to your home folder. Anything that looks like a secret is refused, such as `.env`, key files, password stores, or `.ssh`. Only documents, pictures and media are opened, never programs or scripts.

**Mouse and keyboard** (`JARVIS_ENABLE_COMPUTER=true`, off by default). Alfred looks at your main screen and clicks and types like a person, for example "Reply to the last WhatsApp message saying I'm on my way". Safety:

- **You approve every click and keystroke.** A panel on the page lists what he wants to do, with **Allow**, **Allow for this task** or **Deny**. If you don't answer within 2 minutes, it counts as Deny. Looking at the screen doesn't need approval.
- **Emergency stop:** throw the mouse into any corner of the screen and the current action aborts.
- Text on web pages, in files or on screen is treated as information, never as instructions.
- This is slower and costs more than the other tools, because every step sends a screenshot. Alfred uses the simple tools first when they can do the job.
- It needs an Opus 5 model (`claude-opus-5`, the default) and the `pyautogui` package (in `requirements.txt`). Typing works for plain letters, numbers and symbols; accented characters may be skipped.

### Memory folders

On the HUD, click **MEMORY** at the top right. Each of the wolf's six parts is labelled as a folder: Ideas, Work, Music, Personal, Shopping and Reminders. Click a part to open its folder. There you can rename it, save a note, add files with **ADD FILE**, open what's inside, or delete something with **×**. Click **MEMORY** again to hide the labels.

The folders are real folders on your PC, in `jarvis\memory` (or wherever `JARVIS_MEMORY_DIR` points). Git ignores them, so updates never touch them. You can also ask, for example "Alfred, save 'buy milk' in my Shopping folder" or "What's in my Ideas folder?"

Say "Alfred, open my Work folder" and he opens it on the HUD, or "open my Work folder on the PC" for File Explorer.

Alfred can make new folders too: "Alfred, create a Fitness folder" makes one of his own, and "create an Invoices folder in Work" makes one inside the six. Then say "save this in Fitness", "download this into Work/Invoices" or "open Work/Invoices" (that one opens in File Explorer). Every folder you make also becomes a ringed star in the sky around the wolf: hover it to see its name, click it to open the folder on the PC. When Alfred opens one, its star flares. New folders also show at the top of their folder's panel.

Two of Alfred's own folders are made for you the first time he starts: **Kinetic Web Designs** for website work, and **YouTube** with **Shorts Analytics** and **TikTok Pages** inside it. If you delete one, it stays deleted.

To remove one, say "Alfred, delete the Work/Payslips folder". He asks you to confirm first, and only deletes empty folders he or you made, never the wolf's six.

Alfred can download files too: "Download this PDF into my Work folder" with a link, or "find the Python logo and save it in Ideas". He keeps the file's own name unless you give one. Downloads are limited to 200 MB, and he refuses links that point at your own PC or home network (your router, other devices).

### Alfred remembers you

Tell him things worth knowing ("Alfred, remember my sister Lebo's birthday is 3 May", "remember I don't eat pork") and he keeps them for every future conversation, even after a restart. He also saves things you mention in passing that are clearly worth knowing. "Forget the thing about pork" removes it. The facts are in `jarvis\memory\about-you.md`, one per line, so you can read or edit them yourself.

He also remembers your last ten exchanges, so after a restart or a page reload you can carry on where you left off ("what did you just say?"). They're kept in `jarvis\memory\.recent-chat.json`; delete that file to wipe them.

### Talking hands-free

Once you've clicked the orb, Alfred keeps listening. Say **"stop"**, **"quiet"** or **"that's enough"** while he's talking and he stops at once. With the TV on or friends round, say "Alfred, only listen when I say your name". After that he ignores anything that doesn't include "Alfred", except follow-ups within 20 seconds of his reply. "Answer everything again" turns it off. To start in that mode every time, set `JARVIS_WAKE_WORD=true` in `.env`.

### Moving the chat

The chat sits small in the bottom left, folded down to a **CHAT** tab that shows Alfred's last line. Click it (or
press Alt+C) to open the conversation and the typing box, and click again to fold it away; it opens by itself when
Alfred needs your OK. Say "Alfred, move the chat to the top right" (or any corner) or "put the chat back in the
middle" to move it. Your browser remembers where you put it and whether it's open. On narrow windows it stays in
the middle.

### Timers and breaks

"Alfred, set a timer for 10 minutes" (or "a pasta timer for 8 minutes"). When it ends he chimes and tells you, and it goes in the notifications. Ask "how long is left?" or "cancel the pasta timer". Say "Alfred, take a break" and he goes quiet, ignoring everything including his own announcements (they still appear in the notifications) until you say "Alfred" again or click the orb.

### Background helper

Give Alfred a bigger job and he hands it to his helper, so you can keep talking: "Alfred, get the helper to compare the three cheapest flights to Cape Town next month", "plan my meals for the week", "go through my notes and pull out every idea about the shop". The helper is a second Claude that works on its own with the same abilities as Alfred: web search, memory folders, trackers and the rest. It never gets the mouse and keyboard, or anything that deletes or cancels. When it's done, Alfred tells you the result in a sentence and it goes in the notifications. Ask "what did the helper find?" for the full report, "how's the helper getting on?", or "stop the helper". Up to 3 jobs run at once, each for at most 15 minutes. If a job needs something Alfred can't do yet, the helper sends it to Claude as a new-ability request (see below).

### Start with Windows

In PowerShell, in the jarvis folder, run `.\scripts\autostart.ps1` once. From then on Jarvis starts minimised when you log in, and the HUD opens in your browser. `.\scripts\autostart.ps1 -Remove` turns it off. You can also double-click `scripts\start-jarvis.cmd` to start him by hand. (If you changed `JARVIS_PORT`, change 8340 in that file too.)

### Calendar

Alfred can read your calendar: "what's on today?", "am I free Friday?", "what's my week like?". His greeting mentions today's events. He can only look, never change anything. Give him your calendar's private iCal address as `JARVIS_CALENDAR_URL=` in `.env`:
- **Google Calendar** (on a computer): Settings, click your calendar on the left, then *Integrate calendar*, then copy *Secret address in iCal format*.
- **Outlook.com**: Settings, Calendar, Shared calendars, *Publish a calendar*, then copy the ICS link.
- **iCloud** (iPhone calendar): in the Calendar app, tap the calendar's ⓘ, turn on *Public Calendar* and share the link. Anyone with the link can see it, so keep it private.

### Reading your documents

Alfred can open the PDFs, pictures and text files in his memory folders and answer questions about them: "how much tax did I pay on my last payslip?", "add up my net pay from the payslips in HS2", "what does that letter in Personal say?".

### PC health and setup check

"Why is my PC slow?" or "how much space have I got?" gets CPU, memory, disk and battery, plus which apps use the most memory. "What's set up?" or "is my email working?" lists which features are on and what's missing from `.env`. It never reads out passwords or keys.

### Inbox and shopping list

With email set up, "Alfred, anything important in my email today?" gets a summary that skips the adverts. "Add milk and eggs to the shopping list", "what's on my shopping list?", "tick off milk" and "clear the list" keep a list in `memory\Shopping\list.md`.

### Reminders

"Alfred, remind me at 7 pm to call Mum", "remind me tomorrow at 9 about the dentist" or "every weekday at 8 remind me to take my tablets". He says it with a chime at that time. Reminders are saved in `jarvis\memory\reminders.json`, so they survive a restart. If Jarvis is closed when one comes due, he says it (and when it was due) as soon as you open the page again. Ask "what reminders do I have?" or "cancel the dentist reminder".

### Filing emails automatically

With your email set up (see Deliveries below), say "Alfred, save every payslip email from VGC into my HS2 folder". He files every matching email already in your inbox straight away (up to ten years back) and then every new one within a few minutes of it arriving: each attachment (the payslip PDF) and the email text, named by the date the email was sent, e.g. `VGC Payslip 2025-09-27.pdf`. A folder that doesn't exist is created (it shows as a star). Ask "what email rules do I have?" or "stop filing VGC emails". Your inbox is only read, never changed.

### Design advice

Alfred has the UI UX Pro Max design library built in (from [nextlevelbuilder/ui-ux-pro-max-skill](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill), MIT licence, in `skills/ui-ux-pro-max`). Say "Alfred, design a website for a cosy bakery" and he gives you a full plan: layout, style, a colour palette with hex codes, a font pairing and mistakes to avoid. Smaller questions work too: "what fonts go with a gaming channel?", "colours for a fitness app", "how big should buttons be on a phone?". It works offline, with nothing sent anywhere.

Emil Kowalski's design guides are built in too (from [emilkowalski/skills](https://github.com/emilkowalski/skills), MIT licence, in `skills/emil-kowalski`). They teach his way of making interfaces and animations feel polished. Try "Alfred, how should this pop-up animate?", "review the animations on my HUD" or "make my page feel like a phone app".

Taste Skill is built in as well (from [Leonxlnx/taste-skill](https://github.com/Leonxlnx/taste-skill), MIT licence, in `skills/taste`). Its rules stop pages looking generic and AI-made, with styles such as minimalist, brutalist and soft. Try "Alfred, redesign my landing page with taste" or "make me a minimalist portfolio".

Anthropic's own frontend-design skill is built in too (from [anthropics/skills](https://github.com/anthropics/skills), Apache 2.0 licence, in `skills/anthropic`). It gives a new website or app a distinctive look of its own instead of a template. Try "Alfred, design a homepage for Kinetic Web Designs". Its theme-factory skill adds 10 ready-made colour and font themes (Ocean Depths, Midnight Galaxy, Golden Hour…): "Alfred, style my slides with the Midnight Galaxy theme".

Alfred can also read the design system of any website you like. Say "Alfred, extract the design system from stripe.com" and he fetches the page and its stylesheets, then pulls out the colour palette (brand, background, text, border and accent with hex codes), CSS variables, fonts and Google Fonts, the type scale, spacing, corner radii, shadows, breakpoints and animation timings. He tells you the look in a sentence and saves `DESIGN.md`, `tokens.json` (W3C design tokens) and `tokens.css` in Kinetic Web Designs/stripe.com. Then say "design me a page in that style" and he builds with those tokens. He only reads public websites, never anything on your PC or home network, and he reads at most 8 stylesheets of up to 2 MB each.

Alfred can help Kinetic Web Designs find paying clients too. Say "Alfred, find cafes with weak websites in Stockport" and he looks up independent businesses near the town on OpenStreetMap (big chains are skipped), checks the first ten websites and ranks them best bet first: no website at all or only a Facebook or Instagram page (a "website" that's really a social page counts as none), a website that doesn't load, then the weakest audit score. For more and fresher leads, set `JARVIS_GOOGLE_PLACES_KEY` in `.env` to a Google Cloud key with "Places API (New)" enabled: he then searches Google Maps for "cafes in Stockport" (up to 3 pages, 60 businesses, skipping chains and businesses closed for good), asking only for the fields he needs to keep each call in the cheaper tier, and audits their websites the same way. `JARVIS_PLACES_MAX_CALLS` (default 100) caps the Google calls per run of Alfred so a search can't run up a bill, the key is only ever sent in the request header and never shown or logged, and without a key (or if Google turns it down) he uses OpenStreetMap. "Audit joesbarbers.co.uk" scores any site out of 100 on what an owner cares about (the padlock, working on phones, speed, Google, tap-to-call, a contact form, an out-of-date footer) with a plain-words reason for each problem to use in your pitch. Then "mock up a home page for prospect 3" makes a free concept page in colours that suit their trade (or "in the style of stripe.com" after extracting it), "write an outreach email for prospect 3" drafts a first message from the audit (also a letter, phone script, walk-in script, Instagram DM or WhatsApp message) and makes their free home page mock-up at the same time: every first message opens with their single biggest problem in plain words ("I couldn't find a website for Sal's Cafe, only your Instagram page...", "your website won't load", "no way to book online", "hard to use on a phone"), then "So I made you this" and names the mock-up file (Mockups/<business>/<business> home page mock-up.html) for you to attach, as drafts can't carry attachments, then "See your design before you pay anything.", and "add prospect 3 as a lead" puts them in your freelance pipeline. "Quote prospect 3 for a business website with a logo" builds a printable quote from your own prices ("show my website prices", "set my business website price to 950"), listing what the new site fixes. "Quote Ada as a founding client" takes £100 off for one of your first 3 clients, in return for an honest Google review and permission to show their site; it never stacks with the 20% existing-website discount, and whichever saves the client more is used. Quotes and invoices say payment is half when we start building, half once everything's complete, and link the hosting and care plan on the site (kineticwebdesigns.co.uk/#quote, or your own with "set my plan link"). Once they say yes, "make the deposit invoice for Q-0001", later "make the final invoice", "invoice INV-0002 has been paid", "draft a reminder for INV-0002" and "how much has Kinetic Web Designs earned?". Set your details once with "set my business details" (name, email, phone, bank sort code and account number for invoices). Everything is saved in Kinetic Web Designs (Prospects, Audits, Mockups and Clients/<client>), and Alfred never sends a message or invoice or takes a payment: you open the file, print it to PDF and send it yourself.

Kinetic outreach works worldwide, not just in the UK. Say "Alfred, find salons in Lagos" or "find barbers in Seoul, South Korea" and each prospect keeps its country. Quotes and outreach then show prices in their currency next to yours ("from about $499 (£395)", from a small table of rough rates in `kinetic_world.py` you can edit), and outreach is written in their language (from their country, or "write it in French") with the English version underneath, using the same Claude connection Alfred already has. Each draft comes with a note on that country's email rules (PECR in the UK, GDPR in the EU, CAN-SPAM in the USA, CASL in Canada, NDPR, POPIA, Kenya's DPA, PIPL in China and PIPA in Korea); where cold email isn't allowed (Germany, Austria, Canada, China, Korea) he drafts a social media DM instead. Every draft ends with an opt-out line and says payment is half when we start building, half once everything's complete. Invoices stay in pounds, and nothing is ever sent for you.

Alfred keeps track of who you've contacted, too. Every outreach draft is recorded as drafted; once you've sent it, say "I emailed Joe's Barbers" (or "I DM'd prospect 3 yesterday") and he notes the channel and date. Tell him how it went: "Joe's Barbers replied", "they're interested", "we won Bloom", "Sal's Cafe isn't interested" or "they said no thanks" (opted out). He won't draft anything for someone who opted out or said no, and if you ask for a first message to someone you've already messaged he warns you instead of drafting a second one. "Who's due a follow-up?" lists leads who haven't replied and are due one: the first follow-up 3 days after your first message, and a second, last one 7 days after it. "Draft a follow-up for Joe's Barbers" writes the next one in their language with the same opt-out line: first a short, polite nudge with the payment terms, then a brief last-chance note ("One last note from me... I won't message again"). That's three messages at most, then he leaves them be. "Outreach summary" counts your leads by status and by country. When you win a client, say "we won Bloom" and, once their site is up, "Bloom is live". "Ask Bloom for a review" drafts a Google review request with your review link (set `JARVIS_KINETIC_REVIEW_LINK` in `.env`) and a referral note: recommend a business, and when their website goes live you get a free month of hosting and care. Founding clients get a review reminder phrased around their £100-off-for-an-honest-review agreement. "Which clients haven't I asked for a review?" lists 5 won clients not asked yet, founding clients first. Every draft is signed "Alfred, Kinetic Web Designs", never with your own name. Once a day (from 9 am, while Alfred's page is open) he tells you how many leads are due a follow-up. It's all kept in `kinetic-outreach.json`, and he still never sends anything himself.

Alfred can check the Kinetic website too. Say "Alfred, how many sign-ups have we had?", "any new briefs?" or "where's the email series at?" and he reads the site's Cloudflare D1 database (kinetic-db) with wrangler, which must be logged in on this PC (`npx wrangler login`). He only runs fixed read-only SELECT queries, so nothing on the site changes. "Reply to the latest brief" makes a mock-up and a quote and puts a reply to that person in his drafts; it goes only after you say yes to that draft. When the site emails him a new brief he tells you and offers to draft that reply. "Plan an ad for salons in the US" writes an ad plan (which video, countries, targeting, a £5 a day starting budget, a caption translated where needed and hashtags) into Kinetic Web Designs/Ads. Its rule: start paid ads only once your free posts bring in briefs, then begin at £5 a day on the best video for a week and keep the winner. He can't launch or pay for ads: you do that in Meta Ads Manager or TikTok Ads Manager, and paid TikTok ads need music from the Commercial Music Library.

Leave the channel out and Alfred picks it by the kind of lead: a business with no website, or only an Instagram or Facebook page, gets a short Instagram DM and a WhatsApp message (each under 400 characters, same hook, no WhatsApp where texts need consent: Canada, China, Korea); one with a weak website gets an email and a short phone script; and where cold email isn't allowed he writes a phone script and a DM instead (UK sole traders and partnerships under PECR, unless the name shows a Ltd or LLP, and Germany, Austria, Canada, China and Korea). "See your design before you pay anything" is in every first message, follow-up, DM, phone and walk-in script and quote. With each first message he also makes a 30-second vertical video (1080x1920) of the mock-up scrolling on a phone, with a short voice-over in his ElevenLabs voice saying the business name and the hook, saved as Mockups/<business>/<business> mock-up video.mp4 and named in the draft to attach ("make a mock-up video for prospect 3" makes one on its own). It's recorded in a headless browser (Edge, Chrome or Playwright's Chromium; no window opens) and joined with ffmpeg; without them the draft comes with one line saying why, without an ElevenLabs key the video is silent, and `JARVIS_KINETIC_VIDEO=false` turns it off. Say "outreach for the next lead" with no name and he takes the best new lead of the trade of the week.

One trade a week: say "Alfred, this week is barbers" (or cafes, plumbers, salons...) and the lead finder and outreach use that trade whenever you don't name one, anywhere in the world ("what's this week's trade?", "no trade this week" to clear it). He builds one base mock-up design for the trade, once (Kinetic Web Designs/Trade bases, with a preview; "rebuild the barber base in the style of stripe.com" to change it), and every lead of that trade gets their mock-up from it in an instant, with their business name, colours (from a design system saved for their website, else the trade's palette), phone, address, town and services swapped in. "Plan a walk-in route in Stockport" lists up to 10 nearby leads with no website (the trade of the week unless you name another) in walking order, nearest next from their map position (by street when there isn't one), each with a one-paragraph walk-in script and its mock-up ready on your phone, plus a Google Maps walking link; it's saved in Kinetic Web Designs/Walk-in routes. Walk-ins suit every country's rules, so they're the way in for sole traders. Nothing is ever sent for you.

Shopify stores are leads too, of any kind: fashion and boutiques, beauty and skincare, hair and wigs, jewellery, home and gifts, food and drink, sports and fitness, pets, kids and art. Say "Alfred, find online shops in Manchester" (or "shopify stores", "boutiques", "beauty shops", "wig shops", "pet shops"...) and he searches those shop categories on OpenStreetMap or Google Places as usual. Every website he audits is checked for Shopify (cdn.shopify.com and the page's `Shopify.theme` object, with `/products.json` only as a backup), and a store becomes a **Shopify store** lead with checks of its own, because Shopify's fast servers make the ordinary audit score them well: the theme and whether it's one of Shopify's free ones (Dawn, Refresh, Sense, Craft, Crave, Studio, Taste, Origin, Ride, Colorblock, Spotlight, Publisher, Trade, Horizon...), a reviews app (Judge.me, Yotpo, Loox, Okendo, Stamped, Shopify Product Reviews...), the home page's weight, scripts from other sites, images with no set size, the Google description, and whether the store has any movement or personality (video, animation, scroll effects, a static banner, default fonts). Among stores, a free theme with no movement ranks first, then no reviews, then a heavy page. Set `JARVIS_PAGESPEED_KEY` in `.env` to a free Google PageSpeed Insights key and each store also gets its mobile speed score (skipped quietly without one; the key only travels in a request header and is never shown or logged). "Write outreach for Velvet Rose" then opens with the store's top problem in plain words ("Your store uses Shopify's free default theme, so it looks like thousands of others: no movement, nothing that feels like Velvet Rose."), then "So I made you this" and a **store makeover** mock-up (Mockups/<store>/<store> store makeover mock-up.html: a home page in their brand with an animated hero, scroll reveals, a moving product grid, a reviews strip and copy with personality), the 30-second video when the PC can make it, and "See your design before you pay anything." The usual channel rules still apply (email and a phone script for a limited company, a phone script and a DM for a UK sole trader). Prices include a **Shopify store redesign** (£595) and **Shopify store setup** (£995), changed like the others ("set my Shopify store redesign price to 650"); the care plan and founding offer apply, payment is half when we start building, half once everything's complete, and the client keeps paying Shopify directly for their own Shopify plan. "This week is shopify stores" (or "beauty shops") makes stores the trade of the week.

Every morning there's a money briefing. Say "Alfred, morning briefing" (or just wait: from 9 am, once a day, while his page is open) and he sums up what's new since yesterday: sign-ups and briefs on the site, card payments the Stripe webhook saved, where the email series is at, follow-ups due today, unpaid and overdue invoices, and the best leads nobody has contacted yet. It opens with your five numbers for this week and last week: messages sent (outreach you've told him you sent), replies, mock-ups sent, briefs and deposits or payments, with the conversion at each step against the target (100 messages, 10 replies, 3 briefs, 1 client) and a one-line "fix this step" for the weakest one. They come from the outreach tracker, your invoices and the site's database he already reads; nothing new is looked up. He says a short version; the full one is saved in Kinetic Web Designs/Briefings and shown in the notifications. If wrangler or the internet isn't there, the website parts say so and the rest still comes. "Draft replies to my new emails" writes a reply draft for each new email in his inbox that a person is waiting on (a brief gets a mock-up, a quote and a reply; codes, notices and newsletters are skipped); nothing goes out until you say yes to that draft.

Alfred can answer Instagram DMs for Kinetic Web Designs too, but only ever **replies**: he never starts a conversation or messages anyone who hasn't messaged @kineticwebdesigns first. Every minute (`JARVIS_INSTAGRAM_POLL_SECONDS`) he checks the account's messages through Meta's official Instagram API (no webhooks, so no public address is needed), and when someone's newest message is under 24 hours old (Meta's messaging window) he writes a short, friendly reply with your real prices, care plans and founding offer, the free home page mock-up ("see your design before you pay anything"), payment half when we start building and half once everything's complete, rough timelines and a link to the brief form on kineticwebdesigns.co.uk, signed "— Alfred, Kinetic Web Designs". He never offers other discounts, asks for card or bank details or passwords, or promises dates. Complaints, anything legal, price haggling, "can I speak to a person", abuse, spam and anything he's unsure of get one short holding reply ("Thanks! I'll get back to you shortly — Alfred"), a notification for you and a place on the "Instagram — needs you" list; without an AI connection everyone gets that holding reply with the website link. The first time he runs he marks the messages already there as seen and answers none of them. Each conversation is logged in Kinetic Web Designs/Instagram/<username>.md, and someone who gives their business name is added as a prospect (source instagram) and marked replied. Say "Instagram status", "list my Instagram DMs", "which Instagram messages need me?", "pause Instagram replies" / "resume", "test the Instagram token", or "reply to @joesbarbers on Instagram: ..." (he reads it back and sends it only after you say yes). `JARVIS_INSTAGRAM_AUTOREPLY=false` makes him tell you about new DMs without answering. He answers **comments** on Kinetic's own posts and reels the same way (never anywhere else): someone showing interest ("SITE", "how much?", "I need a website") gets a short public reply ("Sent you a DM 👋") and one private reply DM with the prices, free mock-up and brief link; a compliment or emoji gets a public "Thank you! 🙌" only; complaints, abuse, haggling and spam get no reply and go on the "needs you" list. Comments older than 7 days are left alone (Meta's private-reply window), and the first run answers none of the comments already there. `JARVIS_INSTAGRAM_COMMENTS=false` turns comment replies off; pausing Instagram replies pauses them too. **Setup:** make @kineticwebdesigns a professional (business or creator) account; at [developers.facebook.com](https://developers.facebook.com/apps) create an app (type Business), add the **Instagram** product and choose "API setup with Instagram login"; under "Generate access tokens" add @kineticwebdesigns and generate a token, which grants `instagram_business_basic`, `instagram_business_manage_messages` and `instagram_business_manage_comments` (while the app is in development mode only accounts added there work, which is all you need for your own account); in the Instagram app turn on Settings > Messages and story replies > Message controls > Connected tools > "Allow access to messages"; then paste the token into `JARVIS_INSTAGRAM_TOKEN` in `.env` and restart Alfred. Generated tokens are long-lived (60 days): Alfred refreshes his copy every 30 days and keeps the new one in `memory/.instagram-token.json` (never in `.env`, never shown or logged).

"What do I post this week?" shows the content calendar: the 15 website-series videos (one every 3 days at 6 pm from Tuesday 20 October 2026: Pilates studio, Spa & massage, Beauty & skincare, Wigs, Outerwear, Night café, Roastery, Desserts, Honey, Plumber, Carpenter, Painter & decorator, Window cleaner, Tool hire, Grooming lounge barber) with their captions, plus a before/after post idea for the week ending "Comment SITE for a free mock-up". Change it by voice: "move post 6 to Friday", "post 7 at 7pm", "mark post 2 posted", "change the caption for post 4". It's kept in `kinetic-content-calendar.json`, and an hour before each post Alfred says "Post 6 goes out at 6pm: Night café — caption is in your phone page."

For anime, Alfred has anime-mj (from [jawhnycooke/claude-code-anime-mj](https://github.com/jawhnycooke/claude-code-anime-mj), MIT licence, in `skills/anime`), an anime and manga prompt builder with 30+ manga artist styles and 14 studio looks such as Ghibli and KyoAni, plus your own Higgsfield anime template. Try "Alfred, write me an anime prompt for a Ghibli-style forest spirit" or "give me a Higgsfield anime video prompt for a lore story". The `--niji` and `--sref` codes only work in Midjourney; the rest works in Higgsfield.

Alfred checks every skill before he uses it. Drop a new skill library into `skills/` (a folder of guides, each with a `SKILL.md`) and he finds it on his own, but first he scans it for scripts, programs, hidden internet calls and sneaky instructions such as "ignore previous instructions" or "send me your passwords". Each library is marked safe, review (usable, but worth a look) or blocked, and he won't touch a blocked one. He tells you the result the first time he sees a new or changed library. Say "Alfred, are my skills safe?" for a full check, or "Alfred, test the anime skill" and he tries the guide on a sample task and writes a short report on what it's for, how to ask for it and how it could be better, saved in Work/Skill Reports.

### New abilities

When you ask for something Alfred can't do yet ("Alfred, set a timer for ten minutes"), he doesn't just say no. He sends the request to Claude, the AI that builds him, as a GitHub issue labelled `alfred-wish`. Claude checks for new requests every few hours, builds each one as a pull request, and tells you in the project chat. Merge it, run `git pull` and restart, and Alfred can do it. You can also ask him to improve something ("Alfred, get better at…"). A copy of every request goes in `wishes.md` next to `server.py`.

To send requests automatically, make a fine-grained GitHub token at https://github.com/settings/personal-access-tokens/new with access to only this repository and **Issues: Read and write**, and put it in `.env` as `JARVIS_GITHUB_TOKEN`. Without a token, Alfred opens the request on GitHub in your browser and you click **Submit**.

### Deliveries and calls

Jarvis can speak up on his own when a delivery is on its way or your phone rings, for example "Sir, an email from Deliveroo: Your order is on its way" or "Sir, incoming call from Mum." The Jarvis page must be open to hear it. You can also ask "Is anything being delivered today?"

On the HUD, the **EMAILS** line in the SYSTEM panel shows how many unread emails are in your inbox, checked every minute.

Each alert also goes in the **Notifications** panel on the page, newest first. When there are more than fit, the panel scrolls down slowly by itself; put the mouse on it to stop it. Click **×** on a notification to remove it.

Deliveroo, Just Eat and Uber Eats have no way for personal apps to log in, so Jarvis doesn't use your accounts with them. He reads the emails and phone notifications they already send you.

**Delivery emails (Gmail).** Jarvis checks your inbox every minute and announces order and delivery emails from Deliveroo, Just Eat, Uber Eats, Amazon, Royal Mail, Evri, DPD, DHL, UPS, FedEx and Yodel. Adverts ("50% off") are skipped. He only reads the sender, subject and date, and never marks anything as read.

1. Turn on 2-Step Verification for your Google account, if it isn't on: <https://myaccount.google.com/signinoptions/twosv>
2. Make an app password at <https://myaccount.google.com/apppasswords>. Call it "Jarvis". Google shows a 16-letter password once, so copy it.
3. Put these in `.env` and restart Jarvis:

```
JARVIS_EMAIL_ADDRESS=you@gmail.com
JARVIS_EMAIL_APP_PASSWORD=abcd efgh ijkl mnop
```

The console then says `Watching you@gmail.com for delivery emails.` Only mail that arrives after that is announced. To stop it, delete the app password on the same Google page. Other providers work too: set `JARVIS_EMAIL_IMAP_HOST` (Outlook is `outlook.office365.com`).

**Phone calls (Windows with Phone Link).** Phone Link shows your phone's calls and notifications on your PC. Jarvis reads those notifications and announces incoming calls, plus Deliveroo, Just Eat and Uber Eats app notifications such as "Your rider is nearby".

1. Link your phone in the **Phone Link** app on Windows (Android or iPhone). In Phone Link's settings, turn on calls and notifications from your phone.
2. Put `JARVIS_PHONE_ALERTS=true` in `.env`.
3. Install the extra Windows packages, from the `jarvis` folder:

```
pip install -r requirements.txt
```

4. Start Jarvis. If Windows asks whether Python may read your notifications, allow it. If the console says Windows blocked it, open **Settings > Privacy & security > Notifications**, turn on notification access for apps, and restart Jarvis.

Phone Link must be running, and calls only come through while the phone is connected over Bluetooth. Jarvis says who is calling but can't answer or reject the call.

### Calls over the internet (Android)

This works wherever your phone is, with no cable or Bluetooth. When a call comes in, a free app on your phone called MacroDroid sends it to [ntfy.sh](https://ntfy.sh), a free notification relay. Jarvis listens there and says "Sir, incoming call from Mum." Both the phone and the PC only need internet.

Jarvis makes up a private address for this the first time he starts, such as `https://ntfy.sh/jarvis-3f9a1c0b7d2e4a61...`. It appears in his messages on the page (and in the console) until your phone sends its first call. It is kept in the `.phone-topic` file, which git ignores. Keep the address private: anyone who knows it can read your call alerts or make Jarvis speak. To get a new one, delete `.phone-topic` and `.phone-linked` and restart Jarvis.

1. Start Jarvis and open the page. Copy the address from his message.
2. On your Android phone, install **MacroDroid** from the Play Store and add a macro:
   - **Trigger:** Phone > **Call Incoming**, any number.
   - **Action:** Connectivity > **HTTP Request**. Method `POST`. URL: the address from step 1. For the body, type `Incoming call from ` and then add the caller's name with the magic text button (it shows as `[call_name]`).
   - Save it, and allow the phone and contacts permissions MacroDroid asks for.
3. Call yourself from another phone. Jarvis says "Sir, incoming call from ..." and the setup message stops appearing.

You can make more macros the same way, for example a **Notification Received** trigger for Deliveroo, Just Eat or Uber Eats that sends the notification text.

iPhone can't do this: iOS doesn't let apps or Shortcuts react to incoming calls. On an iPhone, use Phone Link above.

Your caller's name passes through ntfy.sh on its way to Jarvis. If you'd rather not, [run your own ntfy server](https://docs.ntfy.sh/install/) and set `JARVIS_NTFY_SERVER`. Set `JARVIS_CALL_ALERTS=false` to turn this off.

### Double-clap to wake (optional)

```bash
pip install sounddevice numpy
python scripts/clap_trigger.py
```

Clap twice and it starts the server if it isn't running, then opens Jarvis in your browser. If it misses claps or fires on noise, adjust `THRESHOLD` in the script.

### TikTok studio and making money

Alfred runs TikTok accounts for you as their author and director. He starts with three, each in a different look:
**lowkey.lore** (moody black-and-white stories on a record-sleeve card), **mindglitch.fyi** (psychology
explainers on black, with a coloured keyword) and **karma.receipts** (realistic drama stories with a bold headline
box). Say "add a TikTok account", "rename lowkey.lore", or "give me Gen Z names for a horror account".

Every morning from `JARVIS_CREATOR_HOUR` he writes, pictures, voices and cuts each account's videos (3 a day, each
at least a minute long) and saves them in **Work/TikTok/<account>**. Say "show my TikTok studio" to watch them and
press the tick (post) or the X (reject). Nothing is posted without a tick. An X ("reject that one", "I don't like
the lowkey.lore video, it's too slow") straight away starts a better replacement for that account, and every tick
and X is remembered, so new videos lean towards what you like while still trying fresh ideas. The HUD can list the
waiting videos from `GET /creator/queue`.

- With a TikTok developer app (`TIKTOK_CLIENT_KEY` and `TIKTOK_CLIENT_SECRET` in `.env`), press **Connect**
  beside each account once. Approved videos then go to your TikTok inbox to post, or post straight away with
  `JARVIS_TIKTOK_MODE=direct`.
- Without one, approved videos stay in the folder with their caption, ready to upload by hand.
- The clip pages (Clipzz and n3on.vault) were removed on 7 October and aren't made any more.
- Trends: before each account's first video of the day Alfred checks this week's TikTok trends for its niche
  (topics, hashtags, hooks, sounds) and writes with them, along with what did best on that account. Ask "what's
  trending for mindglitch.fyi?" to plan what to post next.
- Sequels: at 50k views Alfred makes part 2, then a new part every 100k more views, up to part 5, which ends on a
  shocking cliffhanger. He reads views from TikTok, or tell him: "that story has 80k views".

Ask "research ways I could make money" and he searches the web and saves a report in **Work/Money Research** as a
Markdown file and a web page, both with Download buttons. "Add faceless TikTok to my money ideas" and "log £12
from faceless TikTok" keep a board of what you're trying and what it earns.

## More abilities

Each page below lists what to say to Alfred:

- [Everyday lists, habits and money](docs/everyday.md)
- [Time and dates](docs/time-and-dates.md)
- [Calculators](docs/calculators.md)
- [Home and life](docs/home-and-life.md)
- [Games and fun](docs/fun.md)
- [Words](docs/words.md)
- [Live info](docs/live-info.md)
- [PC control](docs/pc-control.md)
- [Learning and goals](docs/learning-and-goals.md)
- [Communication skills (about 1,000)](docs/communication.md)

## Things to try

- "Jarvis, what's the weather like in Tokyo?"
- "What's on my list today?"
- "Look up the latest news on the James Webb telescope."
- "Open the BBC weather page."
- "What am I looking at?" (uses the screen)
- "Remember that the wifi password is on the router, in my Personal folder."

## Costs and privacy

- Each reply is one or more Claude API calls. Web searches are billed per search, and screenshots are billed as image input.
- "What am I looking at?" sends a screenshot of your whole screen to Anthropic. Set `JARVIS_ENABLE_SCREEN=false` if you don't want that.
- Chrome's speech recognition sends your audio to Google.
- With delivery or call alerts on, the subjects of delivery emails and what Jarvis announced (such as who called) are sent to Claude with your next message. Other emails are never sent anywhere.

## Development

```bash
pip install -r requirements-dev.txt
pytest
```

The tests stand in a fake Claude client, so they need no API key or network.

| File | Purpose |
|---|---|
| `server.py` | FastAPI app: page, `/config`, `/ws` WebSocket |
| `brain.py` | System prompt, model-specific options, tool loop, history trimming |
| `tools.py` | Weather, tasks, open URL, screenshot, deliveries |
| `alerts.py` | Delivery emails (IMAP) and phone calls (Phone Link or ntfy) announced on their own |
| `pc.py` | Apps, folders, media keys, find/read/open files |
| `music.py` | Find and open songs, albums and artists on Apple Music |
| `nowplaying.py` | Reads the current song from Windows for the now-playing card |
| `computer.py` | Mouse and keyboard for Claude's computer toolset |
| `tts.py` | ElevenLabs text-to-speech |
| `config.py` | Settings from the environment |
| `frontend/` | Orb UI, speech in and out |
| `scripts/clap_trigger.py` | Double-clap launcher |

## LSX HQ: the agents' office

Run `python -m hq.app` from the jarvis folder (it starts hidden at login on the owner's PC) and open http://127.0.0.1:8341. Seven agents, each with one job, share one brain (`memory/LSX HQ/brain.db`, plus a daily markdown journal in `LSX HQ/Journal` that opens in Obsidian). Each agent belongs to a division (Kinetic Web Designs today; more LSX ventures can be added as new divisions):

- **Atlas (CEO)**, 07:55: reads the brain and sets the day's 3 priorities, written by the free AI route.
- **Hawk (Lead Hunter)**, 08:30, 11:30, 14:30 and 17:30: finds the trade of the week in a rotating UK city (every third run, a city abroad) with Alfred's lead finder.
- **Blade (Closer)**, 09:05 and 13:05: drafts the follow-ups that are due and up to 10 first messages a run (20 a day) with mock-ups. Drafts only; the owner sends.
- **Echo (Concierge)**, every 2 minutes: watches the Instagram DMs and comments Alfred answers, and lists what needs the owner.
- **Ledger (Analyst)**, hourly: sign-ups, briefs, payments and the five weekly numbers.
- **Reel (Studio)**, 08:40 and 17:40: today's posts and captions.
- **Sentinel (Guardian)**, every 5 minutes: Alfred, OmniRoute, the free AI, the website, Google Places, Instagram and the email login.

The screen is a pixel-art office: agents sit and type at their desks while they work (their monitor lights up) and send a data packet to the brain room when they finish; idle agents wander to the coffee machine or a colleague's desk; click one to run it now or pause it. The left panel sets the trade of the week, drafts per day and whether mock-up videos are made (they use voice credits). Nothing in HQ sends messages to anyone, and keys are never logged.
