SHELL := /bin/bash
# .env is deliberately NOT included here: it holds values with "$" that make would expand.
# docker compose reads .env by itself.
SQUSH_DIR ?= $(shell grep -E '^SQUSH_DIR=' .env 2>/dev/null | cut -d= -f2- | tr -d "'" | sed 's/[[:space:]]*\#.*//')
SQUSH_DIR := $(or $(SQUSH_DIR),$(HOME)/Documents/Dev/Sqush)
COMPOSE := docker compose
DEV := docker compose --env-file .env --env-file dev.env
PC := docker compose --env-file .env --env-file pc.env
EVAL := docker compose --env-file .env --env-file dev.env --env-file eval.env
MKDOCS_IMAGE := squidfunk/mkdocs-material:9.8.2@sha256:fd13d78a4b1da637405c0336c9f0a4e0594b59271df106bd9cd64cae56cd1f38
DOCS := docker run --rm -u $(shell id -u):$(shell id -g) -v $(CURDIR):/docs -w /docs --entrypoint sh $(MKDOCS_IMAGE)
# Folders under data/ the services mount. The dev stacks keep their state in data/dev/ and share
# the downloaded models with the real one. scripts/init-env.sh creates the same list.
STATE_DIRS := core gatekeeper ntfy caddy notes files secrets/mail secrets/calendar secrets/spotify
MODEL_DIRS := data/models-embed data/models-whisper
MKDIR_REAL := mkdir -p $(MODEL_DIRS) $(addprefix data/,$(STATE_DIRS))
MKDIR_DEV := mkdir -p $(MODEL_DIRS) $(addprefix data/dev/,$(STATE_DIRS))
WIPE_DEV := rm -rf data/dev/core data/dev/gatekeeper data/dev/ntfy data/dev/secrets

.PHONY: pc-up pc-down lint dev-reset ui-test e2e dev-up dev-down dev-logs help init sqush-src build up down logs ps test eval smoke backup screenshots docs docs-serve docs-test

help:
	@grep -E '^[a-z-]+:.*##' $(MAKEFILE_LIST) | sed 's/:.*##/\t/'

init: ## create .env from the example, with generated secrets
	@./scripts/init-env.sh

sqush-src: ## copy the Sqush sources (no models) into data/sqush-src for the image build
	@mkdir -p data/sqush-src
	@rsync -a --delete --exclude models --exclude tools --exclude .git --exclude 'llama.cpp/build' --exclude bench $(SQUSH_DIR)/ data/sqush-src/

build: sqush-src ## build all images
	$(COMPOSE) build

up: sqush-src ## start the stack
	@$(MKDIR_REAL)
	$(COMPOSE) up -d --build

dev-up: sqush-src ## start in local test mode (HTTP on 127.0.0.1:8088, fake mail and calendar)
	@$(MKDIR_DEV)
	$(DEV) up -d --build

dev-down: ## stop the local test stack
	$(DEV) down

pc-up: sqush-src ## use Fungo on this computer only (HTTP on 127.0.0.1:8088), real model and real accounts
	$(DEV) --profile "*" down --remove-orphans
	@$(MKDIR_REAL)
	$(PC) up -d --build

pc-down: ## stop the stack started by pc-up
	$(PC) down

dev-logs: ## follow logs of the local test stack
	$(DEV) logs -f --tail=100

down: ## stop the stack
	$(COMPOSE) down

logs: ## follow logs
	$(COMPOSE) logs -f --tail=100

ps: ## service status
	$(COMPOSE) ps

test: ## unit tests of our services and connectors
	@for s in services/gatekeeper services/core mcp/connectors; do (cd $$s && uv run --quiet pytest -q) || exit 1; done

lint: ## ruff on all Python code
	@for s in services/gatekeeper services/core mcp/connectors; do (cd $$s && uv run --quiet ruff check .) || exit 1; done

dev-reset: sqush-src ## wipe the dev data and start a fresh dev stack (the wizard shows again)
	$(DEV) --profile "*" down -v --remove-orphans  # every profile: a real sqush left running would share the alias with fake-llm
	@$(WIPE_DEV) && $(MKDIR_DEV)
	$(DEV) up -d --build --wait

ui-test: dev-reset ## drive the PWA (wizard, chat, approvals...) in a real browser against the dev stack
	uv run --quiet --project services/core --with playwright python eval/ui_test.py

screenshots: dev-reset ## take the README screenshots (docs/screenshots) from a fresh dev stack
	uv run --quiet --project services/core --with playwright python eval/screenshots.py

eval: ## quality evaluation E1 to E5 and the injection corpus on the REAL model (needs the GPU free)
	$(EVAL) --profile "*" down -v --remove-orphans
	@$(WIPE_DEV) && $(MKDIR_DEV)
	$(EVAL) up -d --build --wait --wait-timeout 900
	uv run --quiet --project services/core --with pillow python eval/run_eval.py

e2e: dev-reset ## full end to end test in dev mode (fake model): fresh dev stack, then eval/e2e.py
	uv run --quiet --project services/core python eval/e2e.py

smoke: ## health checks and one chat completion (DEV=1 for the local test stack)
	@./scripts/smoke.sh

docs: ## build the documentation site with the live demo into site/ (what GitHub Pages publishes)
	$(DOCS) scripts/build-docs.sh

docs-serve: docs ## build the docs, then serve them on http://127.0.0.1:8000 (demo at /demo/)
	docker run --rm -p 127.0.0.1:8000:8000 -v $(CURDIR)/site:/site:ro --entrypoint python3 $(MKDOCS_IMAGE) -m http.server -d /site 8000

docs-test: docs ## build the docs, then drive the live demo in a real browser
	uv run --quiet --project services/core --with playwright python eval/demo_test.py

backup: ## run a backup of data/ now
	@./scripts/backup.sh
