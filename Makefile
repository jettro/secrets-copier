.PHONY: install search add get lock list delete

install:
	uv sync

# Interactive fuzzy search
search:
	uv run secrets search

# Usage: make add TYPE=password NAME=root-local
add:
	uv run secrets add $(TYPE) $(NAME)

# Usage: make get TYPE=password NAME=root-local
get:
	uv run secrets get $(TYPE) $(NAME)

# List all entries (or filter: make list TYPE=password)
list:
	@if [ -n "$(TYPE)" ]; then \
		uv run secrets list --type $(TYPE); \
	else \
		uv run secrets list; \
	fi

# Usage: make delete NAME=root-local
delete:
	uv run secrets delete $(NAME)

lock:
	uv run secrets lock
