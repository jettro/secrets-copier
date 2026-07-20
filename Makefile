.PHONY: help install search add get lock list delete

.DEFAULT_GOAL := help

# Show this help message
help:
	@echo "Usage: make <target>"
	@echo ""
	@echo "Targets:"
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-12s\033[0m %s\n", $$1, $$2}'

install: ## Install dependencies with uv
	uv sync

search: ## Interactive fuzzy search
	uv run secrets search

add: ## Add an entry: make add ARGS="password root-local [value]"
	uv run secrets add $(ARGS)

get: ## Get an entry: make get ARGS="password root-local"
	uv run secrets get $(ARGS)

list: ## List all entries (or filter: make list ARGS="--type password")
	uv run secrets list $(ARGS)

delete: ## Delete an entry: make delete ARGS="root-local"
	uv run secrets delete $(ARGS)

lock: ## Lock the secrets store
	uv run secrets lock
