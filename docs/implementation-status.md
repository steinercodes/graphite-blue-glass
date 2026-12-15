# Estado de implementação

Última verificação: 2026-12-15.

Este documento compara as especificações com o conteúdo real do repositório. Um requisito só muda para "Implementado" com evidência registrada (arquivo, comando executado e resultado).

## Conteúdo real do repositório

- `palette/tokens.toml`: tokens com paleta, papéis semânticos, terminal, geometria, tipografia, modos (Glass com nível ajustável) e 39 regras de contraste.
- `src/`: `src/components.toml`, templates do esquema de cores do KDE, do esquema do Konsole, da prévia em SVG e dos metadados do tema do Plasma, e `src/plasma/frames.toml` (molduras).
- `generator/gbg/`: biblioteca e CLI (`validate`, `build`, `contrast --glass-level`), com validadores de contraste, KConfig, SVG, JSON e molduras, o gerador de molduras do Plasma (`frames.py`) e o cálculo do nível Glass máximo legível.
- `tests/`: testes unitários e de integração.
- `pyproject.toml`, `Makefile`, documentação e ADRs 0001 a 0005.

Ainda não existem `scripts/` nem `editor/`. Componentes e mecanismos: `components.md`; decisão de escopo do Glass: ADR 0006.

## Evidências (2026-12-15)

| Verificação | Comando | Resultado |
|---|---|---|
| Lint | `make lint` | sem problemas |
| Formatação | `make format-check` | 24 arquivos já formatados |
| Tipos | `make typecheck` (mypy strict) | sem problemas em 13 arquivos |
| Testes | `make test` | 167 aprovados |
| Tokens e contraste | `make validate` | 77 cores, 39 regras x 2 modos, 44 arquivos validados; nível Glass 0,4, máximo legível 1 |
| Molduras do Plasma | `xmllint --noout` nas 32 molduras e `rsvg-convert` do painel e do menu | válidas; geometria conferida visualmente |
| Idempotência | `make build` seguido de `make build-check` | nenhuma diferença |
| Estrutura do `.colors` | comparação com `/usr/share/color-schemes/BreezeDark.colors` | mesmas seções e chaves |
| SVG | `xmllint --noout` e `rsvg-convert` nas duas prévias | válidos e renderizados |
| Sensibilidade dos testes | mutações manuais na composição Glass e na proteção de edição | testes falharam, como esperado |

Nada foi aplicado ao desktop. Não há validação visual no Plasma.

## Requisitos

