# Estado de implementação

Última verificação: 2026-12-15.

Este documento compara as especificações com o conteúdo real do repositório. Um requisito só muda para "Implementado" com evidência registrada (arquivo, comando executado e resultado).

## Conteúdo real do repositório

O repositório git contém apenas documentos:

- `README.md`, `AGENTS.md`, `DEFINITION_OF_DONE.md`, `CHANGELOG.md`, `.gitignore`
- `docs/` (especificações e ADRs 0001 a 0005)

Não existem `palette/`, `src/`, `generator/`, `build/`, `scripts/`, `editor/`, `tests/`, `pyproject.toml` nem `Makefile`.

## Requisitos ainda não implementados

| Área | Requisito | Origem | Estado |
|---|---|---|---|
| Tokens | `palette/tokens.toml` como fonte única de cores, tipografia, métricas, opacidades e estados | ADR 0001, `architecture.md` | Não implementado |
| Tokens | Tokens para hover, foco, pressionado, selecionado, desabilitado e erro | `design-system.md` | Não implementado |
| Tokens | Tokens de tipografia, raios, bordas, espaçamentos e dimensões de controles | `design-system.md` | Não implementado |
| Tokens | Esquema dos tokens e sua validação | ADR 0001, `development.md` | Não implementado |
| Gerador | Biblioteca e CLI determinísticas e idempotentes, saída em `build/glass` e `build/solid` | ADR 0003, `development.md` | Não implementado |
| Gerador | Modo de validação sem escrita | `development.md` | Não implementado |
| Validadores | Contraste (inclusive sobre superfícies translúcidas), XML/SVG, referências a assets, consistência Glass/Solid | `architecture.md`, `design-system.md`, `testing.md` | Não implementado |
| Componentes | Esquema de cores, tema do Plasma, Kvantum, decoração, esquema do Konsole, tema global | `components.md` | Não implementado |
| Modos | Glass e Solid com mesma geometria e hierarquia | `design-system.md`, DoD | Não implementado |
| Editor | Edição de tokens com prévia Glass/Solid e contraste em tempo real | `editor.md` | Não implementado; PySide6 não instalado |
| Editor | Desfazer/refazer, diff antes de salvar, gravação atômica, recusa de arquivos inválidos | `editor.md` | Não implementado |
| Scripts | `doctor`, `backup`, `install`, `mode glass\|solid`, `restore`, `uninstall` | `installation.md` | Não implementado |
| Scripts | Manifesto de propriedade dos arquivos, escrita atômica, validação de caminhos | `installation.md` | Não implementado |
| Testes | Testes unitários, de integração e de ambiente | `testing.md` | Não implementado |
| Ferramentas | `pyproject.toml` com versão mínima de Python, Ruff, pytest e mypy | `development.md`, `testing.md` | Não implementado |
| Ferramentas | `make test`, `make lint`, `make format-check`, `make validate`, `make check` | `testing.md` | Não implementado |

## Questões resolvidas

| Questão | Resolução |
|---|---|
| Local dos validadores (`generator/` ou `validators/`) | `generator/gbg/validators/` (ADR 0003) |
| Fonte ou saída gerada em `src/` | `src/` é só fonte; a saída vai para `build/`, não versionado (ADR 0003) |
| Nome do design system | "Graphite Blue Glass"; o nome original ficou registrado em `design-system.md` |
| Status do ADR 0001 | Aceito |
| Linguagem dos scripts | Python sobre a biblioteca do gerador (ADR 0003) |
| Contraste da paleta provisória | Variantes Mineral Blue Light e Mineral Blue Deep, com regras de uso (`design-system.md`) |
| Controle de versão | Repositório git iniciado em 2026-12-15 |
| Tecnologia do editor | PySide6 + QML/Kirigami (ADR 0004 aceito) |
| Personalizações do usuário | Arquivo de sobreposição no perfil do usuário (`editor.md`) |
| Decoração de janela | Aurorae (ADR 0005) |
| Identidade git | Configurada só neste repositório |

## Questões em aberto

1. **Ícones, cursores, SDDM, splash e tela de bloqueio:** fora do escopo inicial até decisão (`components.md`).
2. **Versão mínima de Python.** O núcleo depende de `tomllib` (Python 3.11 ou superior). Só o Python 3.14.10 foi verificado no ambiente.
3. **Instalação do PySide6.** Aprovada como dependência; a instalação ainda depende de autorização no momento.
