(function () {
  const TRACKER = "http://localhost:8001";

  function isJobPage() {
    // Gupy job URLs: /jobs/123, /job/123, /job/eyJqb2J... (base64)
    return /\/jobs?\/.+/.test(location.pathname);
  }

  function showMessage(msg) {
    document.getElementById("jt-msg")?.remove();

    const box = document.createElement("div");
    box.id = "jt-msg";

    const text = document.createElement("textarea");
    text.id = "jt-msg-text";
    text.value = msg;
    text.readOnly = true;
    text.rows = 8;

    const copyBtn = document.createElement("button");
    copyBtn.id = "jt-copy-btn";
    copyBtn.textContent = "Copiar mensagem";
    copyBtn.addEventListener("click", () => {
      navigator.clipboard.writeText(msg).then(() => {
        copyBtn.textContent = "✓ Copiado!";
        setTimeout(() => { copyBtn.textContent = "Copiar mensagem"; }, 2000);
      });
    });

    const closeBtn = document.createElement("button");
    closeBtn.id = "jt-close-btn";
    closeBtn.textContent = "✕";
    closeBtn.addEventListener("click", () => box.remove());

    box.appendChild(closeBtn);
    box.appendChild(text);
    box.appendChild(copyBtn);
    document.body.appendChild(box);
  }

  function injectButton() {
    if (!isJobPage()) return;
    if (document.getElementById("jt-btn")) return;

    const btn = document.createElement("button");
    btn.id = "jt-btn";
    btn.textContent = "💼 Salvar no Tracker";
    document.body.appendChild(btn);

    btn.addEventListener("click", async () => {
      btn.disabled = true;
      btn.textContent = "⏳ Analisando…";

      try {
        const analyzeRes = await fetch(`${TRACKER}/api/jobs/analyze`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ description: "", company_url: location.href }),
        });

        if (!analyzeRes.ok) {
          const err = await analyzeRes.json().catch(() => ({}));
          throw new Error(err.detail || `HTTP ${analyzeRes.status}`);
        }

        const job = await analyzeRes.json();

        await fetch(`${TRACKER}/api/jobs`, {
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

        btn.textContent = `✓ ${job.company} · ${job.role}`;
        btn.classList.add("jt-success");

        if (job.recruiter_message) {
          showMessage(job.recruiter_message);
        }

      } catch (err) {
        const isOffline = err instanceof TypeError && err.message.includes("fetch");
        btn.textContent = isOffline ? "✗ Tracker offline" : `✗ ${err.message}`;
        btn.classList.add("jt-error");
        btn.disabled = false;
        setTimeout(() => {
          btn.textContent = "💼 Salvar no Tracker";
          btn.classList.remove("jt-error");
        }, 4000);
      }
    });
  }

  // Gupy é uma SPA Next.js — aguarda hydration e também observa
  // navegações client-side (ex: lista de vagas → detalhe da vaga)
  injectButton();

  const observer = new MutationObserver(() => injectButton());
  observer.observe(document.body, { childList: true, subtree: false });
})();
