# ADR 0009 — Direção visual da referência 2

- Status: Aceito (2026-12-15).
- Contexto: depois de aplicar o layout da etapa 2, o usuário enviou uma referência de área de trabalho completa e pediu para segui-la "incluindo as cores, bordas, espaçamentos", "nesse nível de detalhe e fluidez". A paleta anterior (Mineral Blue, acentos dessaturados) e a regra "evitar saturação" do rascunho original não combinam com a referência.
- Decisão:
  - A paleta passa a ser a medida na referência: grafites `#0F1119` a `#383A42`, texto `#F2F3F3` e `#C3C8E0`, e acentos violeta, ciano, verde, laranja, rosa, amarelo e vermelho (`docs/design-system.md`).
  - Violeta é o acento de estado. Os outros matizes formam o grupo `color.tint`, para ícones, cartões do dock e gráficos.
  - Novos papéis: `surface.panel` (barra e dock), `surface.card` (widgets), `surface.card_raised`, `surface.input`, `surface.active` e `text.muted`, cada um com regras de contraste.
  - O contraste continua obrigatório, e a referência é ajustada onde não passa (`muted`, `red`, seleção do Qt). As diferenças ficam documentadas em `design-system.md`.
  - O que o Plasma e o Breeze não desenham como na referência vai para componentes próprios, por etapas: os widgets da área de trabalho e a barra superior em QML (etapa 3), o dock com cartões tingidos e a barra de título com o ícone do app.
- Consequências:
  - O nome do projeto continua Graphite Blue; o azul fica no ciano e no azul dos tipos de arquivo e do terminal.
  - Os matizes coincidem com os da paleta Dracula (MIT). Só os valores de cor são usados.
  - As fontes da referência não estão instaladas e não são instaladas pelo projeto (`AGENTS.md`).
