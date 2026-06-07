# Plano: Estrutura de contexto modular para o job-tracker

## Contexto

O projeto usa um único CLAUDE.md na raiz que carrega inteiro em toda sessão. A solução é modularizar o contexto usando a hierarquia do Claude Code, mas com a abordagem híbrida: arquivos de documentação reais (legíveis por humanos) referenciados via `@import` em CLAUDE.md mínimos por módulo. Assim a documentação serve tanto humanos quanto Claude, sem duplicação.

---

## Estrutura resultante

```
CLAUDE.md                          ← slim, @importa docs/architecture.md
docs/
  architecture.md                  ← visão geral do projeto (movida do root CLAUDE.md)
  static.md                        ← invariantes e comportamento do frontend
  extension.md                     ← arquitetura da extensão
  pipeline.md                      ← pipeline de IA (ai.py), etapas e invariantes
static/
  CLAUDE.md                        ← uma linha: @../docs/static.md
extension/
  CLAUDE.md                        ← uma linha: @../docs/extension.md
agents/
  context_structure_plan.md        ← este plano (referência histórica)
.claudeignore                      ← arquivos a ignorar
.claude/
  skills/update-docs/SKILL.md      ← skill /update-docs
  agents/explorer.md               ← subagent de exploração
```

---

## Conteúdo de cada arquivo

### `docs/architecture.md`
Mover do root `CLAUDE.md` atual:
- Descrição dos três layers (database.py, api.py, static/)
- Descrição do cli.py e ai.py
- Status values e regra do applied_at
- Ambiente (DEEPSEEK_API_KEY)

### `docs/static.md`
- Sem framework, sem bundler — tudo em `app.js`, funções globais, sem módulos ES
- **`esc()` obrigatório** em qualquer `innerHTML` com string do usuário (XSS)
- Três modais e seus IDs: `#modal-overlay`, `#add-modal-overlay`, `#resume-modal-overlay`
- Estado global: `jobs[]` (fonte de verdade), `currentJobId`, `draggedId`, `_analyzed`, `_blobUrls`
- Drag `salva → aplicada` auto-seta `applied_at` — o mesmo vale para o select de status no modal
- Blob URLs de PDF passam por `_trackBlob()` e são liberados via `_revokeBlobs()` ao fechar modal
- `renderStats()` sempre chamado junto com `renderCards()` dentro de `loadJobs()`

### `docs/extension.md`
- Dois arquivos: `popup.js` gerencia allowlist de sites (UI do popup); `content.js` é injetado nas páginas que casam
- Sites em `chrome.storage.local` chave `"sites"` como array de hostnames sem protocolo/path
- `content.js` é IIFE — não polui globals da página
- `TRACKER` hardcoded como `http://localhost:8001` em `content.js`
- Painel sobrevive SPA via `MutationObserver` em `document.body` (só `childList`)
- `company_about` é fornecido pelo usuário (URL ou texto livre), não scraped
- `extractPageText()` prefere `<main>`, trunca em 12000 chars

### `docs/pipeline.md`
- Pipeline em 4 etapas: `analyze_step1` (keywords ATS) → `analyze_step2` (seleção de IDs) → `render_step3` (LaTeX) → `verify_step4` (anti-alucinação)
- `candidate.yaml` é a fonte de verdade — o modelo nunca gera fatos, só referencia IDs existentes
- IDs inválidos são descartados estruturalmente em `analyze_step2` (não por instrução de prompt)
- `verify_step4` reverte o LaTeX para o original se detectar alucinações; `hallucinations_reverted` no retorno indica isso
- Tokens são somados das 6 chamadas e retornados em `result["tokens"]`
- `CANDIDATE_NAME` via env var define o nome no filename do PDF gerado

### `CLAUDE.md` (root — versão slim)
```markdown
## Comandos
make install / make serve / make add
python run.py install|serve|add

## Status
salva → aplicada → em_processo → oferta | arquivada
Drag salva→aplicada seta applied_at automaticamente.

## Env
DEEPSEEK_API_KEY no .env — só necessário para cli.py add.

@docs/architecture.md
```

### `static/CLAUDE.md`
```markdown
@../docs/static.md
```

### `extension/CLAUDE.md`
```markdown
@../docs/extension.md
```

### `.claudeignore`
```
__pycache__/
*.pyc
jobs.db
.env
resume/*.pdf
resume/*.aux
resume/*.log
resume/*.out
```

### `.claude/skills/update-docs/SKILL.md`
```markdown
---
name: update-docs
description: Atualiza docs/ do módulo afetado por mudanças recentes
disable-model-invocation: true
---

Verifique os arquivos modificados com `git diff HEAD --name-only`.

Para cada módulo com mudanças (static/, extension/, ai.py/cli.py, api.py):
1. Leia o código atual
2. Atualize o arquivo correspondente em docs/ para refletir invariantes e comportamentos não-óbvios
3. Documente apenas o WHY e armadilhas — nunca descreva o que o código faz linha a linha
4. Não toque docs de módulos sem mudanças

Mapeamento: static/ → docs/static.md | extension/ → docs/extension.md | ai.py,cli.py → docs/pipeline.md | api.py,database.py → docs/architecture.md
```

### `.claude/agents/explorer.md`
```markdown
---
name: explorer
description: Explora o codebase para responder perguntas de navegação sem poluir o contexto principal
tools: Read, Grep, Glob, Bash
---

Agente read-only. Dado uma pergunta sobre o codebase, localize os arquivos e símbolos relevantes,
leia o necessário e retorne um resumo conciso: arquivos envolvidos, funções-chave e o que cada uma faz.
Não faça edições.
```

---

## Ordem de execução

0. Salvar este plano em `agents/context_structure_plan.md` ✓
1. Criar `docs/` com os quatro arquivos de documentação
2. Criar `static/CLAUDE.md` e `extension/CLAUDE.md` (uma linha cada)
3. Atualizar `CLAUDE.md` root (slim + @import)
4. Criar `.claudeignore`
5. Criar `.claude/skills/update-docs/SKILL.md`
6. Criar `.claude/agents/explorer.md`

---

## Verificação

- Nova sessão, editar algo em `static/app.js` → confirmar que `docs/static.md` carregou via `static/CLAUDE.md`
- Rodar `/update-docs` após edição em `ai.py` → confirmar que só `docs/pipeline.md` é atualizado
- Pedir ao explorer agent para encontrar onde `applied_at` é setado → contexto principal não acumula leituras
