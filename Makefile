# Comandos de desenvolvimento. Nenhum alvo instala pacotes ou escreve fora do repositório.
PYTHON ?= python3
export PYTHONPATH := generator
# Evita __pycache__ nos fontes durante o desenvolvimento.
export PYTHONDONTWRITEBYTECODE := 1

.PHONY: check test lint format-check typecheck validate build build-check contrast clean

check: lint format-check typecheck test validate

test:
	$(PYTHON) -m pytest

lint:
	ruff check generator tests

format-check:
	ruff format --check generator tests

typecheck:
	mypy

validate:
	$(PYTHON) -m gbg validate

build:
	$(PYTHON) -m gbg build

build-check:
	$(PYTHON) -m gbg build --check

contrast:
	$(PYTHON) -m gbg contrast

clean:
	rm -rf -- ./build
