# Componentes do tema

> Planejamento. O esquema de cores e o esquema do Konsole já são gerados (`src/components.toml`), mas nenhum componente foi aplicado ou validado no Plasma. Os mecanismos listados vêm dos formatos do KDE e de suas aplicações. Cada um precisa ser confirmado no ambiente de referência antes de constar em `compatibility.md`.

## Escopo inicial

| Componente | Afeta | Mecanismo | Solid | Glass |
|---|---|---|---|---|
| Esquema de cores | Aplicações KDE/Qt, base para GTK; com o Breeze, também barra de título e cabeçalho | Arquivo `.colors` (KColorScheme) | Cores opacas (alfa 255) | Cabeçalho e barra de título com alfa do nível Glass; as demais cores são opacas |
| Tema do Plasma | Painel, menus, widgets, diálogos do shell | Tema em SVG (`desktoptheme`), com variantes para superfícies translúcidas e opacas | Superfícies opacas | Superfícies translúcidas com blur do KWin, a validar |
| Estilo Kvantum | Aplicações Qt Widgets (Dolphin, interface do Konsole) | Tema Kvantum (SVG + `.kvconfig`) | Janelas opacas | Translucidez e blur das janelas pelo Kvantum, a validar no Wayland |
| Decoração de janela | Barra de título e bordas | Aurorae (SVG + `themerc`), ADR 0005 | Opaca | Translucidez pelo Aurorae, a validar; sem promessa de cantos inferiores arredondados |
| Esquema do Konsole | Área do terminal | `.colorscheme` com opacidade e blur próprios | Opaco | Opacidade leve, a validar com blur no Wayland |
| Pacote de tema global | Agrupa os componentes acima | Pacote look-and-feel | Variante Solid | Variante Glass |

Componente auxiliar: prévia em SVG (`build/glass/preview/` e `build/solid/preview/`), gerada dos mesmos tokens, para revisão visual. Ela não substitui a validação no Plasma.

## Fora do escopo inicial, a decidir
- Tema de ícones e cursores. A proposta é recomendar temas existentes compatíveis, porque um conjunto próprio é um projeto à parte.
- Tela de login (SDDM), splash e tela de bloqueio. Exigem permissões de sistema (SDDM) ou têm impacto menor.
- Aplicações GTK, Electron e libadwaita: dependem da sincronização de cores do KDE e respeitam os ajustes apenas em parte (ver `compatibility.md`).

## Regras
- Todo valor visual vem de `palette/tokens.toml`. Os templates em `src/` referenciam tokens, nunca valores literais.
- Glass e Solid compartilham geometria e hierarquia. A única diferença é o material das superfícies.
- A área de conteúdo do Dolphin e a área de texto do Konsole permanecem legíveis em Glass. A transparência se concentra na periferia.
