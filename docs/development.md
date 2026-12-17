# Desenvolvimento

## Antes de começar
1. Leia `AGENTS.md` e `DEFINITION_OF_DONE.md`.
2. Inspecione o estado atual do repositório e o branch (`git status`).
3. Confirme a versão mínima de Python e ferramentas declaradas em `pyproject.toml` (Python 3.11 ou superior; verificado apenas com 3.14.10).
4. Não instale pacotes nem aplique configurações durante a fase de construção dos artefatos.

## Comandos
O `Makefile` define `PYTHONPATH=generator:scripts:editor`, então nada precisa ser instalado para desenvolver.

| Comando | O que faz |
|---|---|
| `make check` | `lint`, `format-check`, `typecheck`, `test`, `validate` e `i18n-check` |
| `make i18n-check` | Confere as traduções (ADR 0019): cada texto marcado no código tem tradução em `i18n/en.po`, `es.po`, `it.po` e `de.po`, com os mesmos marcadores |
| `make i18n-update` | Regrava `i18n/matiz.pot` e os catálogos com os textos do código: os novos entram vazios, os que saíram saem |
| `make validate` | Valida os tokens, o contraste e os templates de cada tema de `themes/`; não escreve nada |
| `make build` | Gera `build/<tema>/glass/` e `build/<tema>/solid/` de cada tema, com `build/<tema>/theme.json` e um `manifest.json` na raiz (ADR 0018). Os cursores XCursor saem do `kcursorgen` (pacote `breeze`) e do `xcursorgen` (pacote `xorg-xcursorgen`); sem eles, o build falha e diz o que falta (ADR 0015). O papel de parede é desenhado em PNG pelo PySide6 (pacote `pyside6`), cerca de 8 s. `make validate` não precisa de nenhum deles; `make check` usa o PySide6 só nos testes do desenho real, pulados sem ele |
| `make build-check` | Compara `build/` com o que seria gerado; não escreve nada |
| `make contrast` | Tabela de contraste por tema e modo |
| `make doctor` | Diagnóstico do instalador; só leitura |
| `make settings` | Compila o módulo QML das Configurações do Matiz (ADR 0020, `editor/settingshost/`) em `build-settings/`; exige `cmake`, `extra-cmake-modules` e o KCMUtils |
| `make settings-test` | Compila e roda os testes do módulo (QtTest, fora da tela, isolado como os do Vitral) |
| `make settings-run` | Gera os temas e abre as Configurações do Matiz (`docs/settings.md`). `MODE=solid` e `THEME=brasa` escolhem o tema |
| `make vitral` | Compila o Vitral (ADR 0014) em `build-vitral/`; exige `cmake` e `extra-cmake-modules` |
| `make vitral-test` | Compila e roda os testes do Vitral (QtTest, fora da tela) por `vitral/tests/isolated.sh`: barramento D-Bus próprio, que só ativa os serviços do KIO, e HOME e pastas XDG temporários. Nada chega à sessão do usuário |
| `make vitral-run` | Gera os temas e abre o Vitral com um deles. `PASTA=` escolhe a pasta inicial, `MODE=solid` o modo e `THEME=brasa` o tema |
| `make vitral-install` | Instala o Vitral em `~/.local` (`bin/vitral` e o `.desktop`); `make vitral-uninstall` remove o que foi instalado. Tornar padrão é `matiz-install vitral apply` |
| `make clean` | Apaga `build/` |

A CLI também pode ser usada diretamente:

```sh
PYTHONPATH=generator python3 -m matiz build --out /tmp/matiz-teste            # todos os temas
PYTHONPATH=generator python3 -m matiz build --theme brasa --out /tmp/matiz-teste
PYTHONPATH=generator python3 -m matiz validate --theme obsidiana --overrides minhas-cores.toml
```

O gerador recusa destinos dentro das pastas de fonte do repositório, a pasta pessoal, `~/.config`, `~/.local` e as pastas do sistema. Também recusa diretórios não vazios que não criou e arquivos gerados editados à mão (sobrescrevê-los exige `--force`).

