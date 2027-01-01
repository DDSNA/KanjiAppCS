.PHONY: up down backup restore test

up:
	cd deploy && docker compose up --build -d

down:
	cd deploy && docker compose down

# Encrypted DB dump: pg_dump piped through age/gpg using the backup key from env.
backup:
	docker exec -i photoindex-db pg_dump -U photoindex photoindex \
		| gpg --yes --symmetric --cipher-algo AES256 -o backups/photoindex-$$(date +%Y%m%d-%H%M%S).sql.gpg

restore:
	gpg --decrypt $(FILE) | docker exec -i photoindex-db psql -U photoindex photoindex

test:
	python3 -m pytest tests/ -q
