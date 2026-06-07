# Browser Extension

- Dois arquivos: `popup.js` gerencia allowlist de sites (UI do popup); `content.js` é injetado nas páginas que casam
- Sites em `chrome.storage.local` chave `"sites"` como array de hostnames sem protocolo/path
- `content.js` é IIFE — não polui globals da página
- `TRACKER` hardcoded como `http://localhost:8000` em `content.js`
- Painel sobrevive SPA e mudanças de configuração via:
  - `MutationObserver` em `document.body` (reinjeta se o painel sumir em SPAs)
  - `chrome.storage.onChanged` (reage imediatamente à inclusão/remoção do site na allowlist)
- `company_about` é fornecido pelo usuário (URL ou texto livre), não scraped
- `extractPageText()` prefere `<main>`, trunca em 12000 chars
