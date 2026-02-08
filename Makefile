migrate-generate:
    alembic revision --autogenerate -m "$(msg)"

migrate-upgrade:
    alembic upgrade head

migrate-downgrade:
    alembic downgrade -1