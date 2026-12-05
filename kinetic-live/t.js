/* Kinetic Web Designs visit counter: one page view per load, no cookies, nothing personal stored.
   Add to a website we look after with: <script defer src="https://kineticwebdesigns.co.uk/t.js"></script> */
(function () {
  try {
    var u = "https://kineticwebdesigns.co.uk/api/site-visit";
    var b = new Blob([JSON.stringify({ p: location.pathname })], { type: "text/plain" });
    if (!(navigator.sendBeacon && navigator.sendBeacon(u, b))) fetch(u, { method: "POST", body: b, mode: "no-cors", keepalive: true });
  } catch (e) {}
})();
