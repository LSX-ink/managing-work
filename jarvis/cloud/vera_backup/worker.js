// Vera's cloud backup (owner, 30 Nov 2026): "a free Cloudflare job that sends that day's Vera-checked emails from
// Alfred's Gmail whenever the PC has been offline for 2+ hours. Same daily limits, weekday new emails, weekend-only
// follow-ups, no double sends when the PC comes back ... and an 11am alert to my phone if no emails have gone out."
//
// How it works:
// - HQ on the PC checks emails with Vera as always, then puts the ones that pass here (the "reserve") instead of
//   sending them straight away. Whoever sends one first claims it here, so an email is only ever sent once: the PC
//   claims before it sends, and so does this Worker.
// - HQ sends a heartbeat every few minutes. Only when the last one is 2 hours old does this Worker send, one email
//   per 15-minute run, 9:00 to 17:30 UK time, within the day's limits, new emails on weekdays and follow-ups at
//   weekends (the PC's own rule). When the PC is back, HQ reads what was sent here and records it.
// - At 11:00 UK, if the PC is offline and no email has gone today, the owner's phone gets an alert (ntfy).
//
// Secrets (set by the owner with wrangler secret put): API_TOKEN (HQ's key, from the PC), GMAIL_APP_PASSWORD
// (Alfred's Gmail app password), NTFY_TOPIC (the phone alert address). Nothing secret is stored in this file.

import { connect } from "cloudflare:sockets";

const OFFLINE_MS = 2 * 60 * 60 * 1000;
const json = (data, status = 200) => new Response(JSON.stringify(data), { status, headers: { "content-type": "application/json" } });

function uk(now = new Date()) {
  const parts = Object.fromEntries(new Intl.DateTimeFormat("en-GB", {
    timeZone: "Europe/London", year: "numeric", month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit",
    weekday: "short", hour12: false,
  }).formatToParts(now).map((p) => [p.type, p.value]));
  const hour = Number(parts.hour) % 24, minute = Number(parts.minute);
  return { date: `${parts.year}-${parts.month}-${parts.day}`, hour, minute, weekend: parts.weekday === "Sat" || parts.weekday === "Sun" };
}

export const inHours = (t) => (t.hour > 9 || (t.hour === 9 && t.minute >= 0)) && (t.hour < 17 || (t.hour === 17 && t.minute <= 30));
export const kindToday = (t) => (t.weekend ? "follow-up" : "first email");

async function getState(env, key, fallback = null) {
  const row = await env.DB.prepare("SELECT v FROM state WHERE k = ?").bind(key).first();
  return row ? JSON.parse(row.v) : fallback;
}
async function setState(env, key, value) {
  await env.DB.prepare("INSERT INTO state (k, v) VALUES (?, ?) ON CONFLICT(k) DO UPDATE SET v = excluded.v")
    .bind(key, JSON.stringify(value)).run();
}

async function sentToday(env, date) {
  // the PC's own count for today (from its last heartbeat) plus what was sent here today
  const beat = (await getState(env, "heartbeat")) || {};
  const pc = beat.date === date ? beat.sent || {} : {};
  const rows = (await env.DB.prepare("SELECT kind, COUNT(*) AS n FROM queue WHERE state = 'sent' AND sent_by = 'cloud' AND sent_day = ? GROUP BY kind")
    .bind(date).all()).results || [];
  const out = { "first email": pc["first email"] || 0, "follow-up": pc["follow-up"] || 0 };
  for (const r of rows) out[r.kind] = (out[r.kind] || 0) + r.n;
  return out;
}

// ---- a tiny SMTP client (Gmail, port 465, TLS from the start) ----------------------------------------------------

function b64(text) {
  return btoa(String.fromCharCode(...new TextEncoder().encode(text)));
}

const BOLD = /\*\*([\s\S]+?)\*\*/g;
const escHtml = (t) => t.replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const b64lines = (t) => b64(t.replace(/\r?\n/g, "\r\n")).replace(/.{1,76}/g, "$&\r\n").trimEnd();

// **bold** lines (owner, 30 Nov 2026) go as bold in an HTML part; the plain text loses the stars, like the PC's emails
export function message({ from, fromName, to, subject, body }) {
  const enc = (s) => `=?UTF-8?B?${b64(s)}?=`;
  const head = [
    `From: ${fromName ? enc(fromName) + " " : ""}<${from}>`,
    `To: <${to}>`,
    `Subject: ${enc(subject)}`,
    `Date: ${new Date().toUTCString()}`,
    `Message-ID: <${crypto.randomUUID()}@${from.split("@")[1]}>`,
    "MIME-Version: 1.0",
  ];
  const text = body.replace(BOLD, "$1");
  if (text === body) {
    return [...head, "Content-Type: text/plain; charset=UTF-8", "Content-Transfer-Encoding: base64", "", b64lines(text)].join("\r\n");
  }
  const html = '<div style="font-family:Arial,Helvetica,sans-serif;font-size:15px;line-height:1.5;color:#222">' +
    body.split("\n\n").map((p) => "<p>" + escHtml(p).replace(BOLD, "<b>$1</b>").replace(/\n/g, "<br>") + "</p>").join("") + "</div>";
  const cut = "kinetic-" + crypto.randomUUID();
  return [...head, `Content-Type: multipart/alternative; boundary="${cut}"`, "",
    `--${cut}`, "Content-Type: text/plain; charset=UTF-8", "Content-Transfer-Encoding: base64", "", b64lines(text),
    `--${cut}`, "Content-Type: text/html; charset=UTF-8", "Content-Transfer-Encoding: base64", "", b64lines(html),
    `--${cut}--`].join("\r\n");
}

