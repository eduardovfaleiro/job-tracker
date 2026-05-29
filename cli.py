#!/usr/bin/env python3
from openai import OpenAI
import database
import json
import sys
import os
import subprocess
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

RESUME_DIR = Path(__file__).parent / "resume"
BASE_RESUME = RESUME_DIR / "resume.tex"

def get_client():
    key = os.getenv("DEEPSEEK_API_KEY")
    if not key:
        print("❌ DEEPSEEK_API_KEY não encontrada. Crie um arquivo .env com a chave.")
        sys.exit(1)
    return OpenAI(api_key=key, base_url="https://api.deepseek.com")

def read_resume():
    if not BASE_RESUME.exists():
        tex_files = list(RESUME_DIR.glob("*.tex"))
        if not tex_files:
            print("❌ Nenhum arquivo .tex encontrado em resume/")
            print("   Coloque seu currículo em: resume/resume.tex")
            sys.exit(1)
        return tex_files[0].read_text()
    return BASE_RESUME.read_text()

def copy_to_clipboard(text):
    try:
        subprocess.run(["xclip", "-selection", "clipboard"],
                       input=text.encode(), capture_output=True, check=True)
        return True
    except Exception:
        try:
            subprocess.run(["xsel", "--clipboard", "--input"],
                           input=text.encode(), capture_output=True, check=True)
            return True
        except Exception:
            return False

def cmd_add():
    print("📋 Cole a descrição da vaga (Ctrl+D para finalizar):\n")
    try:
        description = sys.stdin.read().strip()
    except KeyboardInterrupt:
        print("\nCancelado.")
        return

    if not description:
        print("❌ Descrição vazia.")
        return

    print("\n🔍 Analisando vaga com DeepSeek...\n")
    client = get_client()
    resume_content = read_resume()

    prompt = f"""Analise esta descrição de vaga e este currículo LaTeX.

DESCRIÇÃO DA VAGA:
{description}

CURRÍCULO (LaTeX):
{resume_content}

Responda SOMENTE com JSON válido, sem texto antes ou depois, neste formato exato:
{{
  "company": "nome da empresa",
  "role": "título do cargo em inglês como aparece na vaga",
  "resume_suggestions": ["sugestão concreta 1", "sugestão concreta 2", "sugestão concreta 3"],
  "resume_modified": "conteúdo LaTeX completo adaptado para esta vaga",
  "recruiter_message": "mensagem curta em português para o recrutador no LinkedIn (máx 280 chars), natural e direta"
}}

Para resume_modified: adapte sutilmente o LaTeX original priorizando as experiências e skills mais relevantes para esta vaga. Não invente nada — apenas reorganize prioridades e ajuste descrições existentes."""

    response = client.chat.completions.create(
        model="deepseek-chat",
        max_tokens=8192,
        messages=[{"role": "user", "content": prompt}],
        response_format={"type": "json_object"},
    )

    raw = response.choices[0].message.content.strip()

    try:
        start = raw.find('{')
        end = raw.rfind('}') + 1
        data = json.loads(raw[start:end])
    except Exception:
        print("❌ Erro ao processar resposta do DeepSeek.")
        print(raw[:500])
        return

    # Save modified resume
    resume_filename = ""
    if data.get("resume_modified"):
        safe = lambda s: s.lower().replace(" ", "_")[:18]
        resume_filename = f"resume_{safe(data['company'])}_{safe(data['role'])}.tex"
        (RESUME_DIR / resume_filename).write_text(data["resume_modified"])

    # Save to DB
    database.init_db()
    with database.get_conn() as conn:
        cursor = conn.execute(
            """INSERT INTO jobs (company, role, description, recruiter_message, resume_file)
               VALUES (?, ?, ?, ?, ?)""",
            [data["company"], data["role"], description,
             data.get("recruiter_message", ""), resume_filename]
        )
        job_id = cursor.lastrowid
        conn.commit()

    print(f"✅  {data['company']} — {data['role']}")

    suggestions = data.get("resume_suggestions", [])
    if suggestions:
        print("\n✏️  Sugestões para o currículo:")
        for s in suggestions:
            print(f"   → {s}")

    if resume_filename:
        print(f"\n   Currículo adaptado: resume/{resume_filename}")

    msg = data.get("recruiter_message", "")
    if msg:
        line = "─" * 52
        print(f"\n💬 Mensagem para recrutador:")
        print(f"   {line}")
        print(f"   {msg}")
        print(f"   {line}")
        if copy_to_clipboard(msg):
            print("   (copiada para o clipboard ✓)")

    print(f"\n🆔 Vaga salva com ID: {job_id}  →  http://localhost:8000")

def cmd_serve():
    print("🌐 Abrindo o tracker em http://localhost:8000 ...")
    os.system("uvicorn api:app --reload --host 0.0.0.0 --port 8000")

def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "help"
    commands = {"add": cmd_add, "serve": cmd_serve}
    if cmd in commands:
        commands[cmd]()
    else:
        print("Uso:")
        print("  python cli.py add    — analisar nova vaga (cole a descrição)")
        print("  python cli.py serve  — abrir o tracker no browser")

if __name__ == "__main__":
    main()
