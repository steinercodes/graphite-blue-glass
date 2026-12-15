# Comandos de desenvolvimento. Nenhum alvo instala pacotes ou escreve fora do repositório.
PYTHON ?= python3
export PYTHONPATH := generator:scripts:editor
# Evita __pycache__ nos fontes durante o desenvolvimento.
export PYTHONDONTWRITEBYTECODE := 1

.PHONY: check test lint format-check typecheck validate build build-check contrast doctor editor vitral vitral-test vitral-run clean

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

# Vitral (ADR 0014), em C++ com CMake e extra-cmake-modules, como os apps do KDE. Compila em
# build-vitral/ (fora de build/, que é do gerador). `make vitral-run` abre com o tema gerado
# em build/; PASTA= escolhe a pasta inicial e MODE=solid, o modo.
VITRAL_BUILD := build-vitral
vitral:
	@command -v cmake >/dev/null || { echo 'Vitral: falta o cmake (pacotes cmake e extra-cmake-modules).' >&2; exit 2; }
	cmake -B $(VITRAL_BUILD) -S vitral -DCMAKE_BUILD_TYPE=RelWithDebInfo -DBUILD_TESTING=ON
	cmake --build $(VITRAL_BUILD) --parallel

vitral-test: vitral
	ctest --test-dir $(VITRAL_BUILD) --output-on-failure

vitral-run: vitral build
	$(VITRAL_BUILD)/bin/vitral --theme build/$(or $(MODE),glass)/vitral/theme.json $(if $(PASTA),"$(PASTA)")

# Diagnóstico somente leitura do ambiente (não altera nada).
doctor:
	$(PYTHON) -m gbg_install doctor

clean:
	rm -rf -- ./build ./$(VITRAL_BUILD)
