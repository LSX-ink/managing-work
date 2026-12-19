// POST /api/client/change-reply  {id, action: "approve" | "revise", note}
// The client looked at the preview: "Looks good, put it live", or "Change something" (owner, 30 Nov 2026).
import { handle, json, err, readJson, sameOrigin } from "../../_lib/util.js";
import { getClient } from "../../_lib/client.js";
import { TWO_HOURS, ukWhen, toOwner } from "../../_lib/changes.js";

export const onRequestPost = handle(async ({ request, env }) => {
  if (!sameOrigin(request)) return err("Forbidden", 403);
  const c = await getClient(env, request);
  if (!c) return err("Please sign in first.", 401);
  const f = await readJson(request, 8 * 1024);
  const id = Number(f.id);
  const r = await env.DB.prepare("SELECT * FROM change_requests WHERE id = ? AND client_id = ?").bind(id, c.id).first();
  if (!r) return err("We couldn't find that request.", 404);
  if (r.status !== "preview") return err("There's no preview waiting on that request.");
  const now = Date.now();
  if (f.action === "approve") {
    await env.DB.prepare("UPDATE change_requests SET status = 'approved', approved_at = ?, updated_at = ? WHERE id = ?")
      .bind(now, now, id).run();
    await toOwner(env, `APPROVED #${id}: put it live for ${r.website || c.email}`,
      `${c.email} approved the preview for request #${id} (${r.kind}).\n\nPreview: ${r.preview_url}\n\nPut it live, then mark it live in the owner area (Change requests).`);
    return json({ ok: true, status: "approved" });
  }
  if (f.action === "revise") {
    const note = String(f.note || "").trim().slice(0, 2000);
    if (note.length < 3) return err("Tell us what you'd still like changed.");
    const due = now + TWO_HOURS;
    await env.DB.prepare("UPDATE change_requests SET status = 'revise', client_note = ?, due_at = ?, updated_at = ? WHERE id = ?")
      .bind(note, due, now, id).run();
    await toOwner(env, `More changes on #${id} for ${r.website || c.email}: new preview by ${ukWhen(due)}`,
      `${c.email} looked at the preview for request #${id} and would like:\n\n${note}\n\nPreview they saw: ${r.preview_url}\nNew preview promised by ${ukWhen(due)} (UK time).`);
    return json({ ok: true, status: "revise", due_at: due });
  }
  return err("Choose approve or revise.");
});
