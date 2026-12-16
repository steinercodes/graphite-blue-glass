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
| `make check` | `lint`, `format-check`, `typecheck`, `test` e `validate` |
| `make validate` | Valida os tokens, o contraste e os templates de cada tema de `themes/`; não escreve nada |
| `make build` | Gera `build/<tema>/glass/` e `build/<tema>/solid/` de cada tema, com `build/<tema>/theme.json` e um `manifest.json` na raiz (ADR 0018). Os cursores XCursor saem do `kcursorgen` (pacote `breeze`) e do `xcursorgen` (pacote `xorg-xcursorgen`); sem eles, o build falha e diz o que falta (ADR 0015). O papel de parede é desenhado em PNG pelo PySide6 (pacote `pyside6`), cerca de 8 s. `make validate` não precisa de nenhum deles; `make check` usa o PySide6 só nos testes do desenho real, pulados sem ele |
| `make build-check` | Compara `build/` com o que seria gerado; não escreve nada |
| `make contrast` | Tabela de contraste por tema e modo |
| `make doctor` | Diagnóstico do instalador; só leitura |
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
- Os componentes são declarados em `src/components.toml`. Os templates usam `{{ caminho | filtro }}`, com os filtros `rgb`, `hex`, `num`, `int`, `bool`, `text` e `json`. Marcador sem filtro é erro.
- Valores de modo ficam disponíveis como `mode.name`, `mode.title`, `mode.blur` e `mode.opacity.*`.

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
