from openai import OpenAI
import os
import json
import requests
import subprocess
from bs4 import BeautifulSoup
from pathlib import Path

RESUME_DIR = Path(__file__).parent / "resume"
BASE_RESUME = RESUME_DIR / "resume.tex"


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


def _html_to_text(html: str) -> str:
    return BeautifulSoup(html or "", "html.parser").get_text(separator="\n", strip=True)


def _fetch_gupy(url: str) -> dict | None:
    """Extract structured job + company data from a Gupy page via __NEXT_DATA__."""
    try:
        headers = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36"}
        resp = requests.get(url, headers=headers, timeout=15)
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, "html.parser")
        tag = soup.find("script", id="__NEXT_DATA__")
        if not tag:
            return None
        job = json.loads(tag.string)["props"]["pageProps"]["job"]
        cp  = job.get("careerPage", {})

        parts = []
        if job.get("description"):
            parts.append("DESCRIÇÃO:\n" + _html_to_text(job["description"]))
        if job.get("responsibilities"):
            parts.append("RESPONSABILIDADES:\n" + _html_to_text(job["responsibilities"]))
        if job.get("prerequisites"):
            parts.append("PRÉ-REQUISITOS:\n" + _html_to_text(job["prerequisites"]))

        company_parts = []
        if cp.get("companyDescriptionTitle"):
            company_parts.append(cp["companyDescriptionTitle"])
        if cp.get("about"):
            company_parts.append(_html_to_text(cp["about"]))

        return {
            "job_title":    job.get("name", ""),
            "company_name": cp.get("name", ""),
            "job_text":     "\n\n".join(parts),
            "company_text": "\n".join(company_parts)[:4000],
        }
    except Exception:
        return None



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


