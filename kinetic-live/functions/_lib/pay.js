// Every service clients can pay for by card (owner, 30 Nov 2026: "we need to add all the services we provide on
// stripe", "including logo design being a one off payment if required"). Not a route.
// link: the Stripe Payment Link for it. An item with no link yet stays hidden everywhere, so nothing half-done shows.
// owner, 30 Nov 2026: "Split on all": every service and add-on can be paid in full, or as a deposit then a final
// payment (half each). Extra storage is monthly; the 20% rebuild discount is a Stripe promotion code (REBUILD20).
export const PAY_ITEMS = [
  { id: "starter_full", group: "Starter website (£395)", name: "Starter website (pay in full)", amount: 39500, link: "" },
  { id: "starter_deposit", group: "Starter website (£395)", name: "Starter website: deposit", amount: 19750, link: "" },
  { id: "starter_final", group: "Starter website (£395)", name: "Starter website: final payment", amount: 19750, link: "" },
  { id: "business_full", group: "Business website (£895)", name: "Business website (pay in full)", amount: 89500, link: "" },
  { id: "business_deposit", group: "Business website (£895)", name: "Business website: deposit", amount: 44750, link: "" },
  { id: "business_final", group: "Business website (£895)", name: "Business website: final payment", amount: 44750, link: "" },
  { id: "shop_full", group: "Online shop (£1,595)", name: "Online shop (pay in full)", amount: 159500, link: "" },
  { id: "shop_deposit", group: "Online shop (£1,595)", name: "Online shop: deposit", amount: 79750, link: "" },
  { id: "shop_final", group: "Online shop (£1,595)", name: "Online shop: final payment", amount: 79750, link: "" },
  { id: "shopify_redesign_full", group: "Shopify store redesign (£595)", name: "Shopify store redesign (pay in full)", amount: 59500, link: "" },
  { id: "shopify_redesign_deposit", group: "Shopify store redesign (£595)", name: "Shopify store redesign: deposit", amount: 29750, link: "" },
  { id: "shopify_redesign_final", group: "Shopify store redesign (£595)", name: "Shopify store redesign: final payment", amount: 29750, link: "" },
  { id: "shopify_setup_full", group: "Shopify store setup (£995)", name: "Shopify store setup (pay in full)", amount: 99500, link: "" },
  { id: "shopify_setup_deposit", group: "Shopify store setup (£995)", name: "Shopify store setup: deposit", amount: 49750, link: "" },
  { id: "shopify_setup_final", group: "Shopify store setup (£995)", name: "Shopify store setup: final payment", amount: 49750, link: "" },
  { id: "logo_full", group: "Logo design (£150)", name: "Logo design (pay in full)", amount: 15000, link: "" },
  { id: "logo_deposit", group: "Logo design (£150)", name: "Logo design: deposit", amount: 7500, link: "" },
  { id: "logo_final", group: "Logo design (£150)", name: "Logo design: final payment", amount: 7500, link: "" },
  { id: "copywriting_full", group: "Copywriting (£60 per page)", name: "Copywriting (pay in full)", amount: 6000, per: "page", link: "" },
  { id: "copywriting_deposit", group: "Copywriting (£60 per page)", name: "Copywriting: deposit", amount: 3000, per: "page", link: "" },
  { id: "copywriting_final", group: "Copywriting (£60 per page)", name: "Copywriting: final payment", amount: 3000, per: "page", link: "" },
  { id: "booking_full", group: "Online booking (£200)", name: "Online booking (pay in full)", amount: 20000, link: "" },
  { id: "booking_deposit", group: "Online booking (£200)", name: "Online booking: deposit", amount: 10000, link: "" },
  { id: "booking_final", group: "Online booking (£200)", name: "Online booking: final payment", amount: 10000, link: "" },
  { id: "google_profile_full", group: "Google Business Profile setup (£150)", name: "Google Business Profile setup (pay in full)", amount: 15000, link: "" },
  { id: "google_profile_deposit", group: "Google Business Profile setup (£150)", name: "Google Business Profile setup: deposit", amount: 7500, link: "" },
  { id: "google_profile_final", group: "Google Business Profile setup (£150)", name: "Google Business Profile setup: final payment", amount: 7500, link: "" },
  { id: "photos_full", group: "Photo editing and stock images (£100)", name: "Photo editing and stock images (pay in full)", amount: 10000, link: "" },
  { id: "photos_deposit", group: "Photo editing and stock images (£100)", name: "Photo editing and stock images: deposit", amount: 5000, link: "" },
  { id: "photos_final", group: "Photo editing and stock images (£100)", name: "Photo editing and stock images: final payment", amount: 5000, link: "" },
  { id: "extra_pages_full", group: "Extra pages (£120 per page)", name: "Extra pages (pay in full)", amount: 12000, per: "page", link: "" },
  { id: "extra_pages_deposit", group: "Extra pages (£120 per page)", name: "Extra pages: deposit", amount: 6000, per: "page", link: "" },
  { id: "extra_pages_final", group: "Extra pages (£120 per page)", name: "Extra pages: final payment", amount: 6000, per: "page", link: "" },
  { id: "storage", group: "Extra file storage", name: "Extra file storage (per 10 GB)", amount: 500, monthly: true, link: "" },
];

export const payItem = id => PAY_ITEMS.find(i => i.id === id && i.link);
export const liveItems = () => PAY_ITEMS.filter(i => i.link).map(({ link, ...rest }) => rest);
