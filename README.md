# Graphite Blue Glass

Sistema visual modular para KDE Plasma, com duas apresentações — **Glass** e **Solid** — construídas a partir de um conjunto central de tokens, e um aplicativo editor para ajustar o tema com prévia e validação.

> Estado: em desenvolvimento. Já existem os tokens, o gerador, os artefatos (esquema de cores do KDE, tema do Plasma, esquema e perfil do Konsole, prévia em SVG) o instalador com backup e restauração e o layout da área de trabalho. O instalador e o layout já foram usados no desktop de referência (`docs/compatibility.md`). Ainda não há editor.

## Objetivos
- Identidade escura, sofisticada e minimalista.
- Grafites quase pretos, bordas finas e acentos saturados em pontos pequenos: violeta para estado, ciano, verde, laranja e rosa para tipos e dados (ADR 0009).
- Wallpaper continua sendo o protagonista.
- Dolphin prioriza legibilidade e navegação.
- Glass usa translucidez/blur de forma contida; Solid mantém superfícies opacas.
- Instalação, alternância de modo, atualização e restauração devem ser reversíveis.
- Editor gráfico para ajustar cores, transparência, blur, geometria e tipografia sem gerar um tema ilegível ou corrompido.

## Princípios
1. Legibilidade antes de transparência.
2. Coerência visual antes de personalizações isoladas.
3. Configuração do usuário nunca deve ser sobrescrita silenciosamente.
4. Tokens centralizados e geração reproduzível.
5. Compatibilidade declarada somente após verificação.

## Estrutura
Definida no ADR 0003 (`docs/decisions/0003-repository-layout.md`):

- `palette/`: tokens e metadados do sistema visual.
- `src/`: fontes escritas à mão dos componentes KDE (templates, SVGs, metadados).
- `generator/`: biblioteca e CLI de geração, incluindo os validadores.
- `build/`: artefatos gerados, por modo. Não versionado.
- `scripts/`: diagnóstico, backup, instalação, modo e restauração.
- `editor/`: aplicativo editor do tema.
- `vitral/`: Vitral, o gerenciador de arquivos do tema, em C++ com KDE Frameworks (ADR 0014).
- `tests/`: testes automatizados.
- `docs/`: arquitetura, design, componentes, editor, instalação, desenvolvimento e suporte.

Existem hoje `palette/`, `src/`, `vendor/`, `generator/`, `scripts/`, `editor/`, `vitral/`, `tests/` e `docs/`; `build/` é criado por `make build`.

## Estado de implementação
Consulte `CHANGELOG.md` e `docs/implementation-status.md`. O esquema de cores e o tema do Plasma foram testados no Plasma real (`docs/compatibility.md`). Não presuma que recursos descritos nas especificações já estejam implementados.

## Desenvolvimento
Leia `AGENTS.md`, `DEFINITION_OF_DONE.md` e `docs/development.md` antes de contribuir.

```sh
make check      # lint, formatação, tipos, testes e validação dos tokens
make build      # gera build/glass/ e build/solid/ (não instala nada)
make contrast   # tabela de contraste por modo
make doctor     # diagnóstico do ambiente para o instalador (só leitura)
```

Instalação: `docs/installation.md`.

Requer Python 3.11 ou superior, sem dependências externas para o núcleo. Ruff, mypy e pytest são usados nas verificações.

## Segurança
A fase de desenvolvimento não deve instalar dependências, aplicar temas ou modificar configurações pessoais sem autorização. O instalador mostra o plano, pede confirmação, cria backup verificável e permite desinstalar e restaurar (`docs/installation.md`).
