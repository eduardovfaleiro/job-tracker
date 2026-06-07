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
    const aboutLabel = document.createElement("label");
    aboutLabel.htmlFor = "jt-about";
    aboutLabel.textContent = "🏢 Site ou descrição da empresa";
    aboutLabel.className = "jt-label";
    panel.appendChild(aboutLabel);

    const about = document.createElement("textarea");
    about.id = "jt-about";
    about.rows = 2;
    about.placeholder = "https://empresa.com.br — ou descreva o que a empresa faz";
    panel.appendChild(about);

    // Job Description (Manual)
    const jobLabel = document.createElement("label");
    jobLabel.htmlFor = "jt-job-desc";
    jobLabel.textContent = "📝 Descrição da vaga (opcional)";
    jobLabel.className = "jt-label";
    panel.appendChild(jobLabel);

    const jobDesc = document.createElement("textarea");
    jobDesc.id = "jt-job-desc";
    jobDesc.rows = 4;
    jobDesc.placeholder = "Cole a descrição aqui para ignorar a captura automática";
    panel.appendChild(jobDesc);

    // Save button
    const btn = document.createElement("button");
    btn.id = "jt-btn";
    btn.textContent = "Salvar no Tracker";
    btn.disabled = true;
    panel.appendChild(btn);

    document.body.appendChild(panel);

    const validate = () => {
      btn.disabled = !about.value.trim();
    };
    about.addEventListener("input", validate);
    jobDesc.addEventListener("input", validate);

    btn.addEventListener("click", async () => {
      btn.disabled = true;
      btn.textContent = "⏳ Analisando…";

      try {
        const manualDesc = jobDesc.value.trim();
        const description = manualDesc || extractPageText();
        const company_about = about.value.trim();
        const TRACKER = await getTrackerUrl();

        async function bgFetch(url, body) {
          const res = await chrome.runtime.sendMessage({
            type: "FETCH", url, method: "POST",
            headers: { "Content-Type": "application/json" },
            body,
          });
          if (res.offline) throw Object.assign(new Error("Failed to fetch"), { offline: true });
          if (!res.ok) throw new Error(res.data.detail || `HTTP ${res.status}`);
          return res.data;
        }

        const job = await bgFetch(`${TRACKER}/api/jobs/analyze`, {
          description, company_url: location.href, company_about,
        });

        const saved = await bgFetch(`${TRACKER}/api/jobs`, {
          company:           job.company,
          role:              job.role,
          url:               location.href,
          recruiter_message: job.recruiter_message || "",
          resume_file:       job.resume_file || "",
          status:            "salva",
          tokens_used:       (job.tokens && job.tokens.total) || 0,
        });

        btn.textContent = `✓ ${job.company} · ${job.role}`;
        btn.classList.add("jt-success");

        const downloadUrl = (job.resume_file && saved.id)
          ? `${TRACKER}/api/jobs/${saved.id}/resume`
          : null;

        if (job.recruiter_message || downloadUrl) {
          showResults(panel, job.recruiter_message, downloadUrl);
        }

      } catch (err) {
        const isOffline = err.offline || (err instanceof TypeError && err.message.includes("fetch"));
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
