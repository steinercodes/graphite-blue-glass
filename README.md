# Graphite Blue Glass

Sistema visual modular para KDE Plasma, com duas apresentações — **Glass** e **Solid** — construídas a partir de um conjunto central de tokens, e um aplicativo editor para ajustar o tema com prévia e validação.

> Estado: especificação inicial. Não representa uma versão instalada ou pronta para uso.

## Objetivos
- Identidade escura, sofisticada e minimalista.
- Mineral Blue como acento principal, com lavanda discreta.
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

## Estrutura prevista
Definida no ADR 0003 (`docs/decisions/0003-repository-layout.md`):

- `palette/`: tokens e metadados do sistema visual.
- `src/`: fontes escritas à mão dos componentes KDE (templates, SVGs, metadados).
- `generator/`: biblioteca e CLI de geração, incluindo os validadores.
- `build/`: artefatos gerados, por modo. Não versionado.
- `scripts/`: diagnóstico, backup, instalação, modo e restauração.
- `editor/`: aplicativo editor do tema.
- `tests/`: testes automatizados.
- `docs/`: arquitetura, design, componentes, editor, instalação, desenvolvimento e suporte.

Hoje apenas `docs/` existe. Os demais diretórios ainda não foram criados.

## Estado de implementação
Consulte `CHANGELOG.md` e `docs/implementation-status.md`. Ainda não há relatórios de validação. Não presuma que recursos descritos nas especificações já estejam implementados.

## Desenvolvimento
Leia `AGENTS.md`, `DEFINITION_OF_DONE.md` e `docs/development.md` antes de contribuir.

## Segurança
A fase de desenvolvimento não deve instalar dependências, aplicar temas ou modificar configurações pessoais. A instalação futura deverá apresentar prévia, criar backup e permitir restauração.
