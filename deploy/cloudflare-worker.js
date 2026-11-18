/**
 * PlacementPilot on your own domain: a Cloudflare Worker that forwards every request to the
 * Hugging Face Space and passes the answer back, streaming included (chat replies arrive word by word).
 *
 * Setup (Cloudflare dashboard): Workers & Pages -> Create -> Worker -> paste this file -> Deploy.
 * Then Settings -> Variables: add ORIGIN = https://<your-hf-username>-placementpilot.hf.space
 * and Settings -> Domains & Routes: add your domain (e.g. placementpilot.me). See docs/DEPLOY.md.
 */
export default {
  async fetch(request, env) {
    const incoming = new URL(request.url);
    const origin = new URL(env.ORIGIN);
    const target = new URL(incoming.pathname + incoming.search, origin);

    const headers = new Headers(request.headers);
    headers.delete("host");                       // fetch sets the Space's own host name
    // The visitor's real address, so the app's per-address rate limits work. Overwritten, never
    // trusted from the visitor, so nobody can pretend to be someone else.
    headers.set("X-Forwarded-For", request.headers.get("CF-Connecting-IP") || "");
    // Proves to the app that this header came from the Worker and not from a visitor who called the
    // Space directly. Same value as the Space secret PROXY_SECRET (see docs/DEPLOY.md, step 7).
    headers.set("X-PP-Proxy", env.PROXY_SECRET || "");
    headers.set("X-Forwarded-Proto", "https");
    headers.set("X-Forwarded-Host", incoming.host);

    const upstream = await fetch(target, {
      method: request.method,
      headers,
      body: ["GET", "HEAD"].includes(request.method) ? undefined : request.body,
      redirect: "manual",
    });

    const response = new Response(upstream.body, upstream);
    // Keep redirects on your domain instead of bouncing visitors to hf.space.
    const location = response.headers.get("Location");
    if (location && location.startsWith(origin.origin)) {
      response.headers.set("Location", incoming.origin + location.slice(origin.origin.length));
    }
    return response;
  },
};
