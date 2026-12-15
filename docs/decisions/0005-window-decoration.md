# ADR 0005 — Decoração de janela com Aurorae

- Status: Substituído pelo ADR 0006 (2026-12-15). Antes: aceito, após reavaliação. A hipótese de que o Breeze aplicaria translucidez a partir do alfa do esquema de cores foi testada no ambiente de referência e não se confirmou (`docs/compatibility.md`). O Breeze segue como alternativa opaca, mais leve.
- Contexto: as referências visuais (`docs/design-system.md`) pedem barra de título integrada ao conteúdo, botões circulares em cores suaves, cantos arredondados e, no modo Glass, translucidez leve. As opções avaliadas foram:
  1. **Aurorae:** motor de decoração do próprio KWin, com temas em SVG e `themerc`.
  2. **Breeze com as cores do tema:** nativo e rápido, mas sem controle sobre a forma dos botões e a geometria.
  3. **Decorações de terceiros compiladas:** exigem recompilação a cada versão do KWin, o que viola a regra 4 do `AGENTS.md`.
- Decisão: usar Aurorae, com o SVG e o `themerc` gerados a partir dos tokens, em variantes Glass e Solid.
- Consequências:
  - Forma dos botões, raios e cores passam a vir dos tokens.
  - O Aurorae é renderizado via QML e pode ser mais pesado que o Breeze. Desempenho, translucidez e blur no Wayland precisam ser medidos no ambiente de referência antes de constar em `docs/compatibility.md`.
  - Os cantos inferiores arredondados continuam sem garantia.
  - Se a validação real reprovar o Aurorae, a alternativa documentada é o Breeze com as cores do esquema, sem botões personalizados.