async function smtpSend(env, mail) {
  const socket = connect({ hostname: "smtp.gmail.com", port: 465 }, { secureTransport: "on" });
  const writer = socket.writable.getWriter();
  const reader = socket.readable.getReader();
  const dec = new TextDecoder();
  let buf = "";
  async function reply() {
    for (;;) {
      const lines = buf.split("\r\n");
      for (let i = 0; i < lines.length - 1; i++) {
        if (/^\d{3} /.test(lines[i])) {
          const done = lines.slice(0, i + 1).join("\n");
          buf = lines.slice(i + 1).join("\r\n");
          return done;
        }
      }
      const { value, done } = await reader.read();
      if (done) throw new Error("the mail server closed the line");
      buf += dec.decode(value, { stream: true });
    }
  }
  async function say(line, want) {
    if (line !== null) await writer.write(new TextEncoder().encode(line + "\r\n"));
    const got = await reply();
    if (!got.startsWith(want)) throw new Error(`mail server said: ${got.slice(0, 200)}`);
    return got;
  }
  try {
    await say(null, "220");
    await say("EHLO kinetic-vera-backup", "250");
    await say("AUTH PLAIN " + b64(`\0${mail.from}\0${env.GMAIL_APP_PASSWORD}`), "235");
    await say(`MAIL FROM:<${mail.from}>`, "250");
    await say(`RCPT TO:<${mail.to}>`, "25");
    await say("DATA", "354");
    await say(message(mail) + "\r\n.", "250");
    await writer.write(new TextEncoder().encode("QUIT\r\n"));
  } finally {
    try { await socket.close(); } catch (_) { /* already closed */ }
  }
}

async function push(env, text) {
  if (!env.NTFY_TOPIC) return;
  const url = env.NTFY_TOPIC.startsWith("http") ? env.NTFY_TOPIC : `https://ntfy.sh/${env.NTFY_TOPIC}`;
  try {
    await fetch(url, { method: "POST", body: text, headers: { Title: "Vera (cloud backup)", Priority: "high", Tags: "tophat" } });
  } catch (_) { /* the phone can't be reached: never stop the run */ }
}

// ---- the 15-minute run -----------------------------------------------------------------------------------------

export async function tick(env, now = new Date()) {
  const t = uk(now);
  const beat = (await getState(env, "heartbeat")) || {};
  const offline = !beat.at || now.getTime() - beat.at >= OFFLINE_MS;
  const sent = await sentToday(env, t.date);
  const total = sent["first email"] + sent["follow-up"];
  if (offline && t.hour === 11 && total === 0 && !(await getState(env, `alerted.${t.date}`))) {
    await setState(env, `alerted.${t.date}`, true);
    const since = beat.at ? new Date(beat.at).toISOString().slice(0, 16).replace("T", " ") + " UTC" : "a while";
    await push(env, `No emails have gone out yet today (11:00). The PC has been offline since ${since}; the cloud backup is sending what Vera already checked.`);
  }
  if (!offline) return "the PC is online: it sends";
  if (!inHours(t)) return "outside sending hours";
  const kind = kindToday(t);
  const cap = ((beat.caps || {})[kind]) ?? 15;
  if (sent[kind] >= cap) return `today's limit reached (${cap})`;
  const item = await env.DB.prepare("SELECT * FROM queue WHERE state = 'ready' AND day = ? AND kind = ? ORDER BY created_at LIMIT 1")
    .bind(t.date, kind).first();
  if (!item) return "nothing checked and waiting for today";
  const claimed = await env.DB.prepare("UPDATE queue SET state = 'claimed', claimed_by = 'cloud', claimed_at = ? WHERE id = ? AND state = 'ready'")
    .bind(now.getTime(), item.id).run();
  if (!claimed.meta.changes) return "someone else took it";
  try {
    await smtpSend(env, { from: item.from_addr, fromName: item.from_name, to: item.to_addr, subject: item.subject, body: item.body });
    await env.DB.prepare("UPDATE queue SET state = 'sent', sent_by = 'cloud', sent_at = ?, sent_day = ? WHERE id = ?")
      .bind(now.getTime(), t.date, item.id).run();
    return `sent the ${kind} to ${item.lead}`;
  } catch (err) {
    await env.DB.prepare("UPDATE queue SET state = 'ready', claimed_by = NULL, error = ? WHERE id = ?").bind(String(err).slice(0, 300), item.id).run();
    return `couldn't send: ${err}`;
  }
}

