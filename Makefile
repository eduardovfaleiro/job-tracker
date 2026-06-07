IMAGE = job-tracker

.DEFAULT_GOAL := help

.PHONY: help build install serve add bootstrap

help:
	@echo ""
	@echo "  make build       construir imagem Docker (rodar uma vez)"
	@echo "  make bootstrap   gerar candidate.yaml a partir do resume.tex (rodar uma vez)"
	@echo "  make serve       abrir o tracker no browser (localhost:8000)"
	@echo "  make add         analisar nova vaga e salvar no tracker"
	@echo ""
	@echo "  Currículo base:  resume/resume.tex"
	@echo "  Fonte de verdade: candidate.yaml"
	@echo ""

build:
	docker build -t $(IMAGE) .

install: build

serve:
	@touch jobs.db
	@test -f .env || (echo "❌ Crie um arquivo .env com DEEPSEEK_API_KEY (veja .env.example)" && exit 1)
	docker run --rm \
	  -p 8001:8000 \
	  -v $(CURDIR)/jobs.db:/app/jobs.db \
	  -v $(CURDIR)/resume:/app/resume \
	  -v $(CURDIR)/static:/app/static \
	  --env-file .env \
	  $(IMAGE)

bootstrap:
	@touch candidate.yaml
	@test -f .env || (echo "❌ Crie um arquivo .env com DEEPSEEK_API_KEY (veja .env.example)" && exit 1)
	docker run -it --rm \
	  -v $(CURDIR)/resume:/app/resume \
	  -v $(CURDIR)/candidate.yaml:/app/candidate.yaml \
	  --env-file .env \
	  $(IMAGE) python3 cli.py bootstrap

add:
	@touch jobs.db
	@test -f .env || (echo "❌ Crie um arquivo .env com DEEPSEEK_API_KEY (veja .env.example)" && exit 1)
	docker run -it --rm \
	  -e DISPLAY=$(DISPLAY) \
	  -v /tmp/.X11-unix:/tmp/.X11-unix \
	  -v $(CURDIR)/jobs.db:/app/jobs.db \
	  -v $(CURDIR)/resume:/app/resume \
	  -v $(CURDIR)/candidate.yaml:/app/candidate.yaml \
	  --env-file .env \
	  $(IMAGE) python3 cli.py add
