# Plano: Extensão de Browser — Gupy → Job Tracker

Extensão Chrome/Firefox que detecta páginas de vaga no Gupy e oferece um botão para analisar e salvar a vaga no tracker local, sem copiar nada manualmente.

---

## Estrutura de arquivos

```
extension/
  manifest.json       # Manifest V3
  content.js          # Injeta o botão e gerencia o fluxo
  content.css         # Estilos do botão e toast
  icons/
    icon16.png
    icon48.png
    icon128.png
```

Sem popup, sem background script. Tudo no content script.

---

## manifest.json

```json
{
  "manifest_version": 3,
  "name": "Job Tracker - Gupy",
  "version": "1.0",
  "description": "Salva vagas do Gupy no seu job tracker local.",
  "permissions": ["activeTab"],
  "host_permissions": [
    "*://*.gupy.io/*",
    "http://localhost:8001/*"
  ],
  "content_scripts": [
    {
      "matches": ["*://*.gupy.io/jobs/*", "*://*.gupy.io/job/*"],
      "js": ["content.js"],
      "css": ["content.css"],
      "run_at": "document_idle"
    }
  ],
  "icons": {
    "16":  "icons/icon16.png",
    "48":  "icons/icon48.png",
    "128": "icons/icon128.png"
  }
}
```

---

## Fluxo de uso

```
Usuário abre vaga no Gupy
        ↓
content.js injeta botão flutuante "💼 Salvar no Tracker"
        ↓
Usuário clica no botão
        ↓
POST localhost:8001/api/jobs/analyze
  body: { description: "", company_url: <url atual> }
        ↓
API raspa o Gupy via __NEXT_DATA__, chama DeepSeek
retorna: { company, role, recruiter_message, resume_file }
        ↓
POST localhost:8001/api/jobs
  body: { company, role, url, recruiter_message, resume_file, status: "salva" }
        ↓
Botão vira "✓ Salvo! {empresa} - {cargo}"
some após 4 segundos
```

---

## content.js — lógica principal

```javascript
const TRACKER = "http://localhost:8001";

function injectButton() {
  if (document.getElementById("jt-btn")) return;

  const btn = document.createElement("button");
  btn.id = "jt-btn";
  btn.textContent = "💼 Salvar no Tracker";
  document.body.appendChild(btn);

  btn.addEventListener("click", async () => {
    btn.disabled = true;
    btn.textContent = "⏳ Analisando...";

    try {
      // 1. Analisa a vaga (a API raspa o Gupy pelo URL)
      const analyzeRes = await fetch(`${TRACKER}/api/jobs/analyze`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ description: "", company_url: location.href }),
      });

      if (!analyzeRes.ok) throw new Error(`Analyze: ${analyzeRes.status}`);
      const job = await analyzeRes.json();

      // 2. Salva no banco
      await fetch(`${TRACKER}/api/jobs`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          company:           job.company,
          role:              job.role,
          url:               location.href,
          recruiter_message: job.recruiter_message,
          resume_file:       job.resume_file || "",
          status:            "salva",
          tokens_used:       job.tokens?.total || 0,
        }),
      });

      btn.textContent = `✓ ${job.company} — ${job.role}`;
      btn.classList.add("jt-success");
      setTimeout(() => btn.remove(), 4000);

    } catch (err) {
      btn.textContent = "✗ Erro — tente novamente";
      btn.classList.add("jt-error");
      btn.disabled = false;
      console.error("[JobTracker]", err);
    }
  });
}

// Aguarda o React montar a página
if (document.readyState === "complete") {
  injectButton();
} else {
  window.addEventListener("load", injectButton);
}
```

---

## content.css — botão flutuante

```css
#jt-btn {
  position: fixed;
  bottom: 24px;
  right: 24px;
  z-index: 99999;
  padding: 10px 18px;
  border: none;
  border-radius: 8px;
  background: #1a73e8;
  color: #fff;
  font-size: 14px;
  font-family: sans-serif;
  cursor: pointer;
  box-shadow: 0 2px 8px rgba(0,0,0,0.3);
  transition: background 0.2s;
}
#jt-btn:hover:not(:disabled) { background: #1558b0; }
#jt-btn:disabled { cursor: default; opacity: 0.8; }
#jt-btn.jt-success { background: #188038; }
#jt-btn.jt-error   { background: #c5221f; }
```

---

## Ajuste necessário no api.py — CORS

O browser bloqueia fetch de extensão para localhost sem CORS headers.  
Adicionar antes de `app.mount(...)`:

```python
from fastapi.middleware.cors import CORSMiddleware

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],   # ou restringir a chrome-extension://*
    allow_methods=["POST", "GET", "PATCH", "DELETE"],
    allow_headers=["Content-Type"],
)
```

---

## Instalação

1. Gerar ícones (pode ser qualquer PNG 16/48/128px) e salvar em `extension/icons/`
2. Abrir `chrome://extensions` (ou `edge://extensions`)
3. Ativar **Modo do desenvolvedor**
4. Clicar em **Carregar sem compactação** → selecionar a pasta `extension/`
5. Garantir que o tracker está rodando (`make serve`)

---

## Pontos de atenção

| Item | Detalhe |
|------|---------|
| Páginas SPA do Gupy | O React pode montar o conteúdo depois do `load`. Se o botão não aparecer, adicionar um `MutationObserver` ou retry com delay. |
| `description` vazia | A API já trata isso para URLs Gupy (raspa via `__NEXT_DATA__`). Não é necessário extrair texto na extensão. |
| Tracker desligado | O erro é capturado e exibido no botão. Nenhum crash silencioso. |
| `resume_file` | A API já compila o PDF adaptado. A extensão só repassa o nome do arquivo retornado. |
| Firefox | Manifest V3 compatível com Firefox 109+. Funciona sem alterações. |
