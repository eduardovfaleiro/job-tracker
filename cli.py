#!/usr/bin/env python3
import sys
import os
import subprocess
from dotenv import load_dotenv
import database
import ai

load_dotenv()

def _copy_clipboard(text):
    for cmd in (["xclip", "-selection", "clipboard"], ["xsel", "--clipboard", "--input"]):
        try:
            subprocess.run(cmd, input=text.encode(), capture_output=True, check=True)
            return True
        except Exception:
            continue
    return False

def cmd_add():
    print("📋 Cole a descrição da vaga (Ctrl+D para finalizar):\n")
    try:
        description = sys.stdin.read().strip()
    except (KeyboardInterrupt, EOFError):
        print("\nCancelado.")
        return

    if not description:
        print("❌ Descrição vazia.")
        return

    print("\n🔗 URL do site da empresa (Enter para pular):")
    try:
        company_url = input("   → ").strip() or None
    except (KeyboardInterrupt, EOFError):
        company_url = None

    print("\n🔍 Analisando vaga com DeepSeek...\n")
    try:
        data = ai.analyze(description, company_url)
    except Exception as e:
        print(f"❌ {e}")
        return

    database.init_db()
    with database.get_conn() as conn:
        cursor = conn.execute(
            """INSERT INTO jobs (company, role, description, recruiter_message, resume_file)
               VALUES (?, ?, ?, ?, ?)""",
            [data["company"], data["role"], description,
             data["recruiter_message"], data["resume_file"]],
        )
        job_id = cursor.lastrowid
        conn.commit()

    print(f"✅  {data['company']} — {data['role']}")

    if data.get("hallucinations_reverted"):
        print("\n⚠️  Alucinações detectadas e revertidas para o texto original do YAML:")
        for issue in data.get("hallucination_issues", []):
            print(f"   → {issue}")

    if data["resume_file"]:
        print(f"\n   Currículo: resume/{data['resume_file']}")

    msg = data["recruiter_message"]
    if msg:
        line = "─" * 52
        print(f"\n💬 Mensagem para recrutador:\n   {line}\n   {msg}\n   {line}")
        if _copy_clipboard(msg):
            print("   (copiada para o clipboard ✓)")

    print(f"\n🆔 Vaga salva com ID: {job_id}  →  http://localhost:8000")

def cmd_bootstrap():
    from pathlib import Path
    candidate_yaml = Path(__file__).parent / "candidate.yaml"

    if candidate_yaml.exists():
        print("⚠️  candidate.yaml já existe. Sobrescrever? (s/N): ", end="")
        try:
            resp = input().strip().lower()
        except (KeyboardInterrupt, EOFError):
            print("\nCancelado.")
            return
        if resp != "s":
            print("Cancelado.")
            return

    print("🔄 Gerando candidate.yaml a partir do resume.tex...\n")
    try:
        yaml_content = ai.bootstrap_candidate_yaml()
    except Exception as e:
        print(f"❌ {e}")
        return

    candidate_yaml.write_text(yaml_content)
    print(f"✅  candidate.yaml gerado em {candidate_yaml}")
    print("\n   Revise e ajuste o arquivo antes de rodar 'python cli.py add'.")

def cmd_serve():
    print("🌐 Abrindo o tracker em http://localhost:8000 ...")
    os.system("uvicorn api:app --reload --host 0.0.0.0 --port 8000")

def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "help"
    commands = {"add": cmd_add, "serve": cmd_serve, "bootstrap": cmd_bootstrap}
    if cmd in commands:
        commands[cmd]()
    else:
        print("Uso:")
        print("  python cli.py bootstrap  — gerar candidate.yaml a partir do resume.tex")
        print("  python cli.py add        — analisar nova vaga")
        print("  python cli.py serve      — abrir o tracker no browser")

if __name__ == "__main__":
    main()
