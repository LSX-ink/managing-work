// GET  /api/change-approve?id=..&t=..        -> what the preview email's buttons point at: the request's details
// POST /api/change-approve {id, t, action: "approve" | "tweak", note}
// The client can approve or ask for tweaks straight from the preview email, without signing in; the secret token
// in the link (made when the preview was sent) is the key (owner, 30 Nov 2026).
import { handle, json, err, readJson, sameOrigin, timingSafeEqual } from "../_lib/util.js";
import { TWO_HOURS, ukWhen, toOwner } from "../_lib/changes.js";

async function find(env, id, t) {
  const r = await env.DB.prepare("SELECT * FROM change_requests WHERE id = ?").bind(Number(id)).first();
  if (!r || !r.approve_token || !t || !timingSafeEqual(String(t), r.approve_token)) return null;
  return r;
}

export const onRequestGet = handle(async ({ request, env }) => {
  const q = new URL(request.url).searchParams;
  const r = await find(env, q.get("id"), q.get("t"));
  if (!r) return err("That link has expired. Sign in to your account to see your request.", 404);
  return json({ id: r.id, kind: r.kind, website: r.website, details: r.details, status: r.status,
    preview_url: r.preview_url, preview_note: r.preview_note });
});

export const onRequestPost = handle(async ({ request, env }) => {
  if (!sameOrigin(request)) return err("Forbidden", 403);
  const f = await readJson(request, 8 * 1024);
  const r = await find(env, f.id, f.t);
  if (!r) return err("That link has expired. Sign in to your account to see your request.", 404);
  if (r.status !== "preview") return err(r.status === "approved" || r.status === "done" ? "You've already approved this one: thank you." : "There's no preview waiting on this request.");
  const now = Date.now();
  if (f.action === "approve") {
    await env.DB.prepare("UPDATE change_requests SET status = 'approved', approved_at = ?, updated_at = ? WHERE id = ?").bind(now, now, r.id).run();
    await toOwner(env, `APPROVED #${r.id}: put it live for ${r.website || r.email}`,
      `${r.email} approved the preview for request #${r.id} (${r.kind}) from the email.\n\nPreview: ${r.preview_url}\n\nPut it live, then press "It's live: tell them" in the owner area (Change requests).`);
    return json({ ok: true, status: "approved" });
  }
  if (f.action === "tweak") {
    const note = String(f.note || "").trim().slice(0, 2000);
    if (note.length < 3) return err("Tell us what you'd like tweaked.");
    const due = now + TWO_HOURS;
    await env.DB.prepare("UPDATE change_requests SET status = 'revise', client_note = ?, due_at = ?, updated_at = ? WHERE id = ?")
      .bind(note, due, now, r.id).run();
    await toOwner(env, `Tweaks on #${r.id} for ${r.website || r.email}: new preview by ${ukWhen(due)}`,
      `${r.email} would like:\n\n${note}\n\nPreview they saw: ${r.preview_url}\nNew preview promised by ${ukWhen(due)} (UK time).`);
    return json({ ok: true, status: "revise", due_at: due });
  }
  return err("Choose approve or tweak.");
});
