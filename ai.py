from openai import OpenAI
import os
import json
import yaml
import requests
import subprocess
from bs4 import BeautifulSoup
from pathlib import Path

RESUME_DIR = Path(__file__).parent / "resume"
BASE_RESUME = RESUME_DIR / "resume.tex"
CANDIDATE_YAML = Path(__file__).parent / "candidate.yaml"


def _client():
    key = os.getenv("DEEPSEEK_API_KEY")
    if not key:
        raise ValueError("DEEPSEEK_API_KEY não encontrada. Verifique o arquivo .env.")
    return OpenAI(api_key=key, base_url="https://api.deepseek.com")


def _read_resume() -> str:
    if BASE_RESUME.exists():
        return BASE_RESUME.read_text()
    tex_files = list(RESUME_DIR.glob("*.tex"))
    if not tex_files:
        raise FileNotFoundError("Coloque seu currículo em resume/resume.tex")
    return tex_files[0].read_text()


def _fetch_page(url: str) -> str | None:
    try:
        headers = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36"}
        resp = requests.get(url, headers=headers, timeout=15)
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, "html.parser")
        for tag in soup(["script", "style", "nav", "footer", "header"]):
            tag.decompose()
        return soup.get_text(separator="\n", strip=True)[:12000]
    except Exception:
        return None


def _cleanup_old():
    for pattern in ("resume_*.tex", "resume_*.pdf"):
        for f in RESUME_DIR.glob(pattern):
            f.unlink()


def _compile_pdf(tex_path: Path) -> Path | None:
    try:
        subprocess.run(
            ["pdflatex", "-interaction=nonstopmode", "-output-directory", str(RESUME_DIR), str(tex_path)],
            capture_output=True, cwd=str(RESUME_DIR), timeout=60,
        )
        pdf = tex_path.with_suffix(".pdf")
        if pdf.exists():
            for ext in (".aux", ".log", ".out"):
                tex_path.with_suffix(ext).unlink(missing_ok=True)
            return pdf
        return None
    except Exception:
        return None


def compile_latex(latex: str) -> bytes | None:
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        tex = tmp / "resume.tex"
        tex.write_text(latex)
        try:
            subprocess.run(
                ["pdflatex", "-interaction=nonstopmode", str(tex)],
                capture_output=True, cwd=str(tmp), timeout=60,
            )
            pdf = tex.with_suffix(".pdf")
            if pdf.exists():
                return pdf.read_bytes()
        except Exception:
            pass
    return None


def resume_from_pdf(pdf_bytes: bytes) -> str:
    try:
        from pypdf import PdfReader
        import io
        reader = PdfReader(io.BytesIO(pdf_bytes))
        text = "\n".join(page.extract_text() or "" for page in reader.pages).strip()
    except Exception as e:
        raise ValueError(f"Não foi possível extrair texto do PDF: {e}")

    if not text:
        raise ValueError("O PDF não contém texto extraível. Use um PDF gerado digitalmente, não escaneado.")

    client = _client()
    template = BASE_RESUME.read_text() if BASE_RESUME.exists() else ""
    style_section = (
        f"\n\nUse exatamente estes pacotes e formatação LaTeX como referência de estilo:\n{template}"
        if template else ""
    )

    prompt = f"""Você recebeu o texto extraído de um currículo em PDF. Converta-o para LaTeX preservando TODAS as informações (nome, contato, experiências, habilidades, educação, etc.).{style_section}

TEXTO DO CURRÍCULO:
{text}

Responda SOMENTE com o código LaTeX completo e válido. Sem explicações, sem blocos markdown. Comece diretamente com \\documentclass."""

    response = client.chat.completions.create(
        model="deepseek-chat",
        max_tokens=8192,
        messages=[{"role": "user", "content": prompt}],
    )

    content = response.choices[0].message.content.strip()
    if content.startswith("```"):
        lines = content.split("\n")
        content = "\n".join(l for l in lines if not l.strip().startswith("```")).strip()
    return content


def balance() -> dict | None:
    key = os.getenv("DEEPSEEK_API_KEY")
    if not key:
        return None
    try:
        resp = requests.get(
            "https://api.deepseek.com/user/balance",
            headers={"Authorization": f"Bearer {key}"},
            timeout=8,
        )
        resp.raise_for_status()
        return resp.json()
    except Exception:
        return None


