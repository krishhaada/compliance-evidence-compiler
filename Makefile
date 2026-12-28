.PHONY: dev test verify-audit build setup
setup:
	python3 -m venv .venv
	.venv/bin/python -m pip install -r requirements.txt
dev:
	bash start.sh
test:
	.venv/bin/python -m pytest -q
verify-audit:
	.venv/bin/python -m app.cli verify-audit
build:
	cd ui && npm ci && npm run build
