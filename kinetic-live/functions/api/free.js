// POST /api/free  (multipart: name, business, email, phone, website, what, hours, notes, files[])
// "Say yes to your free website" (owner, 30 Nov 2026): a business that got our free website offer starts in two
// minutes, with its logo and photos. Saved as a brief (shown in the owner area) and emailed to the owner with the
// files attached; the business gets a confirmation.
import { handle, err, json, sameOrigin, clampStr } from "../_lib/util.js";
import { isBot, visitorId } from "../_lib/visitor.js";
import { sendMail, escHtml, EMAIL } from "../_lib/mail.js";

const PER_HOUR = 5;
const MAX_FILES = 8;
const MAX_FILE = 8 * 1024 * 1024;
const MAX_TOTAL = 20 * 1024 * 1024;
const TYPES = { "image/jpeg": "jpg", "image/png": "png", "image/webp": "webp", "image/gif": "gif", "image/heic": "heic",
  "image/heif": "heif", "image/svg+xml": "svg", "application/pdf": "pdf" };
const FIELDS = [["name", "Name", 120], ["business", "Business", 160], ["email", "Email", 200], ["phone", "Phone", 40],
  ["website", "Current website", 300], ["what", "What they do", 1500], ["hours", "Opening hours", 600],
  ["notes", "Anything else", 2000]];

function toBase64(buf) {
  const bytes = new Uint8Array(buf); let s = "";
  for (let i = 0; i < bytes.length; i += 0x8000) s += String.fromCharCode.apply(null, bytes.subarray(i, i + 0x8000));
  return btoa(s);
}
const cleanName = (n, ext) => {
  const base = String(n || "file").replace(/[^\w.\- ]+/g, "_").replace(/\s+/g, " ").trim().slice(0, 80) || "file";
  return /\.[a-z0-9]{2,5}$/i.test(base) ? base : base + "." + ext;
};

export const onRequestPost = handle(async ({ request, env }) => {
  if (!sameOrigin(request)) return err("Forbidden", 403);
  if (isBot(request.headers.get("User-Agent") || "")) return new Response(null, { status: 204 });
  if (Number(request.headers.get("Content-Length") || 0) > MAX_TOTAL + 64 * 1024) {
    return err("Those files are too big together. Keep them under 20 MB, or email the rest to us.", 413);
  }
  const form = await request.formData();
  const f = {};
  for (const [k, , max] of FIELDS) f[k] = clampStr(form.get(k), max).trim();
  f.email = f.email.toLowerCase();
  if (!f.name || !f.business) return err("Please add your name and your business name.");
  if (!EMAIL.test(f.email)) return err("Please check your email address.");
  if (f.what.length < 3) return err("Tell us a little about what your business does.");

  const uploads = form.getAll("files").filter(x => x && typeof x === "object" && x.size > 0);
  if (uploads.length > MAX_FILES) return err(`You can add up to ${MAX_FILES} files here. Email us the rest.`);
  let total = 0; const attachments = [], names = [];
  for (const file of uploads) {
    const ext = TYPES[file.type];
    if (!ext) return err(`"${String(file.name).slice(0, 60)}" isn't a picture or PDF.`);
    if (file.size > MAX_FILE) return err(`"${String(file.name).slice(0, 60)}" is over 8 MB. Make it smaller, or email it to us.`);
    total += file.size;
    if (total > MAX_TOTAL) return err("Those files are too big together. Keep them under 20 MB, or email the rest to us.", 413);
    const name = cleanName(file.name, ext);
    names.push(name);
    attachments.push({ filename: name, content: toBase64(await file.arrayBuffer()) });
  }

  const visitor = await visitorId(env, request);
  const now = Date.now();
  const recent = await env.DB.prepare("SELECT COUNT(*) AS n FROM briefs WHERE visitor = ? AND created_at > ?").bind(visitor, now - 36e5).first();
  if (recent.n >= PER_HOUR) return err("That's a lot from here in one hour. Try again later, or email us.", 429);

  const data = { ...f, freeOffer: true, files: names.join(", "), look: "Free website offer: see what they do and their photos",
    currentSite: f.website, package: "Free website (portfolio offer)" };
  const ins = await env.DB.prepare("INSERT INTO briefs (created_at, name, business, email, phone, data, visitor) VALUES (?, ?, ?, ?, ?, ?, ?)")
    .bind(now, f.name, f.business, f.email, f.phone || null, JSON.stringify(data), visitor).run();
  const id = ins.meta && ins.meta.last_row_id;

  let mailed = true;
  if (env.NOTIFY_TO) {
    const rows = FIELDS.map(([k, l]) => [l, f[k]]).concat([["Files", names.join(", ")]]);
    mailed = await sendMail(env, {
      to: env.NOTIFY_TO, replyTo: f.email, attachments,
      subject: `FREE OFFER YES: ${f.business} filled in the form`,
      text: `${f.business} said yes to the free website offer.\n\n${rows.map(([l, v]) => `${l}: ${v || "-"}`).join("\n")}\n\nReply to this email to answer ${f.name}.`,
      html: `<p><b>${escHtml(f.business)} said yes to the free website offer.</b></p><table>${rows.map(([l, v]) =>
        `<tr><td style="padding:4px 10px 4px 0;color:#6b625a;vertical-align:top">${escHtml(l)}</td><td style="white-space:pre-wrap">${escHtml(v || "-")}</td></tr>`).join("")}</table><p>Reply to this email to answer ${escHtml(f.name)}.</p>`,
    });
    if (mailed && id) await env.DB.prepare("UPDATE briefs SET notified_at = ? WHERE id = ?").bind(Date.now(), id).run();
    await sendMail(env, {
      to: f.email, replyTo: env.NOTIFY_TO, subject: `Thanks, ${f.business}: your free website is under way`,
      text: `Hi ${f.name},\n\nThanks for saying yes. We've got everything you sent and we'll be in touch soon with the first look at your new website.\n\nIf you think of anything else, just reply to this email.\n\nKinetic Web Designs`,
      html: `<p>Hi ${escHtml(f.name)},</p><p>Thanks for saying yes. We've got everything you sent and we'll be in touch soon with the first look at your new website.</p><p>If you think of anything else, just reply to this email.</p><p>Kinetic Web Designs</p>`,
    });
  }
  if (!mailed && attachments.length) return json({ ok: true, filesNotSent: true });
  return json({ ok: true });
});