# ---------------------------------------------------------------------------
# Bootstrap: candidate.yaml generation from resume.tex
# ---------------------------------------------------------------------------

def bootstrap_candidate_yaml() -> str:
    """Generate candidate.yaml from resume.tex. Returns the YAML string."""
    client = _client()
    resume_content = _read_resume()

    prompt = f"""Você recebeu um currículo em formato LaTeX. Extraia todas as informações e converta para YAML estruturado com IDs estáveis para cada item.

CURRÍCULO (LaTeX):
{resume_content}

Responda SOMENTE com YAML válido, sem blocos markdown, no seguinte formato exato:

experience:
  - id: exp-1
    company: "Nome da Empresa"
    role: "Cargo"
    period: "2022–2024"
    bullets:
      - id: b-1-1
        text: "Descrição exata do bullet point"
      - id: b-1-2
        text: "Outro bullet point"

skills:
  languages: [Python, JavaScript, SQL]
  tools: [Docker, Git, React]

education:
  - id: edu-1
    degree: "Nome do curso"
    institution: "Nome da instituição"
    year: 2022

Regras:
- IDs de experiência: exp-1, exp-2, ... (ordem cronológica inversa)
- IDs de bullet: b-{{exp_num}}-{{bullet_num}} (ex: b-1-1, b-1-2, b-2-1)
- IDs de educação: edu-1, edu-2, ...
- Copie o texto dos bullets EXATAMENTE como está no currículo, sem reformular
- Preserve toda a informação, incluindo métricas e tecnologias mencionadas"""

    response = client.chat.completions.create(
        model="deepseek-chat",
        max_tokens=4096,
        messages=[{"role": "user", "content": prompt}],
    )

    content = response.choices[0].message.content.strip()
    if content.startswith("```"):
        lines = content.split("\n")
        content = "\n".join(l for l in lines if not l.strip().startswith("```")).strip()

    # Validate it parses as YAML
    yaml.safe_load(content)
    return content


# ---------------------------------------------------------------------------
# Pipeline helpers
# ---------------------------------------------------------------------------

def _load_candidate() -> dict:
    if not CANDIDATE_YAML.exists():
        raise FileNotFoundError(
            "candidate.yaml não encontrado. Execute: python cli.py bootstrap"
        )
    with open(CANDIDATE_YAML) as f:
        data = yaml.safe_load(f)
    if not data:
        raise ValueError("candidate.yaml está vazio ou inválido.")
    return data


def _all_bullet_ids(candidate: dict) -> set[str]:
    ids = set()
    for exp in candidate.get("experience", []):
        ids.add(exp["id"])
        for b in exp.get("bullets", []):
            ids.add(b["id"])
    for edu in candidate.get("education", []):
        ids.add(edu["id"])
    return ids


def _resolve_bullets(selection: dict, candidate: dict) -> list[str]:
    """Return original bullet texts for all selected bullets (for verification)."""
    bullet_map: dict[str, str] = {}
    for exp in candidate.get("experience", []):
        for b in exp.get("bullets", []):
            bullet_map[b["id"]] = b["text"]

    texts = []
    for exp_sel in selection.get("experience", []):
        for bid in exp_sel.get("bullets", []):
            if bid in bullet_map:
                texts.append(bullet_map[bid])
    return texts


def analyze_step1(description: str, client) -> dict:
    """Extract ATS keywords from job description."""
    prompt = f"""Analise a descrição da vaga abaixo e extraia os termos técnicos que um sistema ATS vai procurar.

DESCRIÇÃO DA VAGA:
{description}

Responda SOMENTE com JSON válido neste formato:
{{
  "required": ["termo1", "termo2"],
  "nice_to_have": ["termo3"],
  "role_keywords": ["backend", "software engineer"]
}}"""

    response = client.chat.completions.create(
        model="deepseek-chat",
        max_tokens=1024,
        messages=[{"role": "user", "content": prompt}],
        response_format={"type": "json_object"},
    )
    raw = response.choices[0].message.content.strip()
    result = json.loads(raw)
    result["_tokens"] = {
        "prompt": response.usage.prompt_tokens,
        "completion": response.usage.completion_tokens,
    }
    return result


