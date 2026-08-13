.PHONY: help setup lint migrate up build rebuild test test-cov

help: ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | awk 'BEGIN {FS = ":.*?## "}; {printf "\033[36m%-20s\033[0m %s\n", $$1, $$2}'

# ─── Development Setup ──────────────────────────────────────────────────────────

setup: ## Install all dependencies and setup pre-commit hooks
	uv sync --all-extras
	uv run pre-commit install

# ─── Linting ────────────────────────────────────────────────────────────────────

lint: ## Run pre-commit hooks on all files
	uv run pre-commit run --all-files

# ─── Database Migrations (Docker) ───────────────────────────────────────────────

migrate: ## Run migrations in Docker
	docker compose exec web flask --app src:create_app db upgrade

migrate-create: ## Create a new migration in Docker (usage: make migrate-create msg="description")
	docker compose exec web flask --app src:create_app db migrate -m "$(msg)"

# ─── Testing ────────────────────────────────────────────────────────────────────

test: ## Run all tests
	uv run pytest

test-cov: ## Run tests with coverage report
	uv run pytest --cov=src --cov-report=term-missing

# ─── Docker ─────────────────────────────────────────────────────────────────────

up: ## Start all Docker services
	docker compose up -d

build: ## Build Docker images
	docker compose build

rebuild: ## Full fresh rebuild (remove volumes, rebuild images, start)
	docker compose down -v
	uv export --frozen --no-dev --no-hashes -o requirements.txt
	docker compose build --no-cache
	docker compose up -d
