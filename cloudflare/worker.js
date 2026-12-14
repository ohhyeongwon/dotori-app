const ORIGIN = "https://dotori-dapanda.streamlit.app";

export default {
  async fetch(request) {
    const incoming = new URL(request.url);
    const upstreamUrl = new URL(incoming.pathname + incoming.search, ORIGIN);

    // Rebuild the request with the Streamlit origin URL so the upstream Host/SNI
    // target is the real streamlit.app hostname while visitors keep our domain.
    const upstreamRequest = new Request(upstreamUrl.toString(), request);

    // Browser Origin can contain the public custom domain. Streamlit Community
    // Cloud does not need that value for this public app, so normalize it.
    if (upstreamRequest.headers.has("Origin")) {
      upstreamRequest.headers.set("Origin", ORIGIN);
    }

    // Returning the upstream Response directly preserves WebSocket upgrade
    // responses (101 + response.webSocket), which Streamlit relies on.
    return fetch(upstreamRequest);
  },
};
