// Every service clients can pay for by card (owner, 30 Nov 2026: "we need to add all the services we provide on
// stripe", "including logo design being a one off payment if required"). Not a route.
// link: the Stripe Payment Link for it. An item with no link yet stays hidden everywhere, so nothing half-done shows.
// owner, 30 Nov 2026: "Split on all": every service and add-on can be paid in full, or as a deposit then a final
// payment (half each). Extra storage is monthly; the 20% rebuild discount is a Stripe promotion code (REBUILD20).
export const PAY_ITEMS = [
  { id: "starter_full", group: "Starter website (£395)", name: "Starter website (pay in full)", amount: 39500, link: "https://buy.stripe.com/eVqeVeaMN9fpaljei67wA03" },
  { id: "starter_deposit", group: "Starter website (£395)", name: "Starter website: deposit", amount: 19750, link: "https://buy.stripe.com/4gMfZibQRezJ50Za1Q7wA04" },
  { id: "starter_final", group: "Starter website (£395)", name: "Starter website: final payment", amount: 19750, link: "https://buy.stripe.com/5kQ5kEg778bl1ONei67wA05" },
  { id: "business_full", group: "Business website (£895)", name: "Business website (pay in full)", amount: 89500, link: "https://buy.stripe.com/3cIdRa8EF2R1fFD2zo7wA06" },
  { id: "business_deposit", group: "Business website (£895)", name: "Business website: deposit", amount: 44750, link: "https://buy.stripe.com/6oUaEYbQR9fp0KJgqe7wA07" },
  { id: "business_final", group: "Business website (£895)", name: "Business website: final payment", amount: 44750, link: "https://buy.stripe.com/cNidRa6wx1MXfFD2zo7wA08" },
  { id: "shop_full", group: "Online shop (£1,595)", name: "Online shop (pay in full)", amount: 159500, link: "https://buy.stripe.com/aFa28s3kl2R10KJc9Y7wA09" },
  { id: "shop_deposit", group: "Online shop (£1,595)", name: "Online shop: deposit", amount: 79750, link: "https://buy.stripe.com/bJe4gA1cd63d0KJgqe7wA0a" },
  { id: "shop_final", group: "Online shop (£1,595)", name: "Online shop: final payment", amount: 79750, link: "https://buy.stripe.com/00w14o7AB77hfFDc9Y7wA0b" },
  { id: "shopify_redesign_full", group: "Shopify store redesign (£595)", name: "Shopify store redesign (pay in full)", amount: 59500, link: "https://buy.stripe.com/dRm14odYZajt7970rg7wA0c" },
  { id: "shopify_redesign_deposit", group: "Shopify store redesign (£595)", name: "Shopify store redesign: deposit", amount: 29750, link: "https://buy.stripe.com/6oU00kf33fDNalj0rg7wA0d" },
  { id: "shopify_redesign_final", group: "Shopify store redesign (£595)", name: "Shopify store redesign: final payment", amount: 29750, link: "https://buy.stripe.com/aFa8wQ1cd2R1bpnfma7wA0e" },
  { id: "shopify_setup_full", group: "Shopify store setup (£995)", name: "Shopify store setup (pay in full)", amount: 99500, link: "https://buy.stripe.com/00wbJ25st2R1gJH8XM7wA0f" },
  { id: "shopify_setup_deposit", group: "Shopify store setup (£995)", name: "Shopify store setup: deposit", amount: 49750, link: "https://buy.stripe.com/9B6aEY9IJ0ITdxvgqe7wA0g" },
  { id: "shopify_setup_final", group: "Shopify store setup (£995)", name: "Shopify store setup: final payment", amount: 49750, link: "https://buy.stripe.com/7sY4gA5st77h653de27wA0h" },
  { id: "logo_full", group: "Logo design (£150)", name: "Logo design (pay in full)", amount: 15000, link: "https://buy.stripe.com/cNi9AUg77crBeBzde27wA0i" },
  { id: "logo_deposit", group: "Logo design (£150)", name: "Logo design: deposit", amount: 7500, link: "https://buy.stripe.com/fZu4gA089ezJeBz0rg7wA0j" },
  { id: "logo_final", group: "Logo design (£150)", name: "Logo design: final payment", amount: 7500, link: "https://buy.stripe.com/14AcN6dYZ8bl797b5U7wA0k" },
  { id: "copywriting_full", group: "Copywriting (£60 per page)", name: "Copywriting (pay in full)", amount: 6000, per: "page", link: "https://buy.stripe.com/4gMfZi6wx63dbpnc9Y7wA0l" },
  { id: "copywriting_deposit", group: "Copywriting (£60 per page)", name: "Copywriting: deposit", amount: 3000, per: "page", link: "https://buy.stripe.com/cNidRa4op3V5fFDde27wA0m" },
  { id: "copywriting_final", group: "Copywriting (£60 per page)", name: "Copywriting: final payment", amount: 3000, per: "page", link: "https://buy.stripe.com/bJe14oaMNcrBgJH7TI7wA0n" },
  { id: "booking_full", group: "Online booking (£200)", name: "Online booking (pay in full)", amount: 20000, link: "https://buy.stripe.com/8x25kEaMN63dfFDb5U7wA0o" },
  { id: "booking_deposit", group: "Online booking (£200)", name: "Online booking: deposit", amount: 10000, link: "https://buy.stripe.com/eVqfZi4opgHRbpn4Hw7wA0p" },
  { id: "booking_final", group: "Online booking (£200)", name: "Online booking: final payment", amount: 10000, link: "https://buy.stripe.com/cNicN6f338blbpnb5U7wA0q" },
  { id: "google_profile_full", group: "Google Business Profile setup (£150)", name: "Google Business Profile setup (pay in full)", amount: 15000, link: "https://buy.stripe.com/9B600k4opezJ3WV2zo7wA0r" },
  { id: "google_profile_deposit", group: "Google Business Profile setup (£150)", name: "Google Business Profile setup: deposit", amount: 7500, link: "https://buy.stripe.com/eVq7sMbQR3V5eBz5LA7wA0s" },
  { id: "google_profile_final", group: "Google Business Profile setup (£150)", name: "Google Business Profile setup: final payment", amount: 7500, link: "https://buy.stripe.com/cNi7sM6wxcrBeBz1vk7wA0t" },
  { id: "photos_full", group: "Photo editing and stock images (£100)", name: "Photo editing and stock images (pay in full)", amount: 10000, link: "https://buy.stripe.com/bJe6oIbQR4Z950Z2zo7wA0u" },
  { id: "photos_deposit", group: "Photo editing and stock images (£100)", name: "Photo editing and stock images: deposit", amount: 5000, link: "https://buy.stripe.com/eVq7sM2gh8bl797c9Y7wA0v" },
  { id: "photos_final", group: "Photo editing and stock images (£100)", name: "Photo editing and stock images: final payment", amount: 5000, link: "https://buy.stripe.com/dRmeVebQR4Z93WV5LA7wA0w" },
  { id: "extra_pages_full", group: "Extra pages (£120 per page)", name: "Extra pages (pay in full)", amount: 12000, per: "page", link: "https://buy.stripe.com/14A3cwf334Z9ctr6PE7wA0x" },
  { id: "extra_pages_deposit", group: "Extra pages (£120 per page)", name: "Extra pages: deposit", amount: 6000, per: "page", link: "https://buy.stripe.com/9B6aEY3klbnxalja1Q7wA0y" },
  { id: "extra_pages_final", group: "Extra pages (£120 per page)", name: "Extra pages: final payment", amount: 6000, per: "page", link: "https://buy.stripe.com/8x23cw2ghbnx3WVfma7wA0z" },
  { id: "storage", group: "Extra file storage", name: "Extra file storage (per 10 GB)", amount: 500, monthly: true, link: "https://buy.stripe.com/3cI14ocUV0ITctr6PE7wA0A" },
];

export const payItem = id => PAY_ITEMS.find(i => i.id === id && i.link);
export const liveItems = () => PAY_ITEMS.filter(i => i.link).map(({ link, ...rest }) => rest);
