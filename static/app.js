const COLUMNS = [
  { id: "salva",      label: "Salva",       cls: "col-salva" },
  { id: "aplicada",   label: "Aplicada",    cls: "col-aplicada" },
  { id: "em_processo",label: "Em Processo", cls: "col-processo" },
  { id: "oferta",     label: "Oferta",      cls: "col-oferta" },
  { id: "arquivada",  label: "Arquivada",   cls: "col-arquivada" },
];

let jobs = [];
let currentJobId = null;
let draggedId = null;

// ── Init ──────────────────────────────────────────────
async function init() {
  renderBoard();
  await Promise.all([loadJobs(), loadBalance(), checkResumeButtonState()]);
}

async function loadBalance() {
  try {
    const res = await fetch("/api/balance");
    const data = await res.json();
    const chip = document.getElementById("balance-chip");
    if (data.available) {
      const valor = data.brl != null ? `R$${data.brl.toFixed(2)}` : data.original;
      const est   = data.analyses_left != null ? ` · ~${data.analyses_left.toLocaleString()} análises` : "";
      chip.textContent = valor + est;
      chip.classList.remove("hidden");
    }
  } catch (_) {}
}

async function loadJobs() {
  const res = await fetch("/api/jobs");
  jobs = await res.json();
  renderCards();
  renderStats();
}

// ── Board skeleton ─────────────────────────────────────
function renderBoard() {
  const board = document.getElementById("board");
  board.innerHTML = COLUMNS.map(col => `
    <div class="column ${col.cls}" data-status="${col.id}">
      <div class="column-header">
        <span class="col-label">
          <span class="col-dot"></span>
          ${col.label}
        </span>
        <span class="col-count" id="count-${col.id}">0</span>
      </div>
      <div class="cards" id="cards-${col.id}"
           ondragover="onDragOver(event)"
           ondragleave="onDragLeave(event)"
           ondrop="onDrop(event, '${col.id}')">
      </div>
    </div>
  `).join("");
}

function renderCards() {
  COLUMNS.forEach(col => {
    const container = document.getElementById(`cards-${col.id}`);
    const colJobs = jobs.filter(j => j.status === col.id);
    document.getElementById(`count-${col.id}`).textContent = colJobs.length;
    container.innerHTML = colJobs.map(j => cardHTML(j)).join("");
  });
}

function cardHTML(j) {
  const date = j.applied_at
    ? new Date(j.applied_at).toLocaleDateString("pt-BR", { day:"2-digit", month:"short" })
    : new Date(j.created_at).toLocaleDateString("pt-BR", { day:"2-digit", month:"short" });
  return `
    <div class="card" draggable="true"
         data-id="${j.id}"
         ondragstart="onDragStart(event, ${j.id})"
         ondragend="onDragEnd(event)"
         onclick="openJob(${j.id})">
      <div class="card-company">${esc(j.company)}</div>
      <div class="card-role">${esc(j.role)}</div>
      <div class="card-footer">
        <span class="card-date">${date}</span>
        ${j.referral_requested ? '<span class="badge-referral">Indicação</span>' : ''}
      </div>
    </div>
  `;
}

function renderStats() {
  const applied  = jobs.filter(j => j.status === "aplicada").length;
  const processo = jobs.filter(j => j.status === "em_processo").length;
  const referral = jobs.filter(j => j.referral_requested).length;
  document.getElementById("stats").innerHTML = `
    <span class="stat-chip">${jobs.length} total</span>
    <span class="stat-chip">${applied} aplicadas</span>
    ${processo ? `<span class="stat-chip">${processo} em processo</span>` : ""}
    ${referral ? `<span class="stat-chip">🤝 ${referral} indicações</span>` : ""}
  `;
}

// ── Drag & Drop ────────────────────────────────────────
function onDragStart(e, id) {
  draggedId = id;
  e.target.classList.add("dragging");
  e.dataTransfer.effectAllowed = "move";
}

function onDragEnd(e) {
  e.target.classList.remove("dragging");
}

function onDragOver(e) {
  e.preventDefault();
  e.currentTarget.classList.add("drag-over");
}

