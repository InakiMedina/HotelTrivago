.PHONY: seed db-reset backend-test backend-lint frontend-test frontend-lint frontend-test-docker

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

frontend-test:
	cd frontend && npm run test:coverage

frontend-lint:
	cd frontend && npm run lint

frontend-test-docker:
	docker compose run --rm --build frontend-test