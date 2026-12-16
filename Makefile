# Comandos de desenvolvimento. Nenhum alvo instala pacotes ou escreve fora do repositório.
PYTHON ?= python3
export PYTHONPATH := generator:scripts:editor
# Evita __pycache__ nos fontes durante o desenvolvimento.
export PYTHONDONTWRITEBYTECODE := 1

.PHONY: check test lint format-check typecheck validate build build-check contrast doctor editor vitral vitral-test vitral-run vitral-install vitral-uninstall clean

check: lint format-check typecheck test validate

test:
	$(PYTHON) -m pytest

lint:
	ruff check generator scripts editor tests
	shellcheck scripts/gbg-install scripts/gbg-system

format-check:
	ruff format --check generator scripts editor tests
	shfmt -d scripts/gbg-install scripts/gbg-system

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

# Instala o programa e o .desktop em ~/.local (bin/ e share/applications/), sem sudo. Tornar
# o Vitral o padrão é outro passo, reversível: `scripts/gbg-install vitral apply`.
# `make vitral-uninstall` remove exatamente os arquivos que a instalação listou.
VITRAL_PREFIX := $(HOME)/.local
vitral-install: vitral
	cmake --install $(VITRAL_BUILD) --prefix "$(VITRAL_PREFIX)"

# Com o Vitral ainda aplicado como padrão, remover o programa deixaria as pastas, o "mostrar na
# pasta" e o Meta+E apontando para nada: o alvo recusa e manda rodar `vitral revert` antes.
vitral-uninstall:
	@test -f $(VITRAL_BUILD)/install_manifest.txt || { echo 'Vitral: nada instalado por este build (sem install_manifest.txt).' >&2; exit 2; }
	@$(PYTHON) -c 'import sys; from gbg_install.paths import Roots; from gbg_install.state import load_state; s = load_state(Roots.from_env()); sys.exit(3 if s is not None and s.vitral is not None else 0)' || { echo 'Vitral: ainda é o gerenciador de arquivos padrão (ou o registro da instalação não pôde ser lido). Rode `scripts/gbg-install vitral revert` antes de remover o programa.' >&2; exit 2; }
	xargs -d '\n' -r rm -v -- < $(VITRAL_BUILD)/install_manifest.txt

# Diagnóstico somente leitura do ambiente (não altera nada).
doctor:
	$(PYTHON) -m gbg_install doctor

clean:
	rm -rf -- ./build ./$(VITRAL_BUILD)