function onDragLeave(e) {
  e.currentTarget.classList.remove("drag-over");
}

async function onDrop(e, newStatus) {
  e.preventDefault();
  e.currentTarget.classList.remove("drag-over");
  if (!draggedId) return;

  const job = jobs.find(j => j.id === draggedId);
  if (!job || job.status === newStatus) return;

  const extra = newStatus === "aplicada" && job.status === "salva"
    ? { applied_at: new Date().toISOString() }
    : {};

  await fetch(`/api/jobs/${draggedId}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ status: newStatus, ...extra }),
  });

  draggedId = null;
  await loadJobs();
}

// ── Job Modal ──────────────────────────────────────────
async function openJob(id) {
  currentJobId = id;
  const job = jobs.find(j => j.id === id);
  if (!job) return;

  const overlay = document.getElementById("modal-overlay");
  const content = document.getElementById("modal-content");

  const dateLabel = job.applied_at
    ? `Aplicado em ${new Date(job.applied_at).toLocaleDateString("pt-BR")}`
    : `Salvo em ${new Date(job.created_at).toLocaleDateString("pt-BR")}`;

  content.innerHTML = `
    <div class="modal-company">${esc(job.company)}</div>
    <div class="modal-role">${esc(job.role)}</div>

    <div class="modal-section">
      <label>Status</label>
      <select class="status-select" id="modal-status" onchange="updateStatus(this.value)">
        ${COLUMNS.map(c => `<option value="${c.id}" ${job.status === c.id ? "selected" : ""}>${c.label}</option>`).join("")}
      </select>
    </div>

    ${job.url ? `
    <div class="modal-section">
      <label>Link</label>
      <a href="${esc(job.url)}" target="_blank">${esc(job.url)}</a>
    </div>` : ""}

    <div class="modal-section">
      <div class="toggle-row">
        <span>Indicação pedida</span>
        <label class="toggle">
          <input type="checkbox" id="modal-referral" ${job.referral_requested ? "checked" : ""}
                 onchange="updateReferral(this.checked)">
          <span class="toggle-slider"></span>
        </label>
      </div>
    </div>

    ${job.recruiter_message ? `
    <div class="modal-section">
      <label>Mensagem para recrutador</label>
      <div class="msg-box" id="msg-box">
        ${esc(job.recruiter_message)}
        <button class="copy-btn" onclick="copyMsg()">Copiar</button>
      </div>
    </div>` : ""}

    ${job.resume_file ? `
    <div class="modal-section">
      <label>Currículo adaptado</label>
      <a class="btn-download" href="/api/jobs/${job.id}/resume" download="${esc(job.resume_file)}">
        ↓ Baixar PDF
      </a>
    </div>` : ""}

    <div class="modal-section">
      <label>Notas</label>
      <textarea class="notes-input" id="modal-notes" placeholder="Anotações sobre a vaga...">${esc(job.notes || "")}</textarea>
    </div>

    ${job.description ? `
    <div class="modal-section">
      <button class="description-toggle" onclick="toggleDesc(this)">▶ Ver descrição completa</button>
      <div class="description-box" id="desc-box">${esc(job.description)}</div>
    </div>` : ""}

    <div class="modal-section" style="font-size:.75rem;color:var(--text-muted)">${dateLabel}</div>

    <div class="modal-actions">
      <button class="btn-primary" onclick="saveNotes()">Salvar notas</button>
      <button class="btn-danger" onclick="deleteJob()">Excluir</button>
    </div>
  `;

  overlay.classList.remove("hidden");
}

function closeJobModal() {
  document.getElementById("modal-overlay").classList.add("hidden");
  currentJobId = null;
}

function closeModal(e) {
  if (e.target === document.getElementById("modal-overlay")) closeJobModal();
}

async function updateStatus(status) {
  if (!currentJobId) return;
  const extra = status === "aplicada"
    ? { applied_at: new Date().toISOString() }
    : {};
  await fetch(`/api/jobs/${currentJobId}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ status, ...extra }),
  });
  await loadJobs();
}

