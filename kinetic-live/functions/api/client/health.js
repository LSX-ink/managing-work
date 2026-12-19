// GET /api/client/health -> is the signed-in client's website up, and how fast did it answer? (owner, 30 Nov 2026)
import { handle, json, err } from "../../_lib/util.js";
import { getClient } from "../../_lib/client.js";

const PRIVATE = /^(localhost|127\.|10\.|192\.168\.|172\.(1[6-9]|2\d|3[01])\.|169\.254\.|0\.|\[)/i;

export const onRequestGet = handle(async ({ request, env }) => {
  const c = await getClient(env, request);
  if (!c) return err("Please sign in first.", 401);
  const row = await env.DB.prepare("SELECT website FROM clients WHERE id = ?").bind(c.id).first();
  let site = String((row && row.website) || "").trim();
  if (!site) return json({ checked: false });
  if (!/^https?:\/\//i.test(site)) site = "https://" + site;
  let url;
  try { url = new URL(site); } catch { return json({ checked: false }); }
  if (!/^https?:$/.test(url.protocol) || PRIVATE.test(url.hostname)) return json({ checked: false });
  const start = Date.now();
  try {
    const res = await fetch(url.toString(), { redirect: "follow", signal: AbortSignal.timeout(10000),
      headers: { "User-Agent": "Kinetic Web Designs website check" } });
    const ms = Date.now() - start;
    return json({ checked: true, up: res.status < 500, status: res.status, ms }, 200, { "Cache-Control": "no-store" });
  } catch {
    return json({ checked: true, up: false, ms: Date.now() - start }, 200, { "Cache-Control": "no-store" });
  }
});
