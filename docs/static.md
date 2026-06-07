# Static Frontend

- Sem framework, sem bundler — tudo em `app.js`, funções globais, sem módulos ES
- **`esc()` obrigatório** em qualquer `innerHTML` com string do usuário (XSS)
- Três modais e seus IDs: `#modal-overlay`, `#add-modal-overlay`, `#resume-modal-overlay`
- Estado global: `jobs[]` (fonte de verdade), `currentJobId`, `draggedId`, `_analyzed`, `_blobUrls`
- Drag `salva → aplicada` auto-seta `applied_at` — o mesmo vale para o select de status no modal
- Blob URLs de PDF passam por `_trackBlob()` e são liberados via `_revokeBlobs()` ao fechar modal
- `renderStats()` sempre chamado junto com `renderCards()` dentro de `loadJobs()`