async function updateReferral(checked) {
  if (!currentJobId) return;
  await fetch(`/api/jobs/${currentJobId}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ referral_requested: checked }),
  });
  await loadJobs();
}

async function saveNotes() {
  if (!currentJobId) return;
  const notes = document.getElementById("modal-notes").value;
  await fetch(`/api/jobs/${currentJobId}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ notes }),
  });
  await loadJobs();
  closeJobModal();
}

async function deleteJob() {
  if (!currentJobId || !confirm("Excluir esta vaga?")) return;
  await fetch(`/api/jobs/${currentJobId}`, { method: "DELETE" });
  closeJobModal();
  await loadJobs();
}

function copyMsg() {
  const text = document.getElementById("msg-box").firstChild.textContent.trim();
  navigator.clipboard.writeText(text).then(() => {
    const btn = document.querySelector(".copy-btn");
    btn.textContent = "Copiado!";
    setTimeout(() => btn.textContent = "Copiar", 1500);
  });
}

function toggleDesc(btn) {
  const box = document.getElementById("desc-box");
  box.classList.toggle("open");
  btn.textContent = box.classList.contains("open")
    ? "▼ Esconder descrição"
    : "▶ Ver descrição completa";
}

// ── Add Modal ──────────────────────────────────────────
let _analyzed = null;

function openAddModal() {
  resetAddModal();
  document.getElementById("add-modal-overlay").classList.remove("hidden");
  setTimeout(() => document.getElementById("f-description").focus(), 50);
}

function closeAddModal(e) {
  if (!e || e.target === document.getElementById("add-modal-overlay")) {
    document.getElementById("add-modal-overlay").classList.add("hidden");
  }
}

function switchAddTab(tab) {
  document.getElementById("add-pane-ai").classList.toggle("hidden", tab !== "ai");
  document.getElementById("add-pane-manual").classList.toggle("hidden", tab !== "manual");
  document.getElementById("tab-btn-ai").classList.toggle("active", tab === "ai");
  document.getElementById("tab-btn-manual").classList.toggle("active", tab === "manual");
}

function resetAddModal() {
  switchAddTab("ai");
  document.getElementById("ai-state-input").classList.remove("hidden");
  document.getElementById("ai-state-loading").classList.add("hidden");
  document.getElementById("ai-state-result").classList.add("hidden");
  document.getElementById("f-description").value = "";
  document.getElementById("f-company-url").value = "";
  document.getElementById("f-recruiter-name").value = "";
  onUrlInput("");
  _analyzed = null;
}

function onUrlInput(val) {
  const isGupy = val.includes(".gupy.io");
  const group  = document.getElementById("f-description-group");
  const req    = document.getElementById("f-description-required");
  group.style.opacity = isGupy ? ".4" : "1";
  req.textContent = isGupy ? "(opcional)" : "*";
}

async function analyzeJob() {
  const companyUrl  = document.getElementById("f-company-url").value.trim();
  const isGupy      = companyUrl.includes(".gupy.io");
  const description = document.getElementById("f-description").value.trim();
  if (!isGupy && !description) {
    alert("Cole a descrição da vaga ou informe um link do Gupy.");
    return;
  }
  const recruiterName  = document.getElementById("f-recruiter-name").value.trim();

  document.getElementById("ai-state-input").classList.add("hidden");
  document.getElementById("ai-state-loading").classList.remove("hidden");

  try {
    const res = await fetch("/api/jobs/analyze", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ description, company_url: companyUrl || null, recruiter_name: recruiterName || null }),
    });
    if (!res.ok) {
      const err = await res.json();
      throw new Error(err.detail || "Erro desconhecido");
    }
    _analyzed = await res.json();
    _analyzed._description = description;

    document.getElementById("r-company").value = _analyzed.company;
    document.getElementById("r-role").value    = _analyzed.role;
    document.getElementById("r-message").textContent = _analyzed.recruiter_message;

    const t = _analyzed.tokens;
    document.getElementById("r-token-info").textContent =
      t ? `${t.total.toLocaleString()} tokens usados nessa análise (${t.prompt.toLocaleString()} prompt + ${t.completion.toLocaleString()} resposta)` : "";

    document.getElementById("ai-state-loading").classList.add("hidden");
    document.getElementById("ai-state-result").classList.remove("hidden");
  } catch (e) {
    document.getElementById("ai-state-loading").classList.add("hidden");
    document.getElementById("ai-state-input").classList.remove("hidden");
    alert(`Erro: ${e.message}`);
  }
}

