// POST /api/site-visit  (from /t.js on a website we look after) -> counts one page view for that site.
// The site is taken from the browser's Origin header, so a page can only count visits for its own website. No
// cookies, no IP stored (owner, 30 Nov 2026: visitors in each subscriber's monthly report).
import { visitorId, isBot } from "../_lib/visitor.js";

const ok = () => new Response(null, { status: 204, headers: { "Access-Control-Allow-Origin": "*" } });

export async function onRequestPost({ request, env }) {
  try {
    if (isBot(request.headers.get("User-Agent") || "")) return ok();
    const origin = request.headers.get("Origin") || "";
    let site;
    try { site = new URL(origin).hostname.toLowerCase().replace(/^www\./, ""); } catch { return ok(); }
    if (!site.includes(".") || site === "kineticwebdesigns.co.uk" || site.length > 120) return ok();
    const d = new Date();
    const day = d.getUTCFullYear() * 10000 + (d.getUTCMonth() + 1) * 100 + d.getUTCDate();
    const vid = await visitorId(env, request);
    const fresh = await env.DB.prepare("INSERT OR IGNORE INTO site_seen (site, day, vid) VALUES (?, ?, ?)").bind(site, day, vid).run();
    const newVisitor = fresh.meta && fresh.meta.changes ? 1 : 0;
    await env.DB.prepare(`INSERT INTO site_visits (site, day, views, visitors) VALUES (?, ?, 1, ?)
      ON CONFLICT(site, day) DO UPDATE SET views = views + 1, visitors = visitors + excluded.visitors`).bind(site, day, newVisitor).run();
    await env.DB.prepare("DELETE FROM site_seen WHERE day < ?").bind(day - 1).run();
  } catch (e) { /* counting must never break the website */ }
  return ok();
}

export const onRequestOptions = () => new Response(null, { status: 204, headers: {
  "Access-Control-Allow-Origin": "*", "Access-Control-Allow-Methods": "POST", "Access-Control-Allow-Headers": "Content-Type" } });
