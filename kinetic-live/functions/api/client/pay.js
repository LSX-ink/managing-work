// GET /api/client/pay?item=<id> -> signed in: on to that service's Stripe page with their email filled in.
// Not signed in: sign in (or create an account) first, then back here. (owner, 30 Nov 2026)
import { handle } from "../../_lib/util.js";
import { getClient } from "../../_lib/client.js";
import { payItem } from "../../_lib/pay.js";

const go = location => new Response(null, { status: 302, headers: { Location: location, "Cache-Control": "no-store" } });

export const onRequestGet = handle(async ({ request, env }) => {
  const id = new URL(request.url).searchParams.get("item") || "";
  const item = payItem(id);
  if (!item) return go("/account/#pay");
  const c = await getClient(env, request);
  if (!c) return go("/signin/?new=1&next=" + encodeURIComponent("/api/client/pay?item=" + id));
  const stripe = new URL(item.link);
  stripe.searchParams.set("prefilled_email", c.email);
  stripe.searchParams.set("client_reference_id", "client_" + c.id + "__" + item.id);  // which service, for Penny
  return go(stripe.toString());
});
