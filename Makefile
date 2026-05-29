.DEFAULT_GOAL := help

.PHONY: help install serve add

help:
	@echo ""
	@echo "  make install   instalar dependências"
	@echo "  make serve     abrir o tracker no browser (localhost:8000)"
	@echo "  make add       analisar nova vaga e salvar no tracker"
	@echo ""

install:
	pip3 install --break-system-packages -r requirements.txt

serve:
	uvicorn api:app --reload --host 0.0.0.0 --port 8000

add:
	python3 cli.py add
