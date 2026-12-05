// One checkout for a whole quote (owner, 2 Dec 2026): one website package, one care plan, any extras, and the
// logo as a tick box of its own. Prices live HERE, on the server: the page only says what was ticked, never what
// it costs, so nobody can change a price in their browser. Keep in step with PACKS / ADDONS in index.html.
// What is paid today: half the website (the deposit) + the logo and extras in full. The other half of the website
// is paid when it is done. A care plan starts at go-live (a free trial until the build is due), or today when no
// website is in the basket.
export const WEBSITES = {
  starter: { name: "Starter website", price: 39500, days: 14, plan: "single" },
  business: { name: "Business website", price: 89500, days: 28, plan: "five", rebuild: true },
  shop: { name: "Online shop", price: 159500, days: 42, plan: "more", rebuild: true },
  shopify_redesign: { name: "Shopify store redesign", price: 59500, days: 21, plan: "five" },
  shopify_setup: { name: "Shopify store setup", price: 99500, days: 35, plan: "more" }
};
export const LOGO = { name: "Logo design", price: 15000 };
export const EXTRAS = {
  copy: { name: "Copywriting", price: 6000, per: "page" },
  booking: { name: "Online booking", price: 20000 },
  seo: { name: "Full Google Business Profile setup and optimisation", price: 15000 },
  photos: { name: "Photo editing and stock images", price: 10000 },
  extra: { name: "Extra pages", price: 12000, per: "page" }
};
export const CARE_PLANS = {
  single: { name: "Hosting and care: one-page website", price: 2000 },
  five: { name: "Hosting and care: up to 5 pages", price: 2500 },
  more: { name: "Hosting and care: more than 5 pages", price: 3000 }
};
const REBUILD_OFF = 0.2;

// params: w=<website id>, logo=1, a=copy:2,booking:1, plan=single|five|more, existing=1
// Returns null when nothing valid was picked.
export function readCart(params) {
  const website = WEBSITES[params.get("w") || ""] ? params.get("w") : null;
  const logo = params.get("logo") === "1";
  const extras = [];
  for (const part of String(params.get("a") || "").split(",").slice(0, 10)) {
    const [id, n] = part.split(":");
    if (!EXTRAS[id] || extras.some(e => e.id === id)) continue;
    extras.push({ id, qty: EXTRAS[id].per ? Math.max(1, Math.min(20, parseInt(n, 10) || 1)) : 1 });
  }
  const plan = CARE_PLANS[params.get("plan") || ""] ? params.get("plan") : null;
  const existing = params.get("existing") === "1";
  if (!website && !logo && !extras.length && !plan) return null;
  return { website, logo, extras, plan, existing };
}

export function cartQuery(cart) {
  const q = new URLSearchParams();
  if (cart.website) q.set("w", cart.website);
  if (cart.logo) q.set("logo", "1");
  if (cart.extras.length) q.set("a", cart.extras.map(e => e.id + ":" + e.qty).join(","));
  if (cart.plan) q.set("plan", cart.plan);
  if (cart.existing) q.set("existing", "1");
  return q.toString();
}

// The lines Stripe shows, in pence. Same sums as the quote on the page.
export function cartLines(cart) {
  const now = [];
  let later = 0;
  if (cart.website) {
    const w = WEBSITES[cart.website];
    const off = cart.existing && w.rebuild ? Math.round(w.price * REBUILD_OFF / 100) * 100 : 0;
    const price = w.price - off, deposit = Math.round(price / 2);
    now.push({ name: w.name + ": deposit (half now, half when it's done)" + (off ? ", 20% existing-website discount included" : ""), amount: deposit, qty: 1 });
    later = price - deposit;
  }
  if (cart.logo) now.push({ name: LOGO.name, amount: LOGO.price, qty: 1 });
  for (const e of cart.extras) {
    const x = EXTRAS[e.id];
    now.push({ name: x.name + (x.per ? " (per " + x.per + ")" : ""), amount: x.price, qty: e.qty });
  }
  const plan = cart.plan ? { ...CARE_PLANS[cart.plan], trialDays: cart.website ? WEBSITES[cart.website].days : 0 } : null;
  const today = now.reduce((t, l) => t + l.amount * l.qty, 0);
  return { now, today, later, plan };
}

// Stripe's API takes form fields like line_items[0][price_data][unit_amount]=100
export function stripeForm(cart, { email, clientId, origin }) {
  const { now, plan } = cartLines(cart);
  const f = new URLSearchParams();
  const add = (k, v) => f.append(k, String(v));
  add("mode", plan ? "subscription" : "payment");
  add("customer_email", email);
  add("client_reference_id", plan ? "client_" + clientId : "client_" + clientId + "__cart");
  add("success_url", origin + "/account/?paid=1");
  add("cancel_url", origin + "/#quote");
  add("metadata[cart]", cartQuery(cart).slice(0, 450));
  let i = 0;
  for (const l of now) {
    add(`line_items[${i}][quantity]`, l.qty);
    add(`line_items[${i}][price_data][currency]`, "gbp");
    add(`line_items[${i}][price_data][unit_amount]`, l.amount);
    add(`line_items[${i}][price_data][product_data][name]`, l.name);
    i++;
  }
  if (plan) {
    add(`line_items[${i}][quantity]`, 1);
    add(`line_items[${i}][price_data][currency]`, "gbp");
    add(`line_items[${i}][price_data][unit_amount]`, plan.price);
    add(`line_items[${i}][price_data][recurring][interval]`, "month");
    add(`line_items[${i}][price_data][product_data][name]`, plan.name);
    add("subscription_data[metadata][cart]", cartQuery(cart).slice(0, 450));
    if (plan.trialDays) {
      // Nothing monthly is taken until the website is due to go live; we can move the start date in Stripe if it goes live sooner or later.
      add("subscription_data[trial_period_days]", plan.trialDays);
      add("subscription_data[description]", "Your monthly hosting and care starts when your website goes live.");
    }
  }
  return f;
}
