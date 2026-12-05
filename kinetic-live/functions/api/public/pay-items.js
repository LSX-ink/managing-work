// GET /api/public/pay-items -> the services that can be paid by card right now (only those with a Stripe link),
// and whether the one-checkout basket is switched on (it needs the STRIPE_SECRET_KEY secret; owner, 2 Dec 2026).
import { handle, json } from "../../_lib/util.js";
import { liveItems } from "../../_lib/pay.js";

export const onRequestGet = handle(async ({ env }) => json({ items: liveItems(), checkout: !!env.STRIPE_SECRET_KEY }, 200, { "Cache-Control": "public, max-age=300" }));