// ---- the API HQ uses -------------------------------------------------------------------------------------------

async function api(request, env) {
  const url = new URL(request.url);
  if (url.pathname === "/" && request.method === "GET") return new Response("Vera's cloud backup is running.");
  const auth = request.headers.get("authorization") || "";
  if (!env.API_TOKEN || auth !== `Bearer ${env.API_TOKEN}`) return json({ error: "not allowed" }, 401);
  const body = request.method === "POST" ? await request.json().catch(() => ({})) : {};
  const now = Date.now();
  switch (url.pathname) {
    case "/heartbeat": {  // {date, sent: {...}, caps: {...}}
      await setState(env, "heartbeat", { at: now, date: body.date, sent: body.sent || {}, caps: body.caps || {} });
      return json({ ok: true });
    }
    case "/reserve": {  // {items: [{id, day, kind, to, from, from_name, subject, body, lead, lead_json}]}
      let added = 0;
      for (const it of body.items || []) {
        const r = await env.DB.prepare(`INSERT INTO queue (id, day, kind, to_addr, from_addr, from_name, subject, body, lead, lead_json, state, created_at)
          VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'ready', ?) ON CONFLICT(id) DO NOTHING`)
          .bind(it.id, it.day, it.kind, it.to, it.from, it.from_name || "", it.subject, it.body, it.lead || "", it.lead_json || "{}", now).run();
        added += r.meta.changes || 0;
      }
      return json({ added });
    }
    case "/claim": {  // the PC is about to send this one itself
      const r = await env.DB.prepare("UPDATE queue SET state = 'claimed', claimed_by = 'pc', claimed_at = ? WHERE id = ? AND state = 'ready'")
        .bind(now, body.id).run();
      return json({ ok: !!r.meta.changes });
    }
    case "/done": {  // the PC sent it (ok) or couldn't (back to ready)
      if (body.ok) {
        await env.DB.prepare("UPDATE queue SET state = 'sent', sent_by = 'pc', sent_at = ?, sent_day = ?, recorded = 1 WHERE id = ? AND claimed_by = 'pc'")
          .bind(now, uk().date, body.id).run();
      } else {
        await env.DB.prepare("UPDATE queue SET state = 'ready', claimed_by = NULL WHERE id = ? AND state = 'claimed' AND claimed_by = 'pc'").bind(body.id).run();
      }
      return json({ ok: true });
    }
    case "/cancel": {  // a reply or opt-out came in: drop what's waiting for that address
      const r = await env.DB.prepare("UPDATE queue SET state = 'cancelled' WHERE state = 'ready' AND (id = ? OR lower(to_addr) = lower(?))")
        .bind(body.id || "", body.to || "").run();
      return json({ cancelled: r.meta.changes || 0 });
    }
    case "/waiting": {  // what's in the reserve, so the PC never sends one of these without claiming it
      const rows = (await env.DB.prepare("SELECT id, day, kind, to_addr, lead FROM queue WHERE state IN ('ready', 'claimed')").all()).results || [];
      return json({ items: rows });
    }
    case "/cloud-sent": {  // sent here while the PC was away, not yet recorded by HQ
      const rows = (await env.DB.prepare("SELECT * FROM queue WHERE state = 'sent' AND sent_by = 'cloud' AND recorded = 0 ORDER BY sent_at").all()).results || [];
      return json({ items: rows });
    }
    case "/recorded": {
      for (const id of body.ids || []) await env.DB.prepare("UPDATE queue SET recorded = 1 WHERE id = ?").bind(id).run();
      return json({ ok: true });
    }
    case "/status": {
      const t = uk();
      const beat = (await getState(env, "heartbeat")) || {};
      const counts = (await env.DB.prepare("SELECT state, COUNT(*) AS n FROM queue GROUP BY state").all()).results || [];
      return json({ uk: t, heartbeat_age_min: beat.at ? Math.round((now - beat.at) / 60000) : null, sent_today: await sentToday(env, t.date), counts });
    }
    case "/test-send": {  // a test email to Alfred's own inbox, to prove Gmail works from Cloudflare
      try {
        await smtpSend(env, { from: body.from, to: body.from, subject: "Vera's cloud backup: test email",
          body: "This test came from the Cloudflare backup. If you can read it, the backup can send from this Gmail." });
        return json({ ok: true });
      } catch (err) {
        return json({ ok: false, error: String(err).slice(0, 300) });
      }
    }
    case "/tidy": {  // old finished rows go after a fortnight
      await env.DB.prepare("DELETE FROM queue WHERE state IN ('sent', 'cancelled') AND recorded = 1 AND created_at < ?").bind(now - 14 * 86400000).run();
      return json({ ok: true });
    }
  }
  return json({ error: "no such thing" }, 404);
}

export default {
  fetch: (request, env) => api(request, env),
  async scheduled(event, env, ctx) {
    ctx.waitUntil(tick(env).then((said) => console.log(said)));
  },
};
