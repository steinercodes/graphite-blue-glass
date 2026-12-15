# Comandos de desenvolvimento. Nenhum alvo instala pacotes ou escreve fora do repositório.
PYTHON ?= python3
export PYTHONPATH := generator:scripts:editor
# Evita __pycache__ nos fontes durante o desenvolvimento.
export PYTHONDONTWRITEBYTECODE := 1

.PHONY: check test lint format-check typecheck validate build build-check contrast doctor editor clean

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

# Abre o editor (exige PySide6). OVERRIDES é o arquivo de sobreposição a editar; durante o
# desenvolvimento (ADR 0002) ele precisa ficar fora de ~/.config e ~/.local.
editor:
	@test -n "$(OVERRIDES)" || { echo 'uso: make editor OVERRIDES=caminho/overrides.toml' >&2; exit 2; }
	$(PYTHON) -m gbg_editor --overrides "$(OVERRIDES)"

# Diagnóstico somente leitura do ambiente (não altera nada).
doctor:
	$(PYTHON) -m gbg_install doctor

clean:
	rm -rf -- ./build
