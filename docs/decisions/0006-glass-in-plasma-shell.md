# ADR 0006 — Glass no shell do Plasma e decoração Breeze

- Status: Aceito (2026-12-15). Substitui o ADR 0005. A parte sobre aplicativos opacos e o Kvantum fora do escopo foi substituída pelo ADR 0012.
- Contexto:
  - O teste real (`docs/compatibility.md`) mostrou que o Breeze 6.8.4 ignora o alfa do esquema de cores. Janelas de aplicativos translúcidas exigiriam Kvantum e uma decoração com translucidez própria (Aurorae).
  - O usuário pediu para evitar o Aurorae, por desempenho, e para que a transparência seja regulada pelo software.
- Decisão:
  - A decoração de janela é a Breeze, com as cores do esquema de cores do tema. Sem Aurorae e sem botões personalizados.
  - O Glass se aplica ao shell do Plasma: painel, menus e popups do Plasma, dicas e widgets da área de trabalho. Essas superfícies vêm do tema do Plasma gerado (`desktoptheme`), com blur do KWin.
  - Aplicativos ficam opacos (Breeze). O Kvantum continua aprovado como opção futura, mas fora do escopo atual.
  - A intensidade do Glass é um único nível (`modes.glass.level`), regulado pelo editor: alterar o nível regenera o tema, e o instalador o reaplica.
- Consequências:
  - Desempenho próximo ao do Breeze: só o shell usa blur.
  - Glass e Solid diferem só nas superfícies do shell; nos aplicativos, os dois modos são iguais.
  - A barra de título não é translúcida.
- Ajustes do Breeze (2026-12-15): para chegar perto da referência 2 (ADR 0009), `decoration apply` muda só opções do próprio Breeze e do KWin, a partir dos tokens `decoration.*`: título à esquerda, botões grandes (a altura da barra de título acompanha o tamanho dos botões), borda `None` com o contorno de 1 px. O raio dos cantos e o ícone do app num quadrado tingido não são configuráveis no Breeze 6.8.4 e ficam como diferença conhecida.
