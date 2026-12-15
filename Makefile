# Comandos de desenvolvimento. Nenhum alvo instala pacotes ou escreve fora do repositório.
PYTHON ?= python3
export PYTHONPATH := generator:scripts:editor
# Evita __pycache__ nos fontes durante o desenvolvimento.
export PYTHONDONTWRITEBYTECODE := 1

.PHONY: check test lint format-check typecheck validate build build-check contrast doctor clean

check: lint format-check typecheck test validate

test:
	$(PYTHON) -m pytest

lint:
	ruff check generator scripts editor tests
	shellcheck scripts/gbg-install

format-check:
	ruff format --check generator scripts editor tests
	shfmt -d scripts/gbg-install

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

# Diagnóstico somente leitura do ambiente (não altera nada).
doctor:
	$(PYTHON) -m gbg_install doctor

clean:
	rm -rf -- ./build
