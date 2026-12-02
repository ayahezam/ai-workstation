.PHONY: sync lint fmt test check

sync:
	uv sync --extra dev

lint:
	uv run ruff check .

fmt:
	uv run ruff format .

# Unset PYTHONPATH so a system ROS install (/opt/ros/jazzy) cannot inject
# pytest plugins and break collection. See docs/troubleshooting.md.
test:
	env -u PYTHONPATH uv run pytest

check: lint test