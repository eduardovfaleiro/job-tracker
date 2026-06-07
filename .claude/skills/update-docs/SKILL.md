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
