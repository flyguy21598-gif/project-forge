.PHONY: install build test start clean

install:
	python3 -m venv .venv
	.venv/bin/pip install --upgrade pip
	.venv/bin/pip install -r requirements-dev.txt
	.venv/bin/pip install --no-deps -e .
	npm --prefix frontend install

build:
	npm --prefix frontend run build

test:
	./run-tests.sh

start:
	./start.sh

clean:
	rm -rf .pytest_cache frontend/dist .forge_data
