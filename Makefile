.PHONY: run test validate e2e live extension schemas preview codex-setup codex-fast clean
run:
	python app.py

test:
	pytest -q

schemas:
	python scripts/generate_artifacts.py

extension:
	python scripts/validate_extension.py

live:
	python scripts/live_adapter_smoke.py

validate:
	bash scripts/validate.sh

e2e:
	HUMAN_MODE_RUN_FULL_E2E=1 python scripts/e2e_smoke.py

preview:
	python scripts/capture_previews.py

codex-setup:
	bash .codex/setup.sh

codex-fast:
	bash .codex/validate_fast.sh

clean:
	find . -type d -name __pycache__ -prune -exec rm -rf {} +
	rm -rf .pytest_cache