function copyAnalyzedMsg() {
  const text = document.getElementById("r-message").textContent;
  navigator.clipboard.writeText(text).then(() => {
    const btn = document.querySelector("#r-msg-box .copy-btn");
    btn.textContent = "Copiado!";
    setTimeout(() => btn.textContent = "Copiar", 1500);
  });
}

async function saveAnalyzedJob() {
  if (!_analyzed) return;
  const company = document.getElementById("r-company").value.trim();
  const role    = document.getElementById("r-role").value.trim();
  if (!company || !role) { alert("Empresa e cargo são obrigatórios."); return; }

  await fetch("/api/jobs", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      company,
      role,
      description:       _analyzed._description,
      recruiter_message: _analyzed.recruiter_message,
      resume_file:       _analyzed.resume_file,
      tokens_used:       _analyzed.tokens?.total ?? 0,
    }),
  });
  closeAddModal();
  await Promise.all([loadJobs(), loadBalance()]);
}

async function submitManualJob() {
  const company = document.getElementById("f-company").value.trim();
  const role    = document.getElementById("f-role").value.trim();
  const url     = document.getElementById("f-url").value.trim();
  const status  = document.getElementById("f-status").value;
  if (!company || !role) { alert("Empresa e cargo são obrigatórios."); return; }

  await fetch("/api/jobs", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ company, role, url, status }),
  });
  document.getElementById("f-company").value = "";
  document.getElementById("f-role").value    = "";
  document.getElementById("f-url").value     = "";
  closeAddModal();
  await loadJobs();
}

// ── Resume Modal ───────────────────────────────────────
let _blobUrls = [];

function _trackBlob(url) { _blobUrls.push(url); return url; }

function openFullscreen(containerId) {
  const iframe = document.querySelector(`#${containerId} iframe`);
  if (!iframe) return;
  const fn = iframe.requestFullscreen || iframe.webkitRequestFullscreen || iframe.mozRequestFullScreen;
  if (fn) fn.call(iframe);
  else window.open(iframe.src, "_blank");
}

function _revokeBlobs() {
  _blobUrls.forEach(u => URL.revokeObjectURL(u));
  _blobUrls = [];
}

async function checkResumeButtonState() {
  try {
    const res = await fetch("/api/resume/status");
    const { exists } = await res.json();
    updateResumeButton(exists);
  } catch (_) {}
}

function updateResumeButton(exists) {
  document.getElementById("resume-dot").classList.toggle("hidden", !exists);
  document.getElementById("btn-resume-label").textContent = exists ? "Currículo" : "Importar Currículo";
  document.getElementById("btn-resume").classList.toggle("has-resume", exists);
}

async function openResumeModal() {
  document.getElementById("resume-modal-overlay").classList.remove("hidden");
  const { exists } = await fetch("/api/resume/status").then(r => r.json()).catch(() => ({ exists: false }));
  if (exists) {
    switchResumeMainView("manage");
    showResumePdfPreview();
  } else {
    switchResumeMainView("import");
    switchResumeTab("tex");
  }
}

function closeResumeModal(e) {
  if (!e || e.target === document.getElementById("resume-modal-overlay")) {
    document.getElementById("resume-modal-overlay").classList.add("hidden");
    resetPdfState();
    _revokeBlobs();
  }
}

function switchResumeMainView(view) {
  document.getElementById("resume-view-manage").classList.toggle("hidden", view !== "manage");
  document.getElementById("resume-view-import").classList.toggle("hidden", view !== "import");
  if (view === "manage") {
    document.getElementById("resume-sub-preview").classList.remove("hidden");
    document.getElementById("resume-sub-edit").classList.add("hidden");
  }
  if (view === "import") {
    switchResumeTab("tex");
    resetPdfState();
    document.getElementById("resume-status").classList.add("hidden");
  }
}

