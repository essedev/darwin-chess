.DEFAULT_GOAL := help
API_PORT := 4730
# The development secrets come from Infisical (project in .infisical.yaml, environment dev):
# `infisical login` once, then every target that needs them runs through here. The server
# keeps its own .env, which `deploy` never copies: DEPLOY_SECRETS in Makefile.local, when set,
# is a command that rewrites it on the server, in DEPLOY_DIR, before the restart.
# A .env at the root wins: whoever has no access to Infisical copies .env.example and goes on
# as before, and so does anyone when Infisical is down. CI has no Infisical and sets its own.
# Infisical overrides the variables already in the environment: to change one for a single
# run, set it after $(SECRETS) (`$(SECRETS) env NAME=value cmd`) or use a .env.
SECRETS := $(if $(or $(wildcard .env),$(CI)),,infisical run --silent --env=dev --)
# The example that lists the names of each Infisical environment (make secrets-check env=<env>).
SECRETS_EXAMPLE_dev := .env.example


help: ## Show this help
	@grep -hE '^[a-zA-Z_-]+:.*?## .*$$' $(firstword $(MAKEFILE_LIST)) | awk 'BEGIN {FS = ":.*?## "}; {printf "\033[36m%-14s\033[0m %s\n", $$1, $$2}'

install: ## Install dependencies
	cd backend && uv sync
	cd frontend && pnpm install
	cd agent && pnpm install

run-core: ## Run the experiment: orchestrator + referee (needs DARWIN_LLM_API_KEY)
	cd backend && $(SECRETS) uv run python -m darwin.orchestrator

run-sessions: ## Only N trial sessions, then stop (n=)
	@test -n "$(n)" || (echo "Usage: make run-sessions n=3" && exit 1)
	cd backend && $(SECRETS) uv run python -m darwin.orchestrator --sessions $(n)

dev: ## Start API + dashboard in parallel
	@trap 'kill 0' EXIT; \
	(cd backend && $(SECRETS) uv run uvicorn darwin.api.app:app --reload --port $(API_PORT)) & \
	(cd frontend && pnpm dev) & \
	wait

dev-be: ## API only
	cd backend && $(SECRETS) uv run uvicorn darwin.api.app:app --reload --port $(API_PORT)

dev-fe: ## Dashboard only
	cd frontend && pnpm dev

test: ## Backend tests, including those with real containers (needs make images)
	cd backend && uv run pytest

test-unit: ## Backend tests without Docker
	cd backend && uv run pytest -m "not docker and not llm"

lint: ## Lint backend + frontend, and the language of the prose
	python3 scripts/check-prose.py
	cd backend && uv run ruff check .
	cd frontend && pnpm lint

format: ## Format backend
	cd backend && uv run ruff format .

typecheck: ## Typecheck backend + frontend + pi extension
	cd backend && uv run mypy
	cd frontend && pnpm exec tsc -b
	cd agent && pnpm exec tsc -p .

check: ## Full quality pass
	$(MAKE) format
	$(MAKE) lint
	$(MAKE) typecheck
	$(MAKE) test

build: ## Build dashboard
	cd frontend && pnpm build

clean: ## Remove build artifacts
	rm -rf frontend/dist frontend/node_modules backend/.venv

db-migrate: ## Apply ledger migrations
	mkdir -p data
	cd backend && uv run alembic upgrade head

db-revision: ## New migration (msg=)
	@test -n "$(msg)" || (echo "Usage: make db-revision msg='description'" && exit 1)
	cd backend && uv run alembic revision --autogenerate -m "$(msg)"

lab-build: ## Build the sandbox image
	docker build -t darwin-lab lab

up: ## Production: build the images and start core and api (needs .env with DARWIN_HOME and the key)
	$(MAKE) images
	docker compose --profile run up -d --build

ledger-to-volume: ## Copy data/ledger.sqlite into the ledger volume (once, with core and api stopped)
	sqlite3 data/ledger.sqlite "pragma wal_checkpoint(TRUNCATE)"
	docker run --rm -v darwin-chess_ledger:/ledger -v "$(CURDIR)/data:/src:ro" alpine sh -c 'test ! -e /ledger/ledger.sqlite && cp /src/ledger.sqlite /ledger/'

up-public: ## Like up, plus the Cloudflare tunnel that publishes the dashboard (server only)
	$(MAKE) images
	docker compose --profile run --profile public up -d --build

# The server: DEPLOY_HOST (an ssh host) and DEPLOY_DIR (the repository there, relative to its
# home), in the untracked Makefile.local or on the command line.
-include Makefile.local
DEPLOY_DIR ?= darwin-chess