def analyze(description: str, company_url: str | None = None, recruiter_name: str | None = None) -> dict:
    client = _client()
    resume_content = _read_resume()

    # Gupy is a SPA — use dedicated scraper. Everything else: generic fetch.
    structured = None
    if company_url and ".gupy.io" in company_url:
        structured = _fetch_gupy(company_url)

    if structured:
        context = f"VAGA: {structured['job_title']}\nEMPRESA: {structured['company_name']}\n\n{structured['job_text']}"
        if structured["company_text"]:
            context += f"\n\nSOBRE A EMPRESA:\n{structured['company_text']}"
        company_content = structured["company_text"] or structured["job_text"]
    else:
        company_content = _fetch_page(company_url) if company_url else None
        parts = [f"DESCRIÇÃO DA VAGA:\n{description}"]
        if company_content:
            parts.append(f"SITE DA EMPRESA ({company_url}):\n{company_content}")
        context = "\n\n".join(parts)

    greeting = f"Olá, {recruiter_name}!" if recruiter_name else "Olá!"

    company_context = (
        "O conteúdo do site da empresa está disponível acima. Use-o para entender o que a empresa "
        "constrói, seu produto principal e sua missão."
        if company_content else
        "Infira o que a empresa faz a partir da descrição da vaga."
    )

    prompt = f"""Você tem acesso a três fontes: a descrição da vaga, o currículo do candidato e {"o site da empresa" if company_content else "informações da vaga"}.

{context}

CURRÍCULO (LaTeX):
{resume_content}

Responda SOMENTE com JSON válido, sem texto antes ou depois, neste formato exato:
{{
  "company": "nome da empresa",
  "role": "título do cargo em inglês como aparece na vaga",
  "resume_modified": "conteúdo LaTeX completo adaptado para esta vaga",
  "recruiter_message": "Escreva uma mensagem de LinkedIn em português. Comece EXATAMENTE com '{greeting}'. Regras obrigatórias: (1) EMPRESA: {company_context} Mostre que entende o que a empresa faz com algo concreto do site ou da vaga. Nunca elogio genérico. (2) CANDIDATO: Só mencione uma experiência do currículo se houver uma conexão óbvia e direta com a vaga, que qualquer pessoa leria e concordaria que faz sentido. Se a conexão for forçada ou vaga, omita completamente e expresse interesse genuíno sem citar experiências. NUNCA invente anos de experiência, tecnologias ou habilidades que não estejam escritas literalmente no currículo. (3) PERGUNTA: Termine com uma pergunta sobre cultura ou dia a dia na empresa. A pergunta deve ser introduzida com uma frase respeitosa como 'caso não seja incômodo, você conseguiria me contar...' ou variação natural dessa ideia, deixando claro que entende que a pessoa pode não ter disponibilidade para responder. (4) FORMATO: É PROIBIDO usar travessão (—) em qualquer parte da mensagem. Use vírgula ou ponto no lugar. Tom casual, direto e respeitoso. (5) ESCRITA (stop-slop): Escreva como um humano, não como IA. Regras: SEM aberturas de anúncio ('a verdade é', 'vou ser honesto', 'aqui está o que'); SEM advérbios de ênfase (realmente, genuinamente, literalmente, simplesmente, profundamente, verdadeiramente); SEM jargão corporativo (navegar desafios, game-changer, mergulhar, sinergias, ecossistema, paisagem de mercado); SEM contraste negativo ('não é X, é Y' / 'não porque X, mas Y', diga Y diretamente); SEM listas de três itens, use um ou dois; SEM voz passiva, nomeie quem faz a ação; SEM frases que soam como citação motivacional; SEM fragmentação dramática (frases completas); SEM extremos preguiçosos (todo, sempre, nunca, ninguém); SEM meta-comentários ('deixa eu explicar', 'como você já sabe'); SEM agência falsa para objetos inanimados (projetos não 'ganham vida', oportunidades não 'surgem', dados não 'dizem'); Varie o ritmo, misture frases curtas e longas. O teste final: um colega humano leria e não diria 'isso foi escrito por IA'."
}}

Para resume_modified: adapte sutilmente o LaTeX original priorizando as experiências e skills mais relevantes para esta vaga. REGRA ABSOLUTA: não adicione nenhuma tecnologia, ferramenta, habilidade, projeto ou experiência que não esteja explicitamente presente no currículo original. Apenas reorganize prioridades e ajuste descrições de itens já existentes."""

    response = client.chat.completions.create(
        model="deepseek-chat",
        max_tokens=8192,
        messages=[{"role": "user", "content": prompt}],
        response_format={"type": "json_object"},
    )

    raw = response.choices[0].message.content.strip()
    data = json.loads(raw[raw.find('{'):raw.rfind('}') + 1])

    # strip em dashes and en dashes regardless of what the model outputs
    msg = data.get("recruiter_message", "")
    msg = msg.replace(" — ", ", ").replace(" – ", ", ").replace("—", ", ").replace("–", ", ")
    data["recruiter_message"] = msg

    resume_file = ""
    if data.get("resume_modified"):
        _cleanup_old()
        import re
        def clean(s):
            return re.sub(r'[<>:"/\\|?*]', "", s).strip()
        candidate = clean(os.getenv("CANDIDATE_NAME", "Candidato"))
        company   = clean(data["company"])
        role      = clean(data["role"])
        stem      = f"{candidate} - {role} - {company}"
        tex_path  = RESUME_DIR / f"{stem}.tex"
        tex_path.write_text(data["resume_modified"])
        resume_file = tex_path.name
        pdf = _compile_pdf(tex_path)
        if pdf:
            resume_file = pdf.name

    usage = response.usage
    return {
        "company":           data.get("company", ""),
        "role":              data.get("role", ""),
        "recruiter_message": data.get("recruiter_message", ""),
        "resume_file":       resume_file,
        "tokens": {
            "prompt":     usage.prompt_tokens,
            "completion": usage.completion_tokens,
            "total":      usage.total_tokens,
        },
    }
