// GET /api/public/change-speed -> how fast our recent change previews really went out (owner, 30 Nov 2026: a live
// "changes within 2 hours" badge showing our average time on recent changes). Only real numbers: no average until
// there are at least 3 recent changes to average.
import { handle, json } from "../../_lib/util.js";

export const onRequestGet = handle(async ({ env }) => {
  const r = await env.DB.prepare(
    "SELECT created_at, previewed_at FROM change_requests WHERE previewed_at IS NOT NULL ORDER BY previewed_at DESC LIMIT 20").all();
  const rows = (r.results || []).filter(x => x.previewed_at > x.created_at);
  const mins = rows.map(x => (x.previewed_at - x.created_at) / 60000);
  const avg = mins.length >= 3 ? Math.round(mins.reduce((a, b) => a + b, 0) / mins.length) : null;
  const within = mins.length ? mins.filter(m => m <= 120).length : 0;
  return json({ count: mins.length, averageMinutes: avg, withinTwoHours: within }, 200, { "Cache-Control": "public, max-age=300" });
});