deploy: ## Copy the code to the server and restart without interrupting the session or the Lichess game (only=api: site only)
	@test -n "$(DEPLOY_HOST)" || { echo "set DEPLOY_HOST in Makefile.local"; exit 1; }
	rsync -az --delete -e "ssh -o BatchMode=yes" --exclude node_modules --exclude .venv \
		--exclude frontend/dist --exclude genome --exclude data --exclude .env --exclude Makefile.local --exclude __pycache__ \
		--exclude .mypy_cache --exclude .ruff_cache --exclude .pytest_cache \
		./ $(DEPLOY_HOST):$(DEPLOY_DIR)/
	ssh -o BatchMode=yes $(DEPLOY_HOST) 'cd $(DEPLOY_DIR) && export PATH=/usr/local/bin:$$PATH && $(if $(DEPLOY_SECRETS),$(DEPLOY_SECRETS) && )ONLY=$(only) scripts/restart-drained.sh'

reflect: ## Ask the server for a reflection out of turn: the agent rewrites its strategy at the next session
	@test -n "$(DEPLOY_HOST)" || { echo "set DEPLOY_HOST in Makefile.local"; exit 1; }
	ssh -o BatchMode=yes $(DEPLOY_HOST) 'mkdir -p $(DEPLOY_DIR)/data/control && touch $(DEPLOY_DIR)/data/control/reflect'

GENOME_REMOTE ?= https://github.com/essedev/darwin-chess-genome.git

publish-genome: ## Push the server's mirror (generations, experiments, workbench) to the public genome repository
	@test -n "$(DEPLOY_HOST)" || { echo "set DEPLOY_HOST in Makefile.local"; exit 1; }
	@tmp=$$(mktemp -d) && trap 'rm -rf "$$tmp"' EXIT && \
	git clone -q --mirror "ssh://$(DEPLOY_HOST)/~/$(DEPLOY_DIR)/data/mirror.git" "$$tmp/mirror.git" && \
	git -C "$$tmp/mirror.git" push "$(GENOME_REMOTE)" '+refs/darwin/*:refs/darwin/*' 'refs/darwin/gen-*:refs/tags/gen-*'

restart-drained: ## On the Compose host: build, drain core, restart core and api
	scripts/restart-drained.sh

down: ## Stop core and api
	docker compose --profile run --profile public down

images: lab-build ## Build all images: sandbox, arena, anchors, test engines
	docker build -t darwin-arena arena
	docker build -t darwin-anchors anchors
	docker build -t darwin-testengines backend/tests/engines

genome-init: lab-build ## Create the empty genome (gen-0) from seed/
	@test ! -e genome || (echo "genome/ already exists: not overwriting it" && exit 1)
	mkdir genome
	docker run --rm --network none --user 1000:1000 -e HOME=/tmp -v "$(CURDIR)/genome:/genome" -w /genome darwin-lab sh -c '\
		cargo init --name genome --vcs git . && \
		git config user.name darwin-agent && git config user.email agent@darwin.local'
	cp seed/CONTRACT.md genome/
	cd genome && git add -A && git commit -qm "gen-0: empty seed" && git tag gen-0

secrets-check: SECRETS_ENV = $(or $(env),dev)
secrets-check: SECRETS_EXAMPLE = $(SECRETS_EXAMPLE_$(SECRETS_ENV))
secrets-check: ## Compare the example with the secrets in Infisical (env=dev by default)
	@# Required names are the uncommented ones in the example, optional ones are commented
	@# (`# NAME=default`): a required name must be in Infisical, any name there must be in the example.
	@test -n "$(SECRETS_EXAMPLE)" || { echo "secrets-check: no example for env=$(SECRETS_ENV), set SECRETS_EXAMPLE_$(SECRETS_ENV)"; exit 1; }
	@{ sed -n 's/^\([A-Za-z_][A-Za-z0-9_]*\)=.*/required \1/p; s/^#[[:space:]]*\([A-Za-z_][A-Za-z0-9_]*\)=.*/optional \1/p' $(SECRETS_EXAMPLE); \
	   infisical export --silent --env=$(SECRETS_ENV) --format=dotenv | sed -n 's/^\([A-Za-z_][A-Za-z0-9_]*\)=.*/infisical \1/p'; } \
	| awk '{ seen[$$2] = seen[$$2] " " $$1 } \
	  END { bad = 0; for (k in seen) { \
	    if (seen[k] ~ /required/ && seen[k] !~ /infisical/) { print "missing in Infisical: " k; bad = 1 } \
	    else if (seen[k] ~ /infisical/ && seen[k] !~ /required|optional/) { print "not in $(SECRETS_EXAMPLE): " k; bad = 1 } }; \
	    exit bad }' \
	&& echo "secrets-check: $(SECRETS_EXAMPLE) and Infisical ($(SECRETS_ENV)) agree"