// ── Manage view ────────────────────────────────────────
async function showResumePdfPreview() {
  const container = document.getElementById("resume-pdf-container");
  container.innerHTML = '<div class="pdf-loading"><div class="spinner"></div><p>Compilando PDF...</p></div>';
  try {
    const res = await fetch("/api/resume/pdf");
    if (!res.ok) throw new Error("Falha ao compilar");
    const url = _trackBlob(URL.createObjectURL(await res.blob()));
    container.innerHTML = `<iframe src="${url}#toolbar=0" class="resume-pdf-frame"></iframe>`;
  } catch (err) {
    container.innerHTML = `<p class="pdf-error">Não foi possível gerar o preview: ${err.message}</p>`;
  }
}

async function openResumeEdit() {
  try {
    const data = await fetch("/api/resume").then(r => r.json());
    document.getElementById("resume-edit-textarea").value = data.content;
  } catch {
    alert("Erro ao carregar o currículo"); return;
  }
  document.getElementById("resume-sub-preview").classList.add("hidden");
  document.getElementById("resume-sub-edit").classList.remove("hidden");
  switchEditTab("code");
}

function cancelResumeEdit() {
  document.getElementById("resume-sub-edit").classList.add("hidden");
  document.getElementById("resume-sub-preview").classList.remove("hidden");
}

async function switchEditTab(tab) {
  document.getElementById("edit-pane-code").classList.toggle("hidden", tab !== "code");
  document.getElementById("edit-pane-render").classList.toggle("hidden", tab !== "render");
  document.getElementById("edit-tab-code").classList.toggle("active", tab === "code");
  document.getElementById("edit-tab-render").classList.toggle("active", tab === "render");
  if (tab === "render") await _renderLatexInto(
    document.getElementById("resume-edit-textarea").value,
    document.getElementById("edit-pdf-container")
  );
}

async function saveEditedResume() {
  const content = document.getElementById("resume-edit-textarea").value.trim();
  if (!content) return;
  try {
    const res = await fetch("/api/resume", {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ content }),
    });
    if (!res.ok) throw new Error((await res.json()).detail || "Erro");
    cancelResumeEdit();
    showResumePdfPreview();
    updateResumeButton(true);
  } catch (err) {
    alert(`Erro: ${err.message}`);
  }
}

async function deleteResume() {
  if (!confirm("Excluir o currículo base? Currículos já gerados não são afetados.")) return;
  await fetch("/api/resume", { method: "DELETE" });
  document.getElementById("resume-modal-overlay").classList.add("hidden");
  _revokeBlobs();
  updateResumeButton(false);
}

// ── Import view ────────────────────────────────────────
function switchResumeTab(tab) {
  document.getElementById("resume-pane-tex").classList.toggle("hidden", tab !== "tex");
  document.getElementById("resume-pane-pdf").classList.toggle("hidden", tab !== "pdf");
  document.getElementById("rtab-btn-tex").classList.toggle("active", tab === "tex");
  document.getElementById("rtab-btn-pdf").classList.toggle("active", tab === "pdf");
}

function resumeDragOver(e) {
  e.preventDefault();
  e.currentTarget.classList.add("drop-zone-over");
}

function resumeDragLeave(e) {
  e.currentTarget.classList.remove("drop-zone-over");
}

function resumeTexDrop(e) {
  e.preventDefault();
  e.currentTarget.classList.remove("drop-zone-over");
  const file = e.dataTransfer.files[0];
  if (file) uploadResumeTex(file);
}

function resumePdfDrop(e) {
  e.preventDefault();
  e.currentTarget.classList.remove("drop-zone-over");
  const file = e.dataTransfer.files[0];
  if (file) convertPdfResume(file);
}

async function uploadResumeTex(file) {
  if (!file) return;
  if (!file.name.endsWith(".tex")) { alert("Por favor, selecione um arquivo .tex"); return; }
  const statusEl = document.getElementById("resume-status");
  statusEl.textContent = "Enviando...";
  statusEl.className = "resume-status-msg";
  const form = new FormData();
  form.append("file", file);
  try {
    const res = await fetch("/api/resume", { method: "POST", body: form });
    if (!res.ok) throw new Error((await res.json()).detail || "Erro");
    updateResumeButton(true);
    switchResumeMainView("manage");
    showResumePdfPreview();
  } catch (err) {
    statusEl.textContent = `Erro: ${err.message}`;
    statusEl.className = "resume-status-msg error";
  }
}

