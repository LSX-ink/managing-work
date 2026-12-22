// GET  /api/site-check?url=...   -> a quick check of any website: a score out of 100 and its top 3 problems
// POST /api/site-check {email, url, score, problems, marketing} -> saves the email as a lead and emails them the report
// (owner, 30 Nov 2026: "Free website check on the homepage: enter your web address, get a score and your top 3
// problems; save their email as a lead"). Every finding comes from the page itself; nothing is made up.
import { handle, json, err, readJson, sameOrigin, clampStr } from "../_lib/util.js";
import { isBot, visitorId } from "../_lib/visitor.js";
import { sendMail, escHtml, EMAIL } from "../_lib/mail.js";

const PRIVATE = /^(localhost|127\.|10\.|192\.168\.|172\.(1[6-9]|2\d|3[01])\.|169\.254\.|0\.|\[|.*\.local$|.*\.internal$)/i;
const MAX_BYTES = 2_000_000;

export function normalise(raw) {
  let s = String(raw || "").trim();
  if (!s) return null;
  if (!/^https?:\/\//i.test(s)) s = "https://" + s;
  let u;
  try { u = new URL(s); } catch { return null; }
  if (!/^https?:$/.test(u.protocol) || PRIVATE.test(u.hostname) || !u.hostname.includes(".")) return null;
  return u;
}

// The checks, worst first. points = how much it costs the score; line = what it means for their business.
export function analyse(html, { ms, https, bytes, year = new Date().getFullYear() }) {
  const h = html.slice(0, MAX_BYTES);
  const low = h.toLowerCase();
  const found = [];
  const add = (points, problem, line) => found.push({ points, problem, line });
  if (!/<meta[^>]+name=["']viewport["']/i.test(h)) add(25, "Not made for phones", "It isn't set up for phones, so most visitors see a tiny, hard-to-use page.");
  if (!https) add(15, "Not secure (no https)", "Browsers mark it \"Not secure\", which puts customers off.");
  if (ms > 4000) add(15, "Slow to load", `It took ${(ms / 1000).toFixed(1)} seconds to load; people leave after about 3.`);
  else if (ms > 2500) add(8, "A bit slow to load", `It took ${(ms / 1000).toFixed(1)} seconds to load; under 2 is best.`);
  const years = [...h.matchAll(/(?:©|&copy;|copyright)\s*(?:\d{4}\s*[-–]\s*)?((?:19|20)\d{2})/gi)].map(m => +m[1]);
  if (years.length && Math.max(...years) < year - 1) add(12, `Footer says © ${Math.max(...years)}`, `It says © ${Math.max(...years)} at the bottom, which makes the business look closed.`);
  if (!/href=["']tel:/i.test(h)) add(10, "Phone number isn't tap-to-call", "Your phone number can't be tapped to call, so mobile visitors have to copy it.");
  if (!/<form[\s>]/i.test(h) && !/href=["']mailto:/i.test(h) && !/contact/i.test(low)) add(12, "No easy way to get in touch", "There's no contact form, email link or contact page.");
  if (!/<meta[^>]+name=["']description["']/i.test(h)) add(6, "No Google description", "There's no Google description, so Google makes up its own snippet for you.");
  if (!/<title>[^<]{3,}<\/title>/i.test(h)) add(8, "No page title", "The page has no title, so it shows badly in Google and browser tabs.");
  if (!/<h1[\s>]/i.test(h)) add(5, "No main heading", "There's no main heading, which makes it harder for Google to understand the page.");
  const imgs = [...h.matchAll(/<img\b[^>]*>/gi)].map(m => m[0]);
  const noAlt = imgs.filter(t => !/\balt=["'][^"']+["']/i.test(t)).length;
  if (imgs.length >= 3 && noAlt / imgs.length > 0.5) add(5, "Pictures without descriptions", `${noAlt} of ${imgs.length} pictures have no description, which hurts Google and accessibility.`);
  if (bytes > 1_500_000) add(6, "A heavy page", `The page itself is ${(bytes / 1e6).toFixed(1)} MB before pictures, which is slow on phones.`);
  found.sort((a, b) => b.points - a.points);
  const score = Math.max(5, 100 - found.reduce((t, f) => t + f.points, 0));
  return { score, problems: found.slice(0, 3), all: found.length };
}

export const onRequestGet = handle(async ({ request }) => {
  const u = normalise(new URL(request.url).searchParams.get("url"));
  if (!u) return err("Enter a website address, like yourbusiness.co.uk.");
  const start = Date.now();
  let res;
  try {
    res = await fetch(u.toString(), { redirect: "follow", signal: AbortSignal.timeout(12000),
      headers: { "User-Agent": "Mozilla/5.0 (compatible; KineticWebsiteCheck/1.0; +https://kineticwebdesigns.co.uk)" } });
  } catch {
    return json({ ok: false, reachable: false, url: u.hostname,
      message: "We couldn't open that website. Check the address, or it may be down right now." });
  }
  const html = await res.text();
  const ms = Date.now() - start;
  const finalUrl = res.url || u.toString();
  if (!res.ok) return json({ ok: false, reachable: false, url: u.hostname, message: `That website answered with an error (${res.status}).` });
  const out = analyse(html, { ms, https: finalUrl.startsWith("https://"), bytes: html.length });
  return json({ ok: true, url: new URL(finalUrl).hostname, seconds: +(ms / 1000).toFixed(1), ...out }, 200, { "Cache-Control": "no-store" });
});

export const onRequestPost = handle(async ({ request, env }) => {
  if (!sameOrigin(request)) return err("Forbidden", 403);
  if (isBot(request.headers.get("User-Agent") || "")) return new Response(null, { status: 204 });
  const b = await readJson(request, 8 * 1024);
  const email = clampStr(b.email, 200).trim().toLowerCase();
  if (!EMAIL.test(email)) return err("Please check your email address.");
  const site = clampStr(b.url, 300).trim();
  const score = Math.max(0, Math.min(100, Number(b.score) || 0));
  const problems = (Array.isArray(b.problems) ? b.problems : []).slice(0, 3).map(p => clampStr(p && p.line, 300));
  const marketing = b.marketing === true ? 1 : 0;
  const now = Date.now();
  const visitor = await visitorId(env, request);
  const recent = await env.DB.prepare("SELECT COUNT(*) AS n FROM signups WHERE visitor = ? AND created_at > ?").bind(visitor, now - 36e5).first();
  if ((recent?.n || 0) >= 10) return err("Too many from here. Try again later.", 429);
  const existing = await env.DB.prepare("SELECT id FROM signups WHERE email = ?").bind(email).first();
  if (existing) await env.DB.prepare("UPDATE signups SET marketing = MAX(marketing, ?), updated_at = ? WHERE id = ?").bind(marketing, now, existing.id).run();
  else await env.DB.prepare("INSERT INTO signups (email, marketing, created_at, updated_at, visitor) VALUES (?, ?, ?, ?, ?)").bind(email, marketing, now, now, visitor).run();
  const list = problems.map((p, i) => `${i + 1}. ${p}`).join("\n");
  await sendMail(env, {
    to: email, replyTo: env.NOTIFY_TO, subject: `Your website check: ${site} scored ${score} out of 100`,
    text: `Here's your website check for ${site}.\n\nScore: ${score} out of 100\n\n${list || "No big problems found."}\n\nWant us to fix them? Reply to this email, or see what we do at https://kineticwebdesigns.co.uk\n\nKinetic Web Designs`,
    html: `<p>Here's your website check for <b>${escHtml(site)}</b>.</p><p style="font-size:20px"><b>Score: ${score} out of 100</b></p>${problems.length ? `<ol>${problems.map(p => `<li>${escHtml(p)}</li>`).join("")}</ol>` : "<p>No big problems found.</p>"}<p>Want us to fix them? Reply to this email, or see what we do at <a href="https://kineticwebdesigns.co.uk">kineticwebdesigns.co.uk</a>.</p><p>Kinetic Web Designs</p>`,
  });
  if (env.NOTIFY_TO) await sendMail(env, {
    to: env.NOTIFY_TO, replyTo: email, subject: `New lead from the website check: ${site} (${score}/100)`,
    text: `${email} checked ${site} on the homepage and asked for the report.\nScore: ${score}/100\n${list}\nMarketing emails: ${marketing ? "yes" : "no"}`,
    html: `<p><b>${escHtml(email)}</b> checked <b>${escHtml(site)}</b> on the homepage and asked for the report.</p><p>Score: ${score}/100</p><ol>${problems.map(p => `<li>${escHtml(p)}</li>`).join("")}</ol><p>Marketing emails: ${marketing ? "yes" : "no"}</p>`,
  });
  return json({ ok: true });
});