def analyze_step2(keywords: dict, candidate: dict, client) -> dict:
    """Select and order candidate IDs relevant to the job. No new text generated."""
    candidate_yaml_str = yaml.dump(candidate, allow_unicode=True, default_flow_style=False)
    keywords_clean = {k: v for k, v in keywords.items() if not k.startswith("_")}

    prompt = f"""Você tem os keywords extraídos de uma vaga e o perfil completo de um candidato em YAML.

KEYWORDS DA VAGA:
{json.dumps(keywords_clean, ensure_ascii=False, indent=2)}

PERFIL DO CANDIDATO (candidate.yaml):
{candidate_yaml_str}

Selecione os itens mais relevantes para a vaga e retorne SOMENTE os IDs existentes no YAML, ordenados por relevância (mais relevante primeiro).

Responda SOMENTE com JSON válido neste formato:
{{
  "experience": [
    {{"id": "exp-1", "bullets": ["b-1-2", "b-1-1"]}}
  ],
  "skills_highlight": ["Python", "Docker"],
  "education": ["edu-1"]
}}

REGRA: use APENAS IDs que existem no YAML acima. Não invente IDs."""

    response = client.chat.completions.create(
        model="deepseek-chat",
        max_tokens=1024,
        messages=[{"role": "user", "content": prompt}],
        response_format={"type": "json_object"},
    )
    raw = response.choices[0].message.content.strip()
    selection = json.loads(raw)

    # Structural validation: drop any ID the model invented
    valid_ids = _all_bullet_ids(candidate)
    for exp_sel in selection.get("experience", []):
        exp_sel["bullets"] = [b for b in exp_sel.get("bullets", []) if b in valid_ids]
    selection["experience"] = [
        e for e in selection.get("experience", [])
        if e["id"] in valid_ids
    ]
    selection["education"] = [
        eid for eid in selection.get("education", []) if eid in valid_ids
    ]

    selection["_tokens"] = {
        "prompt": response.usage.prompt_tokens,
        "completion": response.usage.completion_tokens,
    }
    return selection


def render_step3(selection: dict, candidate: dict, keywords: dict, template: str, client) -> str:
    """Render the adapted LaTeX resume from selected IDs."""
    # Build selected content from YAML (Python resolves IDs, not the model)
    exp_map = {e["id"]: e for e in candidate.get("experience", [])}
    bullet_map = {
        b["id"]: b["text"]
        for e in candidate.get("experience", [])
        for b in e.get("bullets", [])
    }
    edu_map = {e["id"]: e for e in candidate.get("education", [])}
    skills = candidate.get("skills", {})

    selected_content_parts = []

    for exp_sel in selection.get("experience", []):
        exp = exp_map.get(exp_sel["id"])
        if not exp:
            continue
        bullets = [bullet_map[bid] for bid in exp_sel.get("bullets", []) if bid in bullet_map]
        selected_content_parts.append(
            f"Experiência: {exp['role']} em {exp['company']} ({exp.get('period', '')})\n"
            + "\n".join(f"  - {b}" for b in bullets)
        )

    highlight_skills = selection.get("skills_highlight", [])
    all_skills = skills.get("languages", []) + skills.get("tools", [])
    selected_content_parts.append(
        f"Skills destacadas: {', '.join(highlight_skills)}\n"
        f"Skills completas: {', '.join(all_skills)}"
    )

    for eid in selection.get("education", []):
        edu = edu_map.get(eid)
        if edu:
            selected_content_parts.append(
                f"Educação: {edu['degree']} — {edu['institution']} ({edu.get('year', '')})"
            )

    selected_content = "\n\n".join(selected_content_parts)
    keywords_clean = {k: v for k, v in keywords.items() if not k.startswith("_")}

    prompt = f"""Você tem o template LaTeX do currículo, o conteúdo selecionado e os keywords da vaga.

TEMPLATE LATEX (use como referência de estilo e estrutura):
{template}

CONTEÚDO SELECIONADO (texto original do candidato):
{selected_content}

KEYWORDS DA VAGA (use para guiar vocabulário):
{json.dumps(keywords_clean, ensure_ascii=False, indent=2)}

Gere o LaTeX completo do currículo adaptado. Você pode reformular bullets usando vocabulário da vaga, mas APENAS se o significado for equivalente ao original. Nunca adicione tecnologias, projetos ou habilidades que não estejam no conteúdo selecionado acima.

Responda SOMENTE com o código LaTeX completo e válido. Sem explicações, sem blocos markdown. Comece diretamente com \\documentclass."""

    response = client.chat.completions.create(
        model="deepseek-chat",
        max_tokens=8192,
        messages=[{"role": "user", "content": prompt}],
    )

    content = response.choices[0].message.content.strip()
    if content.startswith("```"):
        lines = content.split("\n")
        content = "\n".join(l for l in lines if not l.strip().startswith("```")).strip()

    content_with_tokens = content
    # Store token info in a side-channel attribute (we return just the string)
    render_step3._last_tokens = {
        "prompt": response.usage.prompt_tokens,
        "completion": response.usage.completion_tokens,
    }
    return content_with_tokens


