// Every service clients can pay for by card (owner, 30 Nov 2026: "we need to add all the services we provide on
// stripe", "including logo design being a one off payment if required"). Not a route.
// link: the Stripe Payment Link for it. An item with no link yet stays hidden everywhere, so nothing half-done shows.
// Builds are half to start, half once complete; add-ons are paid in full (the logo can also be split 50/50).
export const PAY_ITEMS = [
  { id: "starter_deposit", group: "Starter website (£395)", name: "Starter website: deposit", amount: 19750, link: "" },
  { id: "starter_final", group: "Starter website (£395)", name: "Starter website: final payment", amount: 19750, link: "" },
  { id: "business_deposit", group: "Business website (£895)", name: "Business website: deposit", amount: 44750, link: "" },
  { id: "business_final", group: "Business website (£895)", name: "Business website: final payment", amount: 44750, link: "" },
  { id: "shop_deposit", group: "Online shop (£1,595)", name: "Online shop: deposit", amount: 79750, link: "" },
  { id: "shop_final", group: "Online shop (£1,595)", name: "Online shop: final payment", amount: 79750, link: "" },
  { id: "shopify_redesign_deposit", group: "Shopify store redesign (£595)", name: "Shopify store redesign: deposit", amount: 29750, link: "" },
  { id: "shopify_redesign_final", group: "Shopify store redesign (£595)", name: "Shopify store redesign: final payment", amount: 29750, link: "" },
  { id: "shopify_setup_deposit", group: "Shopify store setup (£995)", name: "Shopify store setup: deposit", amount: 49750, link: "" },
  { id: "shopify_setup_final", group: "Shopify store setup (£995)", name: "Shopify store setup: final payment", amount: 49750, link: "" },
  { id: "logo_full", group: "Logo design (£150)", name: "Logo design (pay in full)", amount: 15000, link: "" },
  { id: "logo_deposit", group: "Logo design (£150)", name: "Logo design: deposit", amount: 7500, link: "" },
  { id: "logo_final", group: "Logo design (£150)", name: "Logo design: final payment", amount: 7500, link: "" },
  { id: "copywriting", group: "Add-ons", name: "Copywriting, per page", amount: 6000, per: "page", link: "" },
  { id: "booking", group: "Add-ons", name: "Online booking", amount: 20000, link: "" },
  { id: "google_profile", group: "Add-ons", name: "Google Business Profile setup", amount: 15000, link: "" },
  { id: "photos", group: "Add-ons", name: "Photo editing and stock images", amount: 10000, link: "" },
  { id: "extra_pages", group: "Add-ons", name: "Extra pages", amount: 12000, per: "page", link: "" },
  { id: "storage", group: "Add-ons", name: "Extra file storage (per 10 GB)", amount: 500, monthly: true, link: "" },
];

export const payItem = id => PAY_ITEMS.find(i => i.id === id && i.link);
export const liveItems = () => PAY_ITEMS.filter(i => i.link).map(({ link, ...rest }) => rest);
