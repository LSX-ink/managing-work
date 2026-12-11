// GET /api/client/checkout?w=business&logo=1&a=copy:2&plan=five&existing=1 -> one Stripe checkout for the whole
// quote (owner, 2 Dec 2026). Signed in: on to Stripe with their email filled in. Not signed in: sign in first.
// Needs the STRIPE_SECRET_KEY secret (the owner adds it). Until then the page keeps its single-item card buttons.
import { handle } from "../../_lib/util.js";
import { getClient } from "../../_lib/client.js";
import { readCart, cartQuery, stripeForm } from "../../_lib/cart.js";

const go = location => new Response(null, { status: 303, headers: { Location: location, "Cache-Control": "no-store" } });

export const onRequestGet = handle(async ({ request, env }) => {
  const url = new URL(request.url);
  const cart = readCart(url.searchParams);
  if (!cart) return go("/#quote");
  const here = "/api/client/checkout?" + cartQuery(cart);
  if (!env.STRIPE_SECRET_KEY) return go("/?checkout=off#quote");
  const c = await getClient(env, request);
  if (!c) return go("/signin/?new=1&next=" + encodeURIComponent(here));
  const r = await fetch("https://api.stripe.com/v1/checkout/sessions", {
    method: "POST",
    headers: { Authorization: "Bearer " + env.STRIPE_SECRET_KEY, "Content-Type": "application/x-www-form-urlencoded" },
    body: stripeForm(cart, { email: c.email, clientId: c.id, origin: url.origin }).toString()
  });
  const s = await r.json().catch(() => ({}));
  if (!r.ok || !s.url) {
    console.log("checkout: Stripe said", r.status, s.error && s.error.message);  // never the key
    return go("/?checkout=error#quote");
  }
  return go(s.url);
});
