// GET /api/public/pay-items -> the services that can be paid by card right now (only those with a Stripe link).
import { handle, json } from "../../_lib/util.js";
import { liveItems } from "../../_lib/pay.js";

export const onRequestGet = handle(async () => json({ items: liveItems() }, 200, { "Cache-Control": "public, max-age=300" }));
