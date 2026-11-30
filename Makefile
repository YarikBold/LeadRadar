.PHONY: up down check smoke

up:
	docker compose up --build --wait

down:
	docker compose down

check:
	uv run --project apps/api --locked ruff check apps/api tests scripts/build_lipetsk_boundary.py
	uv run --project apps/api --locked ruff format --check apps/api tests scripts/build_lipetsk_boundary.py
	uv run --project apps/api --locked pytest -q apps/api/tests tests
	npm --prefix apps/web ci
	npm --prefix apps/web run build
	docker compose config -q

smoke:
	./scripts/smoke.sh
