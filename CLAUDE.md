## Comandos
```bash
make install   # install dependencies (pip3 --break-system-packages)
make serve     # start FastAPI server at http://localhost:8001
make add       # analyze a job posting via DeepSeek AI (reads stdin)
```

## Status
`salva` → `aplicada` → `em_processo` → `oferta` | `arquivada`
Drag `salva` → `aplicada` seta `applied_at` automaticamente.

## Env
`DEEPSEEK_API_KEY` no `.env` — só necessário para `cli.py add`.

@docs/architecture.md
