# Replay Lab. `make all-dry` = offline plumbing check on synthetic data (see scripts/all_dry.py).
.PHONY: all-dry test
all-dry:
	uv run python scripts/all_dry.py
test:
	uv run pytest
