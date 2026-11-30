// GET  /api/owner/changes  -> change requests, open ones first
// POST /api/owner/changes  {id, action: "start" | "preview" | "live", url, note}
//   start: we're working on it. preview: the client gets the link and approves it in their account. live: done.
// (owner, 30 Nov 2026: changes within 2 hours, a preview first, live once the client is happy)
import { handle, json, err, readJson } from "../../_lib/util.js";
import { toClient } from "../../_lib/changes.js";

export const onRequestGet = handle(async ({ env }) => {
  const r = await env.DB.prepare(
    `SELECT id, email, website, kind, details, links, files, status, created_at, updated_at, due_at, preview_url,
            preview_note, previewed_at, approved_at, client_note, live_at
       FROM change_requests
      ORDER BY CASE WHEN status IN ('done', 'cancelled') THEN 1 ELSE 0 END, created_at DESC LIMIT 100`).all();
  return json({ requests: r.results || [] });
});

export const onRequestPost = handle(async ({ request, env }) => {
  const f = await readJson(request, 8 * 1024);
  const id = Number(f.id);
  const r = await env.DB.prepare("SELECT * FROM change_requests WHERE id = ?").bind(id).first();
  if (!r) return err("No such request.", 404);
  const now = Date.now();
  if (f.action === "start") {
    await env.DB.prepare("UPDATE change_requests SET status = 'in progress', updated_at = ? WHERE id = ?").bind(now, id).run();
    return json({ ok: true });
  }
  if (f.action === "preview") {
    const url = String(f.url || "").trim().slice(0, 500);
    if (!/^https:\/\/[^\s]+$/i.test(url)) return err("Paste the preview link (it starts with https://).");
    const note = String(f.note || "").trim().slice(0, 1000);
    await env.DB.prepare("UPDATE change_requests SET status = 'preview', preview_url = ?, preview_note = ?, previewed_at = ?, updated_at = ? WHERE id = ?")
      .bind(url, note, now, now, id).run();
    const mailed = await toClient(env, r.email, `Your preview is ready: ${r.kind.toLowerCase()} changes to ${r.website || "your website"}`, [
      "Hi,",
      `Your changes are ready to check: ${url}`,
      ...(note ? [note] : []),
      "Have a look. If you're happy, press \"Looks good, put it live\" in your account and we'll put it live. If you'd like anything different, press \"Change something\" and tell us.",
      "Nothing changes on your live website until you've approved it.",
    ], "Approve or change it");
    return json({ ok: true, mailed });
  }
  if (f.action === "live") {
    await env.DB.prepare("UPDATE change_requests SET status = 'done', live_at = ?, updated_at = ? WHERE id = ?").bind(now, now, id).run();
    const mailed = await toClient(env, r.email, `Your changes are live on ${r.website || "your website"}`, [
      "Hi,",
      `The changes you approved are now live${r.website ? ` on ${r.website}` : ""}.`,
      "Whenever you'd like something else changed, send it from your account and we'll send you a preview within 2 hours.",
    ]);
    return json({ ok: true, mailed });
  }
  return err("Choose start, preview or live.");
});
