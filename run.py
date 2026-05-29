#!/usr/bin/env python3
import sys
import os
import subprocess

def help():
    print("""
  python run.py install   instalar dependências
  python run.py serve     abrir o tracker no browser (localhost:8000)
  python run.py add       analisar nova vaga e salvar no tracker
""")

def install():
    subprocess.run([sys.executable, "-m", "pip", "install", "-r", "requirements.txt"])

def serve():
    subprocess.run([sys.executable, "-m", "uvicorn", "api:app",
                    "--reload", "--host", "0.0.0.0", "--port", "8000"])

def add():
    subprocess.run([sys.executable, "cli.py", "add"])

commands = {"install": install, "serve": serve, "add": add}
cmd = sys.argv[1] if len(sys.argv) > 1 else "help"
commands.get(cmd, help)()
