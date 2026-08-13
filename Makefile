.PHONY: help setup test up down migrate upgrade downgrade

help: ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "\033[36m%-20s\033[0m %s\n", $$1, $$2}'

# ─── Setup ───────────────────────────────────────────────────────────────────

setup: ## Install all deps and pre-commit hooks
	uv sync --extra dev --extra test
	uv run pre-commit install

# ─── Testing ─────────────────────────────────────────────────────────────────

test: ## Run tests with HTML coverage report
	uv run pytest --cov=src --cov-report=html --cov-report=term-missing
	@echo "\nOpen htmlcov/index.html to view coverage report"

# ─── Docker ──────────────────────────────────────────────────────────────────

up: ## Start all services
	docker compose up -d

down: ## Stop all services
	docker compose down

# ─── Database (Docker) ───────────────────────────────────────────────────────

migrate: ## Create migration (usage: make migrate msg="describe change")
	docker compose exec web flask --app src:create_app db migrate -m "$(msg)"

upgrade: ## Apply migrations
	docker compose exec web flask --app src:create_app db upgrade

downgrade: ## Rollback last migration
	docker compose exec web flask --app src:create_app db downgrade
