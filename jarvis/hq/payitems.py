"""Every card payment clients can make (the Stripe Payment Links made 30 Nov 2026, same as the website's
functions/_lib/pay.js). Penny and Star use it to tell a deposit from a final payment."""

ITEMS = [
    ("starter_full", "Starter website", "full", 39500, "https://buy.stripe.com/eVqeVeaMN9fpaljei67wA03"),
    ("starter_deposit", "Starter website", "deposit", 19750, "https://buy.stripe.com/4gMfZibQRezJ50Za1Q7wA04"),
    ("starter_final", "Starter website", "final", 19750, "https://buy.stripe.com/5kQ5kEg778bl1ONei67wA05"),
    ("business_full", "Business website", "full", 89500, "https://buy.stripe.com/3cIdRa8EF2R1fFD2zo7wA06"),
    ("business_deposit", "Business website", "deposit", 44750, "https://buy.stripe.com/6oUaEYbQR9fp0KJgqe7wA07"),
    ("business_final", "Business website", "final", 44750, "https://buy.stripe.com/cNidRa6wx1MXfFD2zo7wA08"),
    ("shop_full", "Online shop", "full", 159500, "https://buy.stripe.com/aFa28s3kl2R10KJc9Y7wA09"),
    ("shop_deposit", "Online shop", "deposit", 79750, "https://buy.stripe.com/bJe4gA1cd63d0KJgqe7wA0a"),
    ("shop_final", "Online shop", "final", 79750, "https://buy.stripe.com/00w14o7AB77hfFDc9Y7wA0b"),
    ("shopify_redesign_full", "Shopify store redesign", "full", 59500, "https://buy.stripe.com/dRm14odYZajt7970rg7wA0c"),
    ("shopify_redesign_deposit", "Shopify store redesign", "deposit", 29750, "https://buy.stripe.com/6oU00kf33fDNalj0rg7wA0d"),
    ("shopify_redesign_final", "Shopify store redesign", "final", 29750, "https://buy.stripe.com/aFa8wQ1cd2R1bpnfma7wA0e"),
    ("shopify_setup_full", "Shopify store setup", "full", 99500, "https://buy.stripe.com/00wbJ25st2R1gJH8XM7wA0f"),
    ("shopify_setup_deposit", "Shopify store setup", "deposit", 49750, "https://buy.stripe.com/9B6aEY9IJ0ITdxvgqe7wA0g"),
    ("shopify_setup_final", "Shopify store setup", "final", 49750, "https://buy.stripe.com/7sY4gA5st77h653de27wA0h"),
    ("logo_full", "Logo design", "full", 15000, "https://buy.stripe.com/cNi9AUg77crBeBzde27wA0i"),
    ("logo_deposit", "Logo design", "deposit", 7500, "https://buy.stripe.com/fZu4gA089ezJeBz0rg7wA0j"),
    ("logo_final", "Logo design", "final", 7500, "https://buy.stripe.com/14AcN6dYZ8bl797b5U7wA0k"),
    ("copywriting_full", "Copywriting (per page)", "full", 6000, "https://buy.stripe.com/4gMfZi6wx63dbpnc9Y7wA0l"),
    ("copywriting_deposit", "Copywriting (per page)", "deposit", 3000, "https://buy.stripe.com/cNidRa4op3V5fFDde27wA0m"),
    ("copywriting_final", "Copywriting (per page)", "final", 3000, "https://buy.stripe.com/bJe14oaMNcrBgJH7TI7wA0n"),
    ("booking_full", "Online booking", "full", 20000, "https://buy.stripe.com/8x25kEaMN63dfFDb5U7wA0o"),
    ("booking_deposit", "Online booking", "deposit", 10000, "https://buy.stripe.com/eVqfZi4opgHRbpn4Hw7wA0p"),
    ("booking_final", "Online booking", "final", 10000, "https://buy.stripe.com/cNicN6f338blbpnb5U7wA0q"),
    ("google_profile_full", "Google Business Profile setup", "full", 15000, "https://buy.stripe.com/9B600k4opezJ3WV2zo7wA0r"),
    ("google_profile_deposit", "Google Business Profile setup", "deposit", 7500, "https://buy.stripe.com/eVq7sMbQR3V5eBz5LA7wA0s"),
    ("google_profile_final", "Google Business Profile setup", "final", 7500, "https://buy.stripe.com/cNi7sM6wxcrBeBz1vk7wA0t"),
    ("photos_full", "Photo editing and stock images", "full", 10000, "https://buy.stripe.com/bJe6oIbQR4Z950Z2zo7wA0u"),
    ("photos_deposit", "Photo editing and stock images", "deposit", 5000, "https://buy.stripe.com/eVq7sM2gh8bl797c9Y7wA0v"),
    ("photos_final", "Photo editing and stock images", "final", 5000, "https://buy.stripe.com/dRmeVebQR4Z93WV5LA7wA0w"),
    ("extra_pages_full", "Extra pages (per page)", "full", 12000, "https://buy.stripe.com/14A3cwf334Z9ctr6PE7wA0x"),
    ("extra_pages_deposit", "Extra pages (per page)", "deposit", 6000, "https://buy.stripe.com/9B6aEY3klbnxalja1Q7wA0y"),
    ("extra_pages_final", "Extra pages (per page)", "final", 6000, "https://buy.stripe.com/8x23cw2ghbnx3WVfma7wA0z"),
    ("storage", "Extra file storage (per 10 GB)", "monthly", 500, "https://buy.stripe.com/3cI14ocUV0ITctr6PE7wA0A"),
]


def matches(amount: int) -> list[tuple]:
    """The items a payment of this many pence could be (per-page items count any whole number of pages)."""
    per = ("copywriting_", "extra_pages_")
    return [i for i in ITEMS if amount == i[3]
            or (i[0].startswith(per) and amount % i[3] == 0 and 0 < amount // i[3] <= 99)]


def final_link(item_id: str) -> str:
    base = item_id.rsplit('_', 1)[0]
    return next((i[4] for i in ITEMS if i[0] == base + '_final'), '')
