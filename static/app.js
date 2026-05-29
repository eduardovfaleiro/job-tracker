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
  await loadJobs();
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
      <p>${esc(job.resume_file)}</p>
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
function openAddModal() {
  document.getElementById("add-modal-overlay").classList.remove("hidden");
}

function closeAddModal(e) {
  if (!e || e.target === document.getElementById("add-modal-overlay")) {
    document.getElementById("add-modal-overlay").classList.add("hidden");
  }
}

async function submitAddJob() {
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
  document.getElementById("f-role").value = "";
  document.getElementById("f-url").value = "";
  closeAddModal();
  await loadJobs();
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
  if (e.key === "Escape") { closeJobModal(); closeAddModal(); }
});

init();
