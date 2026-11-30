.PHONY: setup ingest transform quality test test-connectors lint typecheck check serve dashboard-build clean help

help: ## Lista os comandos disponíveis
	@grep -E '^[a-zA-Z_-]+:.*?## ' $(MAKEFILE_LIST) | sort | awk 'BEGIN {FS = ":.*?## "}; {printf "\033[36m%-18s\033[0m %s\n", $$1, $$2}'

setup: ## Instala dependências (uv) e hooks de pre-commit
	uv sync
	uv run pre-commit install

ingest: ## Coleta dados das fontes para a camada raw (Parquet)
	uv run radar ingest

transform: ## Executa dbt deps + build (staging -> marts) com testes
	uv run dbt deps --project-dir dbt --profiles-dir dbt
	uv run dbt build --project-dir dbt --profiles-dir dbt

quality: ## Exporta o resultado dos testes para o dashboard
	uv run radar quality-export

test: ## Testes unitários (sem rede) com cobertura
	uv run pytest --cov=radar_brasil --cov-report=term-missing

test-connectors: ## Cobertura mínima de 80% exigida nos conectores
	uv run pytest tests/connectors --cov=radar_brasil.connectors --cov-fail-under=80

lint: ## Ruff check + format check
	uv run ruff check .
	uv run ruff format --check .

typecheck: ## mypy em modo estrito
	uv run mypy

check: lint typecheck test ## Portão completo de qualidade

serve: ## Sobe o dashboard em modo desenvolvimento
	cd dashboard && npm install && npm run dev

dashboard-build: ## Gera o build estático do dashboard
	cd dashboard && npm ci && npm run build

docker-build: ## Constrói a imagem do pipeline
	docker build -t radar-brasil .

clean: ## Remove artefatos gerados
	rm -rf data/raw data/*.duckdb data/processed dbt/target dashboard/dist
