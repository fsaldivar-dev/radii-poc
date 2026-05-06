.PHONY: install migrate test check run

install:
	pip install -e .

migrate:
	python manage.py migrate

check:
	python manage.py check

test:
	pytest -v

run:
	gunicorn radii.wsgi:application --bind 0.0.0.0:8000 --workers 3
