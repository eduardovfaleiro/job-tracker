# AI Pipeline

- Pipeline em 4 etapas: `analyze_step1` (keywords ATS) → `analyze_step2` (seleção de IDs) → `render_step3` (LaTeX) → `verify_step4` (anti-alucinação)
- `candidate.yaml` é a fonte de verdade — o modelo nunca gera fatos, só referencia IDs existentes
- IDs inválidos são descartados estruturalmente em `analyze_step2` (não por instrução de prompt)
- `verify_step4` reverte o LaTeX para o original se detectar alucinações; `hallucinations_reverted` no retorno indica isso
- Tokens são somados das 6 chamadas e retornados em `result["tokens"]`
- `CANDIDATE_NAME` via env var define o nome no filename do PDF gerado