## Tokens e templates
- Cada tema fica em `themes/<tema>/tokens.toml`; o nome da pasta é o do tema (`[a-z][a-z0-9-]*`). Cores aceitam `#RRGGBB`, `{referência}` e `mix(a, b, t)`.
- Um tema derivado declara `[meta] extends = "<tema>"` e só o que muda, como `themes/brasa/tokens.toml`. Ele herda as regras de contraste, que não podem ser alteradas, e é validado inteiro (ADR 0018). `name` e `id` do `[meta]` são do próprio tema, e o `id` não pode repetir o de outro.
- Os componentes são declarados em `src/components.toml`. Os templates usam `{{ caminho | filtro }}`, com os filtros `rgb`, `hex`, `num`, `int`, `bool`, `text`, `json` e `translations` (o texto nos cinco idiomas, em JSON). Marcador sem filtro é erro.
- Valores de modo ficam disponíveis como `mode.name`, `mode.title`, `mode.blur` e `mode.opacity.*`.

## Textos e traduções
Todo texto que o usuário vê segue o idioma do sistema: português, inglês, espanhol, italiano ou alemão, e inglês em qualquer outro idioma (ADR 0019). O texto em português fica no código e é a chave da tradução.

- Python: `from matiz.i18n import _, N_`. Use `_("Copiando {count} arquivo(s)").format(count=n)`, nunca uma f-string dentro de `_()`. Para constantes do módulo, use `N_("...")` na definição e `_(constante)` onde o texto aparece.
- QML de `src/` (widgets e tela de login): `import "Strings.js" as S` e `S.t("Abrir %1").arg(nome)`. O `Strings.js` é gerado na pasta de saída; não o crie em `src/`.
- Vitral: `T("...")` no C++ (`vitral/src/i18n.h`) e `i18n.t("...")` na QML. O editor usa `i18n.t("...")` na QML.
- Metadados (`metadata.json`, `metadata.desktop`): escreva `Name` e `Description` em português. O gerador grava o inglês e os outros idiomas.
- Não se marca o que é código ou é gravado e lido de volta: chaves, caminhos, ids, cabeçalhos gravados em arquivos, valores do registro.

Depois de mudar textos, rode `make i18n-update` e preencha as traduções novas, editando `i18n/<idioma>.po` ou com `python -m matiz i18n todo --lang de` e `python -m matiz i18n fill --lang de arquivo.json`. Por fim, `make i18n-check`. Para ver um componente em outro idioma: `LANGUAGE=de scripts/matiz-install status`.

## Fluxo recomendado
1. Abrir uma tarefa pequena e definir critérios de aceitação.
2. Atualizar tokens ou especificações antes de alterar arquivos derivados.
3. Implementar a mudança na fonte correta.
4. Regenerar artefatos.
5. Executar testes e validadores aplicáveis.
6. Revisar `git diff` e `git diff --check`.
7. Atualizar documentação/changelog.
8. Reportar evidências e limitações.

## Qualidade Python
Adotar Ruff para lint/formatação e pytest para testes. Type checking pode ser feito com mypy quando o projeto definir sua configuração. Evitar dependências se a biblioteca padrão atender ao caso.

## Qualidade Shell
Scripts devem validar argumentos, dependências e caminhos; citar variáveis; falhar de forma explícita; e evitar `eval`. Executar ShellCheck e shfmt quando disponíveis.

## Gerador
O gerador deve:
- Ter entradas e saídas explícitas.
- Validar tokens antes de gerar.
- Ser determinístico e idempotente.
- Não acessar rede nem configurações pessoais.
- Não escrever fora do diretório de saída informado.
- Oferecer modo de validação sem escrita, se viável.
- Produzir erros acionáveis.

## Testes
Testar lógica pura com testes unitários. Testar geração com fixtures temporárias. Testar instalação/backup/restore em diretórios temporários ou ambiente isolado, nunca na configuração ativa do usuário durante desenvolvimento.