async function convertPdfResume(file) {
  if (!file) return;
  if (!file.name.endsWith(".pdf")) { alert("Por favor, selecione um arquivo .pdf"); return; }
  document.getElementById("pdf-state-input").classList.add("hidden");
  document.getElementById("pdf-state-loading").classList.remove("hidden");
  document.getElementById("pdf-file-input").value = "";
  const form = new FormData();
  form.append("file", file);
  try {
    const res = await fetch("/api/resume/from-pdf", { method: "POST", body: form });
    if (!res.ok) throw new Error((await res.json()).detail || "Erro");
    const data = await res.json();
    document.getElementById("pdf-latex-preview").value = data.latex;
    document.getElementById("pdf-state-loading").classList.add("hidden");
    document.getElementById("pdf-state-preview").classList.remove("hidden");
    switchPdfPreviewTab("code");
  } catch (err) {
    document.getElementById("pdf-state-loading").classList.add("hidden");
    document.getElementById("pdf-state-input").classList.remove("hidden");
    alert(`Erro: ${err.message}`);
  }
}

async function switchPdfPreviewTab(tab) {
  document.getElementById("pdf-pane-code").classList.toggle("hidden", tab !== "code");
  document.getElementById("pdf-pane-render").classList.toggle("hidden", tab !== "render");
  document.getElementById("pdf-tab-code").classList.toggle("active", tab === "code");
  document.getElementById("pdf-tab-render").classList.toggle("active", tab === "render");
  if (tab === "render") await _renderLatexInto(
    document.getElementById("pdf-latex-preview").value,
    document.getElementById("pdf-render-container")
  );
}

async function _renderLatexInto(latex, container) {
  container.innerHTML = '<div class="pdf-loading"><div class="spinner"></div><p>Compilando...</p></div>';
  try {
    const res = await fetch("/api/resume/compile", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ latex }),
    });
    if (!res.ok) throw new Error("Falha ao compilar");
    const url = _trackBlob(URL.createObjectURL(await res.blob()));
    container.innerHTML = `<iframe src="${url}#toolbar=0" class="resume-pdf-frame"></iframe>`;
  } catch (err) {
    container.innerHTML = `<p class="pdf-error">Erro ao compilar: ${err.message}</p>`;
  }
}

function resetPdfState() {
  document.getElementById("pdf-state-input").classList.remove("hidden");
  document.getElementById("pdf-state-loading").classList.add("hidden");
  document.getElementById("pdf-state-preview").classList.add("hidden");
  const inp = document.getElementById("pdf-file-input");
  if (inp) inp.value = "";
}

async function savePdfLatex() {
  const latex = document.getElementById("pdf-latex-preview").value.trim();
  if (!latex) return;
  const blob = new Blob([latex], { type: "text/plain" });
  const form = new FormData();
  form.append("file", blob, "resume.tex");
  try {
    const res = await fetch("/api/resume", { method: "POST", body: form });
    if (!res.ok) throw new Error((await res.json()).detail || "Erro");
    updateResumeButton(true);
    resetPdfState();
    switchResumeMainView("manage");
    showResumePdfPreview();
  } catch (err) {
    alert(`Erro ao salvar: ${err.message}`);
  }
}

// ── Helpers ────────────────────────────────────────────
function esc(s) {
  return String(s ?? "")
    .replace(/&/g,"&amp;")
    .replace(/</g,"&lt;")
    .replace(/>/g,"&gt;")
    .replace(/"/g,"&quot;");
}

document.addEventListener("keydown", e => {
  if (e.key === "Escape") { closeJobModal(); closeAddModal(); closeResumeModal(); }
});

init();

document.addEventListener("visibilitychange", () => {
  if (document.visibilityState === "visible") loadBalance();
});