| Área | Requisito | Origem | Estado |
|---|---|---|---|
| Tokens | `palette/tokens.toml` como fonte única de cores, tipografia, métricas, opacidades e estados | ADR 0001 | Implementado |
| Tokens | Tokens para hover, foco, pressionado, selecionado, desabilitado e erro | `design-system.md` | Parcial: falta "pressionado" e cores de estado próprias para a seleção |
| Tokens | Tokens de tipografia, raios, bordas, espaçamentos e dimensões de controles | `design-system.md` | Implementado; só a prévia os usa por enquanto |
| Tokens | Esquema dos tokens e sua validação | ADR 0001 | Implementado |
| Gerador | Biblioteca e CLI determinísticas e idempotentes, saída em `build/glass` e `build/solid` | ADR 0003 | Implementado |
| Gerador | Modo de validação sem escrita | `development.md` | Implementado (`validate`, `build --check`) |
| Validadores | Contraste (inclusive sobre superfícies translúcidas), KConfig, SVG e referências internas | `architecture.md` | Implementado |
| Validadores | Referências a assets externos (arquivos SVG do Plasma, Kvantum, Aurorae) | `testing.md` | Não implementado |
| Componentes | Esquema de cores do KDE | `components.md` | Gerado, com alfa no cabeçalho em Glass; não validado no Plasma |
| Glass | Nível ajustável com mínimo e máximo, padrão discreto, faixa inteira legível | pedido de 2026-12-15 | Implementado nos tokens e no gerador; falta o controle no editor |
| Componentes | Esquema do Konsole | `components.md` | Gerado; não validado no Konsole |
| Componentes | Tema do Plasma (painel, menus, dicas, widgets) | `components.md`, ADR 0006 | Gerado e aplicado no ambiente de teste; translucidez confirmada com blur (`compatibility.md`) |
| Componentes | Demais elementos do tema do Plasma (botões, campos, barras de rolagem do shell) | `components.md` | Não implementado; vêm do Breeze com as cores do tema |
| Componentes | Tema global (look-and-feel) | `components.md` | Não implementado |
| Modos | Glass e Solid com mesma geometria e hierarquia | `design-system.md`, DoD | Implementado nos artefatos gerados (testado) |
| Editor | Edição de tokens com prévia Glass/Solid e contraste em tempo real | `editor.md` | Não implementado; PySide6 não instalado |
| Editor | Desfazer/refazer, diff antes de salvar, gravação atômica, recusa de arquivos inválidos | `editor.md` | Não implementado; a validação, a sobreposição e a gravação atômica da biblioteca já existem |
| Scripts | `doctor`, `backup`, `install`, `mode glass\|solid`, `restore`, `uninstall` | `installation.md` | Não implementado |
| Scripts | Manifesto de propriedade dos arquivos, escrita atômica, validação de caminhos | `installation.md` | Parcial: existem no gerador, falta o instalador |
| Testes | Testes de ambiente (Plasma real) | `testing.md` | Não implementado |
| Ferramentas | `pyproject.toml` e `make test`, `lint`, `format-check`, `validate`, `check` | `testing.md` | Implementado |

## Questões resolvidas

| Questão | Resolução |
|---|---|
| Local dos validadores (`generator/` ou `validators/`) | `generator/gbg/validators/` e `generator/gbg/build.py` (ADR 0003) |
| Fonte ou saída gerada em `src/` | `src/` é só fonte; a saída vai para `build/`, não versionado (ADR 0003) |
| Nome do design system | "Graphite Blue Glass"; o nome original ficou registrado em `design-system.md` |
| Status do ADR 0001 | Aceito |
| Linguagem dos scripts | Python sobre a biblioteca do gerador (ADR 0003) |
| Contraste da paleta provisória | Variantes Mineral Blue Light e Mineral Blue Deep, com regras de uso (`design-system.md`) |
| Controle de versão | Repositório git iniciado em 2026-12-15 |
| Tecnologia do editor | PySide6 + QML/Kirigami (ADR 0004 aceito) |
| Personalizações do usuário | Arquivo de sobreposição no perfil do usuário (`editor.md`) |
| Decoração de janela | Breeze, sem Aurorae (ADR 0006, substitui o 0005) |
| Identidade git | Configurada só neste repositório |

## Questões em aberto

1. **Ícones, cursores, SDDM, splash e tela de bloqueio:** fora do escopo inicial até decisão (`components.md`).
2. **Versão mínima de Python.** Declarada como 3.11 em `pyproject.toml` (exigência de `tomllib`), mas só o Python 3.14.10 foi testado.
4. **Intensidade máxima do Glass.** Com a política do pior wallpaper (branco), mesmo o nível 1 é discreto (0,82 a 0,90 nas superfícies com texto). Uma translucidez mais visível exige mudar essa política.
6. **Ambiente de teste diferente da referência.** A sessão usada nos testes renderiza por software (`llvmpipe`, 1280×800), não na RTX 4060 Ti a 2560×1080 citada em `AGENTS.md`. Sombras, margens e o desempenho do blur ainda precisam ser avaliados no hardware de referência.
5. **Cores de estado sobre a seleção.** O grupo `Selection` do esquema de cores reutiliza as cores de link, erro, aviso e positivo, que têm contraste baixo sobre o fundo de seleção.
3. **Instalação do PySide6.** Aprovada como dependência; a instalação ainda depende de autorização no momento.
