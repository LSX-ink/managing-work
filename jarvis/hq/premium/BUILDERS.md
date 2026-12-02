# Iris and her 3 assistant builders: the rulebook

Owner, 30 Nov 2026: "give Iris 3 assistant builders so 4 mock-ups are built at once. Bark and lead-site mock-ups
first, then email leads, then Instagram DM leads." The queue lives in the HQ brain (hq/agents.py: queue_build,
next_builds, build_done). Each hourly builder run takes up to 4 leads, one per builder (Iris, Ivy, Isla, Indie),
and builds them in parallel. This file is the brief every builder reads first. It replaces the old scratchpad BRIEF.md.

## Order
1. Bark and lead-site leads (Upwork, Fiverr, etc.). Speed matters most here ("first come first serve"). Aim to have the page live within the hour.
2. Email leads (Vera emails only leads with a finished page: brain ready.<id>).
3. Instagram DM leads.

## Every page
- Build it from the business's own content: their website, Instagram, Google listing, photos, real services, real reviews. For a Bark or lead-site job with no business online yet, build from what the job says they want (trade, town, style, pages). Use only content they gave you, and invent nothing.
- Never invent prices, reviews, ratings, guarantees, licence numbers, years in business or awards. Use £ only where their own site or menu shows prices. If they don't publish prices, list services without them.
- Match their brand: colours (including uniforms and vans), logo and fonts.
- Make each page its own design, never a shared template. Every page gets a bespoke 3D scene tied to something only that business has, with animation all through. Never use a generic wrench, pipe, plug, house, hammer, padlock, plate or snowflake.
- Never repeat a 3D idea from USED_3D_IDEAS.md. Add yours to it when you finish (one line, the date and the idea).
- It must clearly beat their current website. If their site is already excellent, don't build. Report "strong site" with the reason.
- Use British English for UK leads and the local spelling elsewhere. Sign off as Kinetic Web Designs. Never mention Claude, AI or Alfred anywhere on the page.
- Booking and call buttons go to their real booking link or phone. Trades get a big tap-to-call button with their real number in the first screen.
- Add `<meta name="robots" content="noindex, nofollow">`. The page lives at kinetic-live\m\<slug>\index.html.
- A link that has already been sent never changes. If that slug exists and was sent, use <slug>-v2.

## The raised standard (owner, 10 Nov 2026). Every page must pass all five checks before it ships.
- Image aspect: each image's rendered ratio is within 7% of its natural ratio, so nothing is stretched.
- Wheel-step scroll at 390 px and 1440 px wide, with no empty sections at any step.
- The phone first screen sells it on its own. The owner and the business open it on an iPhone.
- The page stays within the phone performance budget.
- A side-by-side with their current homepage, where they have one, and ours clearly wins.

## Graphics card (owner, 13 Nov 2026)
Only use the GPU from 3am to 6am. Outside those hours, run every headless browser check with software rendering
(`--disable-gpu --use-angle=swiftshader`), so building carries on all day without touching the owner's graphics card.
Kill only the browsers and servers you started, by exact PID.

## When a page is done
1. Deploy: `npx wrangler pages deploy . --project-name kinetic --branch main --commit-dirty=true`. Run it from kinetic-live.
2. Load the live link and check it once.
3. Record it: `agents.build_done(brain, key, link)`. If it was held back, use an empty link.

## Lead sites (owner, 30 Nov 2026)
- Skip Australian jobs only. South African jobs are welcome on the lead sites. Cold email still skips South Africa and Australia.
- Free only until 14 Dec 2026 on every site: no Bark credits, no Upwork Connects, no Thumbtack fees. Build and reply only for free leads.
- Only go for leads that fit our business model and prices (owner, 2 Dec 2026): check each with `agents.lead_fit(job, budget)`. It must ask for something we sell (websites, shops, Shopify, logos, booking, Google profile, copy) and its budget must reach about £900 for a website (owner, 2 Dec: "we reply to budgets that go up to 900 as that fits our business websites"), Shopify £595, shop £995, logo £150. No budget given still fits. Skip apps, software, ads, social media, photography. Count non-fits as skipped.
- Every reply offers the care plan (owner, 2 Dec 2026): end with `agents.CARE_PLAN_LINE` (let us take care of your website; at checkout pick the care plan that fits the website they have or want: £20 one page, £25 up to 5 pages, £30 more than 5; changes live in under 2 hours; cancel any time).
- Count every lead with `agents.lead_tally(brain, site, seen=.., free_replied=.., paid_skipped=.., au_skipped=..)`. Iris sends the owner the per-site numbers on 14 Dec.
