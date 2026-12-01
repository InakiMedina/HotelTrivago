.PHONY: seed db-reset backend-test backend-lint

# Run from the repository root. Needs `docker compose up -d mongodb backend` first.
seed:
	docker compose exec backend python -m src.db.seed

# Drops the database and loads the seed again (dev and test databases only).
db-reset:
	docker compose exec backend python -m src.db.seed --reset --force

backend-test:
	cd backend && python -m pytest tests --cov=src --cov-report=term-missing

backend-lint:
	cd backend && python -m pylint src
