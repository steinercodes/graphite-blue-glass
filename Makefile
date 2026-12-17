# Comandos de desenvolvimento. Nenhum alvo instala pacotes ou escreve fora do repositório.
PYTHON ?= python3
export PYTHONPATH := generator:scripts:editor
# Evita __pycache__ nos fontes durante o desenvolvimento.
export PYTHONDONTWRITEBYTECODE := 1

.PHONY: check test lint format-check typecheck validate build build-check contrast i18n-check i18n-update doctor editor settings settings-test settings-run settings-install settings-uninstall vitral vitral-test vitral-run vitral-install vitral-uninstall clean

check: lint format-check typecheck test validate i18n-check

test:
	$(PYTHON) -m pytest

lint:
	ruff check generator scripts editor tests
	shellcheck scripts/matiz-install scripts/matiz-system scripts/matiz-editor scripts/matiz-settings scripts/gbg-install scripts/gbg-system scripts/gbg-editor

format-check:
	ruff format --check generator scripts editor tests
	shfmt -d scripts/matiz-install scripts/matiz-system scripts/matiz-editor scripts/matiz-settings scripts/gbg-install scripts/gbg-system scripts/gbg-editor

typecheck:
	mypy

validate:
	$(PYTHON) -m matiz validate

build:
	$(PYTHON) -m matiz build

build-check:
	$(PYTHON) -m matiz build --check

contrast:
	$(PYTHON) -m matiz contrast

# Traduções (ADR 0019): i18n-check confere os catálogos; i18n-update os regrava com os textos do código.
i18n-check:
	$(PYTHON) -m matiz i18n check

i18n-update:
	$(PYTHON) -m matiz i18n update

# Abre o editor (exige PySide6). Sem OVERRIDES, edita ~/.config/matiz/overrides.toml
# e aplica pelo build em ~/.cache/matiz/build (docs/editor.md).
editor:
	$(PYTHON) -m matiz_editor $(if $(THEME),--theme "$(THEME)") $(if $(OVERRIDES),--overrides "$(OVERRIDES)")

# Configurações do Matiz (ADR 0020): o módulo QML em C++ (editor/settingshost/) compila em
# build-settings/; `make settings-run` abre o app com o tema gerado em build/.
SETTINGS_BUILD := build-settings
settings:
	@command -v cmake >/dev/null || { echo 'Configurações: falta o cmake (pacotes cmake e extra-cmake-modules).' >&2; exit 2; }
	cmake -B $(SETTINGS_BUILD) -S editor/settingshost -DCMAKE_BUILD_TYPE=RelWithDebInfo -DBUILD_TESTING=ON
	cmake --build $(SETTINGS_BUILD) --parallel

settings-test: settings
	ctest --test-dir $(SETTINGS_BUILD) --output-on-failure

settings-run: settings build
	scripts/matiz-settings --theme-json build/$(or $(THEME),obsidiana)/$(or $(MODE),glass)/matiz-settings/theme.json

# Instala o comando `matiz-settings` e o .desktop em ~/.local (bin/ e share/applications/), sem
# sudo: a barra, o lançador e o `matiz-editor` passam a abrir o app (sem ele, abrem as Configurações
# do Sistema do KDE). O app continua rodando deste repositório. `make settings-uninstall` remove
# exatamente os arquivos que a instalação listou.
SETTINGS_PREFIX := $(HOME)/.local
settings-install: settings
	cmake --install $(SETTINGS_BUILD) --prefix "$(SETTINGS_PREFIX)"

settings-uninstall:
	@test -f $(SETTINGS_BUILD)/install_manifest.txt || { echo 'Configurações: nada instalado por este build (sem install_manifest.txt).' >&2; exit 2; }
	xargs -d '\n' -r rm -v -- < $(SETTINGS_BUILD)/install_manifest.txt

# Vitral (ADR 0014), em C++ com CMake e extra-cmake-modules, como os apps do KDE. Compila em
# build-vitral/ (fora de build/, que é do gerador). `make vitral-run` abre com o tema gerado
# em build/; PASTA= escolhe a pasta inicial, MODE=solid o modo e THEME=brasa o tema.
VITRAL_BUILD := build-vitral
vitral:
	@command -v cmake >/dev/null || { echo 'Vitral: falta o cmake (pacotes cmake e extra-cmake-modules).' >&2; exit 2; }
	cmake -B $(VITRAL_BUILD) -S vitral -DCMAKE_BUILD_TYPE=RelWithDebInfo -DBUILD_TESTING=ON
	cmake --build $(VITRAL_BUILD) --parallel

vitral-test: vitral
	ctest --test-dir $(VITRAL_BUILD) --output-on-failure

vitral-run: vitral build
	$(VITRAL_BUILD)/bin/vitral --theme build/$(or $(THEME),obsidiana)/$(or $(MODE),glass)/vitral/theme.json $(if $(PASTA),"$(PASTA)")

# Instala o programa e o .desktop em ~/.local (bin/ e share/applications/), sem sudo. Tornar
# o Vitral o padrão é outro passo, reversível: `scripts/matiz-install vitral apply`.
# `make vitral-uninstall` remove exatamente os arquivos que a instalação listou.
VITRAL_PREFIX := $(HOME)/.local
vitral-install: vitral
	cmake --install $(VITRAL_BUILD) --prefix "$(VITRAL_PREFIX)"

# Com o Vitral ainda aplicado como padrão, remover o programa deixaria as pastas, o "mostrar na
# pasta" e o Meta+E apontando para nada: o alvo recusa e manda rodar `vitral revert` antes.
vitral-uninstall:
	@test -f $(VITRAL_BUILD)/install_manifest.txt || { echo 'Vitral: nada instalado por este build (sem install_manifest.txt).' >&2; exit 2; }
	@$(PYTHON) -c 'import sys; from matiz_install.paths import Roots; from matiz_install.state import load_state; s = load_state(Roots.from_env()); sys.exit(3 if s is not None and s.vitral is not None else 0)' || { echo 'Vitral: ainda é o gerenciador de arquivos padrão (ou o registro da instalação não pôde ser lido). Rode `scripts/matiz-install vitral revert` antes de remover o programa.' >&2; exit 2; }
	xargs -d '\n' -r rm -v -- < $(VITRAL_BUILD)/install_manifest.txt

# Diagnóstico somente leitura do ambiente (não altera nada).
doctor:
	$(PYTHON) -m matiz_install doctor

clean:
	rm -rf -- ./build ./$(VITRAL_BUILD) ./$(SETTINGS_BUILD)
