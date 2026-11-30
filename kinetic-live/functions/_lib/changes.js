// Change requests: the 2-hour promise and its emails (owner, 30 Nov 2026). Not a route.
import { sendMail, escHtml } from "./mail.js";

export const TWO_HOURS = 2 * 60 * 60 * 1000;
export const ACCOUNT = "https://kineticwebdesigns.co.uk/account/#changes";

export const ukTime = ms => new Date(ms).toLocaleTimeString("en-GB", { timeZone: "Europe/London", hour: "2-digit", minute: "2-digit" });
export const ukDay = ms => new Date(ms).toLocaleDateString("en-GB", { timeZone: "Europe/London", weekday: "short", day: "numeric", month: "short" });
export const ukWhen = ms => {
  const today = ukDay(Date.now()) === ukDay(ms);
  return today ? ukTime(ms) : `${ukTime(ms)} on ${ukDay(ms)}`;
};

// One plain email to the client, with a button to their account.
export function toClient(env, to, subject, lines, button = "Open my account") {
  const text = lines.join("\n\n") + `\n\n${button}: ${ACCOUNT}\n\nKinetic Web Designs`;
  const html = lines.map(l => `<p>${escHtml(l)}</p>`).join("") +
    `<p><a href="${ACCOUNT}" style="display:inline-block;background:#5b5bd6;color:#fff;padding:10px 16px;border-radius:8px;text-decoration:none">${escHtml(button)}</a></p><p>Kinetic Web Designs</p>`;
  return sendMail(env, { to, subject, text, html, replyTo: env.NOTIFY_TO });
}

export function toOwner(env, subject, text) {
  if (!env.NOTIFY_TO) return Promise.resolve(false);
  return sendMail(env, { to: env.NOTIFY_TO, subject, text, html: `<p style="white-space:pre-wrap">${escHtml(text)}</p>` });
}

// The preview email: Approve and Ask for tweaks buttons that work straight from the email (owner, 30 Nov 2026).
export function toClientPreview(env, r, url, note, token) {
  const base = "https://kineticwebdesigns.co.uk/approve/?id=" + r.id + "&t=" + encodeURIComponent(token);
  const subject = `Your preview is ready: ${String(r.kind || "").toLowerCase()} changes to ${r.website || "your website"}`;
  const lines = ["Hi,", `Your changes are ready to check: ${url}`, ...(note ? [note] : []),
    "If you're happy, press Approve and we'll put it live. If you'd like anything different, press Ask for tweaks.",
    "Nothing changes on your live website until you approve it."];
  const btn = (href, label, solid) => `<a href="${href}" style="display:inline-block;margin:0 8px 8px 0;padding:10px 16px;border-radius:8px;text-decoration:none;${solid ? "background:#5b5bd6;color:#fff" : "border:1px solid #5b5bd6;color:#5b5bd6"}">${escHtml(label)}</a>`;
  const html = lines.map(l => `<p>${escHtml(l)}</p>`).join("") +
    `<p>${btn(url, "See the preview", false)}</p><p>${btn(base + "&a=approve", "Approve", true)}${btn(base + "&a=tweak", "Ask for tweaks", false)}</p><p>Kinetic Web Designs</p>`;
  const text = lines.join("\n\n") + `\n\nApprove: ${base}&a=approve\nAsk for tweaks: ${base}&a=tweak\n\nKinetic Web Designs`;
  return sendMail(env, { to: r.email, subject, text, html, replyTo: env.NOTIFY_TO });
}
