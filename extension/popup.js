async function getCurrentHostname() {
  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
  if (!tab || !tab.url) return null;
  try {
    return new URL(tab.url).hostname;
  } catch {
    return null;
  }
}

function getSites() {
  return new Promise(resolve => {
    chrome.storage.local.get("sites", ({ sites }) => resolve(sites || []));
  });
}

function saveSites(sites) {
  return new Promise(resolve => {
    chrome.storage.local.set({ sites }, resolve);
  });
}

function renderList(sites) {
  const container = document.getElementById("sites-list");
  container.innerHTML = "";

  if (sites.length === 0) {
    container.innerHTML = '<div id="empty">Nenhum site cadastrado.</div>';
    return;
  }

  for (const host of sites) {
    const row = document.createElement("div");
    row.className = "site-row";

    const name = document.createElement("span");
    name.className = "site-name";
    name.textContent = host;

    const removeBtn = document.createElement("button");
    removeBtn.className = "remove-btn";
    removeBtn.textContent = "✕";
    removeBtn.title = "Remover";
    removeBtn.addEventListener("click", async () => {
      const updated = (await getSites()).filter(s => s !== host);
      await saveSites(updated);
      renderList(updated);
    });

    row.appendChild(name);
    row.appendChild(removeBtn);
    container.appendChild(row);
  }
}

function normalizeHost(raw) {
  const s = raw.trim().toLowerCase()
    .replace(/^https?:\/\//, "")
    .replace(/\/.*$/, "");
  return s;
}

async function main() {
  const hostname = await getCurrentHostname();

  const hostEl = document.getElementById("current-host");
  hostEl.textContent = hostname ? `Site atual: ${hostname}` : "Nenhuma aba ativa";

  const input = document.getElementById("add-input");
  if (hostname) input.value = hostname;

  const sites = await getSites();
  renderList(sites);

  document.getElementById("add-btn").addEventListener("click", async () => {
    const value = normalizeHost(input.value);
    if (!value) return;

    const current = await getSites();
    if (current.includes(value)) return;

    const updated = [...current, value];
    await saveSites(updated);
    renderList(updated);
  });

  input.addEventListener("keydown", e => {
    if (e.key === "Enter") document.getElementById("add-btn").click();
  });

  // Settings Logic
  const toggle = document.getElementById("settings-toggle");
  const panel = document.getElementById("settings-panel");
  const trackerInput = document.getElementById("tracker-url");
  const status = document.getElementById("settings-status");

  toggle.addEventListener("click", () => {
    panel.style.display = panel.style.display === "none" ? "block" : "none";
  });

  chrome.storage.local.get("trackerUrl", ({ trackerUrl }) => {
    if (trackerUrl) trackerInput.value = trackerUrl;
  });

  let timeout;
  trackerInput.addEventListener("input", () => {
    clearTimeout(timeout);
    timeout = setTimeout(() => {
      const val = trackerInput.value.trim().replace(/\/$/, "");
      chrome.storage.local.set({ trackerUrl: val }, () => {
        status.textContent = "Salvo!";
        setTimeout(() => { status.textContent = ""; }, 2000);
      });
    }, 500);
  });
}

main();
