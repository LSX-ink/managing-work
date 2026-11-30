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
