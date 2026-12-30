.PHONY: help sync lint fmt typecheck check up down ps logs ollama-pull smoke-ollama test test-security

SHELL := /bin/bash
COMPOSE := docker compose
OLLAMA_EMBED_MODEL ?= bge-m3

help:
	@grep -E '^[a-zA-Z0-9_-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  %-18s %s\n", $$1, $$2}'

sync: ## Синхронизировать workspace-окружение через uv
	uv sync --all-packages --dev

lint: ## Проверка стиля и импортов (Ruff)
	uv run ruff check .

fmt: ## Автоформатирование и безопасные фиксы
	uv run ruff format .
	uv run ruff check --fix .

typecheck: ## Строгая проверка типов (mypy --strict)
	uv run mypy packages services

check: lint typecheck test ## Полный локальный гейт перед PR

up: ## Поднять базовую инфраструктуру (Neo4j, Postgres, Ollama)
	$(COMPOSE) up -d

ps: ## Статус контейнеров
	$(COMPOSE) ps

logs: ## Логи сервисов (используйте SERVICE=neo4j|postgres|ollama)
	$(COMPOSE) logs -f --tail=200 $(SERVICE)

down: ## Остановить инфраструктуру (volumes сохраняются)
	$(COMPOSE) down

ollama-pull: ## Скачать модель эмбеддингов в Ollama (одна модель = один индекс)
	$(COMPOSE) exec -T ollama ollama pull $(OLLAMA_EMBED_MODEL)

smoke-ollama: ## Быстрый smoke-тест эмбеддингов Ollama
	curl -sf http://127.0.0.1:11434/v1/embeddings \
		-H "Content-Type: application/json" \
		-d '{"model":"$(OLLAMA_EMBED_MODEL)","input":["healthcheck"]}' | head -c 200; echo ""

test: ## Запустить unit- и интеграционные тесты
	uv run pytest -q

test-security: ## Запустить тесты ACL и fail-closed (после M1)
	uv run pytest -q tests/security