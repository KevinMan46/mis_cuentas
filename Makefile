.PHONY: setup run test check migrate proto
setup:
	uv sync --locked
run:
	uv run python -m app
test:
	uv run --no-sync python -m pytest -m "not integration"
check:
	uv run --all-extras --group codegen python scripts/check.py
migrate:
	uv run alembic upgrade head
proto:
	uv run --group codegen python scripts/generate_proto.py