def verify_step4(original_bullets: list[str], rendered_latex: str, client) -> list[str]:
    """Check if rendered LaTeX introduced claims not in original bullets. Returns list of issues."""
    if not original_bullets:
        return []

    originals_formatted = "\n".join(f"- {b}" for b in original_bullets)

    prompt = f"""Compare os bullets originais do candidato com o LaTeX gerado.

BULLETS ORIGINAIS (fonte de verdade):
{originals_formatted}

LATEX GERADO:
{rendered_latex}

Liste qualquer afirmação, tecnologia, habilidade ou experiência presente no LaTeX que NÃO está nos bullets originais acima.
Se não há nenhuma, responda exatamente: OK"""

    response = client.chat.completions.create(
        model="deepseek-chat",
        max_tokens=1024,
        messages=[{"role": "user", "content": prompt}],
    )

    result = response.choices[0].message.content.strip()
    verify_step4._last_tokens = {
        "prompt": response.usage.prompt_tokens,
        "completion": response.usage.completion_tokens,
    }
    if result.strip() == "OK":
        return []
    return [result]


# ---------------------------------------------------------------------------
# Public interface
# ---------------------------------------------------------------------------

def analyze(description: str, company_url: str | None = None, recruiter_name: str | None = None, company_about: str | None = None) -> dict:
    client = _client()

    if not description.strip() and company_url:
        fetched = _fetch_page(company_url)
        if not fetched:
            raise ValueError("Não foi possível ler a URL da vaga. Cole a descrição manualmente.")
        description = fetched

    if company_about and company_about.startswith("http"):
        company_content = _fetch_page(company_about)
    elif company_about:
        company_content = company_about
    else:
        company_content = None

    # --- Resume pipeline ---
    candidate = _load_candidate()
    template = _read_resume()

    print("  [1/4] Extraindo keywords ATS...", flush=True)
    keywords = analyze_step1(description, client)

    print("  [2/4] Selecionando experiências relevantes...", flush=True)
    selection = analyze_step2(keywords, candidate, client)

    print("  [3/4] Renderizando LaTeX...", flush=True)
    rendered_latex = render_step3(selection, candidate, keywords, template, client)

    print("  [4/4] Verificando alucinações...", flush=True)
    original_bullets = _resolve_bullets(selection, candidate)
    issues = verify_step4(original_bullets, rendered_latex, client)
    hallucinations_reverted = bool(issues)

    # --- Recruiter message (single focused call) ---
    msg = ""
    msg_tokens_prompt = 0
    msg_tokens_completion = 0

    if os.getenv("DISABLE_RECRUITER_MESSAGE") != "true":
        parts = [f"DESCRIÇÃO DA VAGA:\n{description}"]
        if company_content:
            parts.append(f"SOBRE A EMPRESA:\n{company_content}")
        context = "\n\n".join(parts)
        greeting = f"Olá, {recruiter_name}!" if recruiter_name else "Olá!"
        company_context = (
            "O conteúdo do site da empresa está disponível acima. Use-o para entender o que a empresa "
            "constrói, seu produto principal e sua missão."
            if company_content else
            "Infira o que a empresa faz a partir da descrição da vaga."
        )

        msg_prompt = f"""Você tem a descrição da vaga{"e informações da empresa" if company_content else ""}.

{context}

Escreva uma mensagem de LinkedIn em português. Comece EXATAMENTE com '{greeting}'. Regras obrigatórias: (1) EMPRESA: {company_context} Mostre que entende o que a empresa faz com algo concreto do site ou da vaga. Nunca elogio genérico. (2) CANDIDATO: Só mencione uma experiência do currículo se houver uma conexão óbvia e direta com a vaga. Se a conexão for forçada ou vaga, omita completamente e expresse interesse genuíno sem citar experiências. NUNCA invente anos de experiência, tecnologias ou habilidades. (3) PERGUNTA: Termine com uma pergunta sobre cultura ou dia a dia na empresa, introduzida com uma frase respeitosa como 'caso não seja incômodo, você conseguiria me contar...'. (4) FORMATO: É PROIBIDO usar travessão (—). Use vírgula ou ponto. Tom casual, direto e respeitoso. (5) ESCRITA (stop-slop): SEM advérbios de ênfase (realmente, genuinamente, simplesmente); SEM jargão corporativo (game-changer, sinergias, ecossistema); SEM voz passiva; SEM fragmentação dramática; SEM agência falsa para objetos inanimados. Varie o ritmo.

Responda SOMENTE com o texto da mensagem, sem aspas, sem JSON."""

        msg_response = client.chat.completions.create(
            model="deepseek-chat",
            max_tokens=1024,
            messages=[{"role": "user", "content": msg_prompt}],
        )
        msg = msg_response.choices[0].message.content.strip()
        msg = msg.replace(" — ", ", ").replace(" – ", ", ").replace("—", ", ").replace("–", ", ")
        msg_tokens_prompt = msg_response.usage.prompt_tokens
        msg_tokens_completion = msg_response.usage.completion_tokens

    # Extract company and role from the job description (small focused call)
    meta_prompt = f"""Extraia o nome da empresa e o título do cargo desta descrição de vaga.

{description[:3000]}

Responda SOMENTE com JSON:
{{"company": "nome da empresa", "role": "título do cargo em inglês como aparece na vaga"}}"""

    meta_response = client.chat.completions.create(
        model="deepseek-chat",
        max_tokens=256,
        messages=[{"role": "user", "content": meta_prompt}],
        response_format={"type": "json_object"},
    )
    meta = json.loads(meta_response.choices[0].message.content.strip())

    # Save resume file
    resume_file = ""
    if rendered_latex:
        _cleanup_old()
        import re
        def clean(s):
            return re.sub(r'[<>:"/\\|?*]', "", s).strip()
        candidate_name = clean(os.getenv("CANDIDATE_NAME", "Candidato"))
        company = clean(meta.get("company", "empresa"))
        role = clean(meta.get("role", "cargo"))
        stem = f"{candidate_name} - {role} - {company}"
        tex_path = RESUME_DIR / f"{stem}.tex"
        tex_path.write_text(rendered_latex)
        resume_file = tex_path.name
        pdf = _compile_pdf(tex_path)
        if pdf:
            resume_file = pdf.name

    # Sum tokens across all calls
    def _t(d): return d.get("prompt", 0) + d.get("completion", 0)
    total_prompt = (
        keywords["_tokens"]["prompt"]
        + selection["_tokens"]["prompt"]
        + getattr(render_step3, "_last_tokens", {}).get("prompt", 0)
        + getattr(verify_step4, "_last_tokens", {}).get("prompt", 0)
        + msg_tokens_prompt
        + meta_response.usage.prompt_tokens
    )
    total_completion = (
        keywords["_tokens"]["completion"]
        + selection["_tokens"]["completion"]
        + getattr(render_step3, "_last_tokens", {}).get("completion", 0)
        + getattr(verify_step4, "_last_tokens", {}).get("completion", 0)
        + msg_tokens_completion
        + meta_response.usage.completion_tokens
    )

    return {
        "company":                meta.get("company", ""),
        "role":                   meta.get("role", ""),
        "recruiter_message":      msg,
        "resume_file":            resume_file,
        "hallucinations_reverted": hallucinations_reverted,
        "hallucination_issues":   issues,
        "tokens": {
            "prompt":     total_prompt,
            "completion": total_completion,
            "total":      total_prompt + total_completion,
        },
    }
