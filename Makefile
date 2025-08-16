# Makefile for the MCP Core Project (Industrialized Version)

.DEFAULT_GOAL := help

# --- Variables ---
PYTHON          := python3.11
VENV_NAME       := .venv
POETRY          := $(VENV_NAME)/bin/poetry
VERSION         := $(shell cat pyproject.toml | grep "^version" | awk -F ' = ' '{print $$2}' | tr -d '"')

# Define aliases for the installed src
ALIAS_SSE       := template-mcp-sse
ALIAS_STDIO     := template-mcp-stdio

# --- Phony Targets ---
.PHONY: all setup install build release run-stdio run-client-stdio test-stdio stop-stdio run-sse run-client-sse test-sse stop-sse clean help

help: ## ✨ Display this help message
	@echo "Usage: make <command>"
	@echo ""
	@echo "Available commands:"
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) \
	  | sort \
	  | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-20s\033[0m %s\n", $$1, $$2}'

setup: ## 🏗️  Create the Python virtual environment and install Poetry
	@echo "--- Setting up virtual environment at $(VENV_NAME) ---"
	@if [ ! -d "$(VENV_NAME)" ]; then \
		$(PYTHON) -m venv $(VENV_NAME); \
		echo "--- Installing Poetry into the virtual environment ---"; \
		$(VENV_NAME)/bin/pip install --upgrade pip poetry; \
	else \
		echo "--- Virtual environment already exists. ---"; \
	fi
	@echo "--- Virtual environment is ready. ---"

install: setup ## 📦 Install all project dependencies via Poetry
	@echo "--- Installing dependencies from pyproject.toml ---"
	$(POETRY) install --no-root
	@echo "--- Dependencies installed. ---"

build: ## 🛠️  Builds versioned ZIP bundles for all server types
	@echo "--- Building release bundles for version $(VERSION) ---"
	@chmod +x scripts/build_bundle.sh
	@scripts/build_bundle.sh $(VERSION) sse
	@scripts/build_bundle.sh $(VERSION) stdio
	@echo "--- ✅ All bundles created in dist/ directory. ---"

release: build ## 📦 Creates a GitHub release with all bundles (requires gh CLI)
	@echo "--- Creating GitHub release for tag v$(VERSION) ---"
	@gh release create "v$(VERSION)" dist/*.zip dist/*.sha256 --generate-notes
	@echo "--- ✅ Release v$(VERSION) created successfully. ---"


# --- STDIO Server/Client (via Matrix SDK) ---

run-stdio: install ## 🏃 Install and run the STDIO server via the SDK
	@echo "--- Installing and running STDIO server with alias '$(ALIAS_STDIO)' ---"
	@$(POETRY) run matrix install 'dist/mcp-template-stdio-$(VERSION).zip' --alias $(ALIAS_STDIO)
	@$(POETRY) run matrix run $(ALIAS_STDIO)

test-stdio: install ## 🔬 Run the STDIO client against the SDK-managed server
	@echo "--- Running client against STDIO server '$(ALIAS_STDIO)' ---"
	@$(POETRY) run python src/stdio/client_stdio.py

stop-stdio: ## 🛑 Stop the background STDIO agent server
	@echo "--- Stopping STDIO server with alias '$(ALIAS_STDIO)' ---"
	@$(POETRY) run matrix stop $(ALIAS_STDIO)

logs-stdio: ## 📜 View the logs for the STDIO server
	@$(POETRY) run matrix logs $(ALIAS_STDIO)


# --- SSE Server/Client (via Matrix SDK) ---

run-sse: install ## 🏃 Install and run the SSE server via the SDK
	@echo "--- Installing and running SSE server with alias '$(ALIAS_SSE)' ---"
	@$(POETRY) run matrix install 'dist/mcp-template-sse-$(VERSION).zip' --alias $(ALIAS_SSE)
	@$(POETRY) run matrix run $(ALIAS_SSE)

test-sse: install ## 🔬 Run the client to connect to the SSE server
	@echo "--- Running client against SSE server '$(ALIAS_SSE)' ---"
	@$(POETRY) run python src/sse/client_sse.py

stop-sse: ## 🛑 Stop the background SSE agent server
	@echo "--- Stopping SSE server with alias '$(ALIAS_SSE)' ---"
	@$(POETRY) run matrix stop $(ALIAS_SSE)

logs-sse: ## 📜 View the logs for the SSE server
	@$(POETRY) run matrix logs $(ALIAS_SSE)


clean: ## 🧹 Stop servers and remove virtual env and build artifacts
	@echo "--- Cleaning up project ---"
	-@$(MAKE) stop-stdio > /dev/null 2>&1
	-@$(MAKE) stop-sse   > /dev/null 2>&1
	@rm -rf $(VENV_NAME) dist poetry.lock .DS_Store
	@find . -type f -name "*.pyc" -delete
	@find . -type d -name "__pycache__" -delete
	@echo "--- Cleanup complete. ---"