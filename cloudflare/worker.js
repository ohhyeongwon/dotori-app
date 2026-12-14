const STREAMLIT_ORIGIN = "https://dotori-dapanda.streamlit.app/";

function escapeHtml(value) {
  return value
    .replaceAll("&", "&amp;")
    .replaceAll('"', "&quot;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;");
}

export default {
  async fetch(request) {
    const incoming = new URL(request.url);
    const appUrl = new URL(STREAMLIT_ORIGIN);

    for (const [key, value] of incoming.searchParams) {
      appUrl.searchParams.append(key, value);
    }
    appUrl.searchParams.set("embed", "true");

    const src = escapeHtml(appUrl.toString());

    return new Response(
      `<!doctype html>
<html lang="ko">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
  <title>도토리다판다</title>
  <style>
    html, body { margin: 0; width: 100%; height: 100%; background: #1b1113; overflow: hidden; }
    iframe { display: block; width: 100vw; height: 100dvh; border: 0; background: #1b1113; }
  </style>
</head>
<body>
  <iframe
    src="${src}"
    title="도토리다판다"
    allow="clipboard-read; clipboard-write"
    referrerpolicy="strict-origin-when-cross-origin"
  ></iframe>
</body>
</html>`,
      {
        headers: {
          "content-type": "text/html; charset=UTF-8",
          "cache-control": "no-store",
        },
      },
    );
  },
};
