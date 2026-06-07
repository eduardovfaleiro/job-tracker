(function () {
  async function getTrackerUrl() {
    const { trackerUrl } = await chrome.storage.local.get("trackerUrl");
    return trackerUrl || "http://localhost:8000";
  }

  function extractPageText() {

    const clone = document.body.cloneNode(true);
    clone.querySelectorAll(
      'script, style, nav, footer, header, aside, ' +
      '[role="navigation"], [role="banner"], [role="complementary"]'
    ).forEach(el => el.remove());

    const main = clone.querySelector('main, [role="main"], article');
    const source = main || clone;

    return source.textContent
      .replace(/[ \t]+/g, " ")
      .replace(/\n{3,}/g, "\n\n")
      .trim()
      .slice(0, 12000);
  }

  function showResults(panel, msg, downloadUrl) {
    ["jt-divider", "jt-msg-text", "jt-copy-btn", "jt-dl-btn"].forEach(id => {
      document.getElementById(id)?.remove();
    });

    const divider = document.createElement("hr");
    divider.id = "jt-divider";
    panel.appendChild(divider);

    if (msg) {
      const text = document.createElement("textarea");
      text.id = "jt-msg-text";
      text.value = msg;
      text.readOnly = true;
      text.rows = 6;
      panel.appendChild(text);

      const copyBtn = document.createElement("button");
      copyBtn.id = "jt-copy-btn";
      copyBtn.textContent = "Copiar mensagem";
      copyBtn.addEventListener("click", () => {
        navigator.clipboard.writeText(msg).then(() => {
          copyBtn.textContent = "✓ Copiado!";
          setTimeout(() => { copyBtn.textContent = "Copiar mensagem"; }, 2000);
        });
      });
      panel.appendChild(copyBtn);
    }

    if (downloadUrl) {
      const dlBtn = document.createElement("a");
      dlBtn.id = "jt-dl-btn";
      dlBtn.textContent = "⬇ Baixar currículo";
      dlBtn.href = downloadUrl;
      dlBtn.target = "_blank";
      dlBtn.rel = "noopener";
      panel.appendChild(dlBtn);
    }
  }

  function injectUI() {
    if (document.getElementById("jt-panel")) return;

    const panel = document.createElement("div");
    panel.id = "jt-panel";

    // Header
    const header = document.createElement("div");
    header.id = "jt-header";

    const title = document.createElement("span");
    title.id = "jt-title";
    title.textContent = "💼 Job Tracker";

    const closeBtn = document.createElement("button");
    closeBtn.id = "jt-close-btn";
    closeBtn.textContent = "✕";
    closeBtn.addEventListener("click", () => panel.remove());

    header.appendChild(title);
    header.appendChild(closeBtn);
    panel.appendChild(header);

    // Company context
    const label = document.createElement("label");
    label.htmlFor = "jt-about";
    label.textContent = "🏢 Site ou descrição da empresa";
    label.id = "jt-label";
    panel.appendChild(label);

    const about = document.createElement("textarea");
    about.id = "jt-about";
    about.rows = 3;
    about.placeholder = "https://empresa.com.br — ou descreva o que a empresa faz";
    panel.appendChild(about);

    // Save button
    const btn = document.createElement("button");
    btn.id = "jt-btn";
    btn.textContent = "Salvar no Tracker";
    btn.disabled = true;
    panel.appendChild(btn);

    document.body.appendChild(panel);

    about.addEventListener("input", () => {
      btn.disabled = !about.value.trim();
    });

    btn.addEventListener("click", async () => {
      btn.disabled = true;
      btn.textContent = "⏳ Analisando…";

      try {
        const description = extractPageText();
        const company_about = about.value.trim();
        const TRACKER = await getTrackerUrl();

        const analyzeRes = await fetch(`${TRACKER}/api/jobs/analyze`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ description, company_url: location.href, company_about }),
        });

        if (!analyzeRes.ok) {
          const err = await analyzeRes.json().catch(() => ({}));
          throw new Error(err.detail || `HTTP ${analyzeRes.status}`);
        }

        const job = await analyzeRes.json();

        const saveRes = await fetch(`${TRACKER}/api/jobs`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            company:           job.company,
            role:              job.role,
            url:               location.href,
            recruiter_message: job.recruiter_message || "",
            resume_file:       job.resume_file || "",
            status:            "salva",
            tokens_used:       (job.tokens && job.tokens.total) || 0,
          }),
        });
        const saved = await saveRes.json();

        btn.textContent = `✓ ${job.company} · ${job.role}`;
        btn.classList.add("jt-success");

        const downloadUrl = (job.resume_file && saved.id)
          ? `${TRACKER}/api/jobs/${saved.id}/resume`
          : null;

        if (job.recruiter_message || downloadUrl) {
          showResults(panel, job.recruiter_message, downloadUrl);
        }

      } catch (err) {
        const isOffline = err instanceof TypeError && err.message.includes("fetch");
        btn.textContent = isOffline ? "✗ Tracker offline" : `✗ ${err.message}`;
        btn.classList.add("jt-error");
        btn.disabled = false;
        setTimeout(() => {
          btn.textContent = "Salvar no Tracker";
          btn.classList.remove("jt-error");
        }, 4000);
      }
    });
  }

  function siteMatches(hostname, list) {
    return list.some(p => hostname === p || hostname.endsWith("." + p));
  }

  function handleStorageChange(changes, areaName) {
    if (areaName === "local" && changes.sites) {
      const list = changes.sites.newValue || [];
      if (siteMatches(location.hostname, list)) {
        injectUI();
      } else {
        document.getElementById("jt-panel")?.remove();
      }
    }
  }

  function init() {
    chrome.storage.local.get("sites", ({ sites }) => {
      const list = sites || [];
      if (siteMatches(location.hostname, list)) {
        injectUI();
      }
    });

    const observer = new MutationObserver(() => {
      chrome.storage.local.get("sites", ({ sites }) => {
        const list = sites || [];
        if (siteMatches(location.hostname, list) && !document.getElementById("jt-panel")) {
          injectUI();
        }
      });
    });
    observer.observe(document.body, { childList: true, subtree: false });

    chrome.storage.onChanged.addListener(handleStorageChange);
  }

  init();
})();
