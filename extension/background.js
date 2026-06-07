chrome.runtime.onMessage.addListener((msg, _sender, sendResponse) => {
  if (msg.type !== "FETCH") return false;
  fetch(msg.url, {
    method: msg.method || "GET",
    headers: msg.headers || {},
    body: msg.body !== undefined ? JSON.stringify(msg.body) : undefined,
  })
    .then(async res => {
      const data = await res.json().catch(() => ({}));
      sendResponse({ ok: res.ok, status: res.status, data });
    })
    .catch(() => sendResponse({ ok: false, offline: true, data: {} }));
  return true; // keep message channel open for async response
});
