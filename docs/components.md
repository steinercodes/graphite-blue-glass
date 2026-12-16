# Componentes do tema

> Estado em 2026-12-15. Os componentes gerados estão declarados em `src/components.toml`. O esquema de cores e o tema do Plasma foram aplicados em testes autorizados. Os mecanismos listados vêm dos formatos do KDE e de suas aplicações. Cada um precisa ser confirmado no ambiente de referência antes de constar em `compatibility.md`.

## Escopo inicial

| Componente | Afeta | Mecanismo | Solid | Glass | Estado |
|---|---|---|---|---|---|
| Esquema de cores | Aplicações KDE/Qt, decoração Breeze, base para GTK | Arquivo `.colors` (KColorScheme) | Opaco | Opaco nos aplicativos (o Breeze ignora o alfa, ver `compatibility.md`) | Gerado; testado no Plasma |
| Tema do Plasma | Painel, menus e popups do Plasma, dicas, widgets | `desktoptheme`: molduras SVG nas variantes widgets, opaque, solid e translucent, mais `colors`, `plasmarc` e `metadata.json` | Todas as variantes opacas | variante translucent com a opacidade do nível Glass e máscara de blur | Gerado; aplicado e testado (`compatibility.md`) |
| Decoração de janela | Barra de título e bordas | Breeze com as cores do esquema (ADR 0006); título à esquerda, botões grandes, sem borda e com contorno, por `decoration apply` | Opaca | Opaca | `installer/decoration.kconfig`, gravado em `breezerc` e `kwinrc`, não instalado |
| Dolphin | Barra de ferramentas, barra de status e visualização em ícones | Opções do próprio Dolphin no `dolphinrc`, por `dolphin apply`; desenho dos widgets pelo estilo Kvantum | Opaco | Translúcido com blur, pelo Kvantum | `installer/dolphin.kconfig`, gravado em `dolphinrc`, não instalado |
| Esquema do Konsole | Área do terminal | `.colorscheme` com opacidade e blur próprios, mais o perfil `<Id>.profile` (`Obsidiana.profile`, `Brasa.profile`) | Opaco | Opacidade do nível Glass, a validar | Gerado; instalável; não aplicado |
| Estilo Kvantum | Aplicações Qt Widgets | Tema Kvantum gerado (SVG e `.kvconfig`), aplicado por `style apply` | Opaco | Janelas e vistas com o alfa do nível de Glass, blur e menus translúcidos | `themes/<Id><Modo>/Kvantum/` (ADR 0012) |
| Ícones | Pastas do usuário e lixeira | Tema `<Id>`, herda o Breeze Dark | Igual | Igual | `icons/<Id>/` (ADR 0012) |
| Papel de parede | "Noite na serra": serra nevada à noite sobre um lago, com brilho violeta no vale | Pacote de imagens do Plasma com PNG de 2560×1080 e 5120×2160, desenhados no build de um SVG só com cores da paleta; `wallpaper apply` nas áreas de trabalho e na tela de bloqueio (ADR 0015) | Igual | Igual | Gerado e testado; desenho em avaliação pelo usuário; falta o uso no desktop |
| Cursores | Os 45 cursores do Breeze que os aplicativos usam (o resto herda o Breeze) e os 68 apelidos, em desenho minimalista: escuros com contorno branco, mãos claras; a mão de apontar ergue o dedo do meio | SVGs para o KWin (`cursors_scalable/`) e XCursor convertido pelo `kcursorgen`; `cursors apply` (ADR 0015) | Igual | Igual | SVGs gerados e testados; o XCursor depende do `xorg-xcursorgen` |
| Tela de abertura | O céu noturno do papel de parede, o nome do tema e uma linha de progresso pelas etapas do login | `contents/splash/Splash.qml` do tema global, gerado dos tokens; `splash apply` (ADR 0016) | Igual nos dois modos | Igual nos dois modos | Gerada e testada (`ksplashqml` sem tela, `qmllint`, progresso no `qml`); falta o uso no desktop |
| Tela de login | Papel de parede "Noite na serra", relógio grande, cartão de vidro com foto, nome e senha; sessão, teclado e energia embaixo | Tema do SDDM gerado dos tokens (`src/sddm/`), instalado no sistema por `scripts/matiz-system` (ADR 0016) | Cartão opaco | Cartão de vidro (desfoque do papel de parede) | Gerado e testado (fluxo de login simulado, `qmllint`, greeter real em modo de teste); falta a aprovação do visual e a troca do gerenciador |
| Tema global e layout | Barra superior, dock, lançador (tecla Meta) e widgets da área de trabalho; agrupa esquema, tema do Plasma e decoração | Pacote look-and-feel com `defaults` e script de layout da API de scripts do Plasma 6, mais o ícone do lançador (ADR 0008) | Variante Solid | Variante Glass (mesmo layout) | Gerado; aplicado no desktop em 2026-12-15 (`compatibility.md`) |
| Widgets QML | Barra superior (Locais, Sistema, áreas de trabalho, data e hora), cartões da área de trabalho (relógio, player, Sistema, Rede, Clima) e dock | Plasmoids `org.graphiteblue.*` em QML, com estilo gerado dos tokens (`[[bundle]]`), instalados com o tema global (ADR 0011) | Mesmo widget; o fundo do cartão vem do tema do Plasma | Idem | Gerados; lint, views e `plasmawindowed --smoke-test` sem erros; ainda não aplicados no desktop |

Componente auxiliar: prévia em SVG (`build/<tema>/glass/preview/` e `build/<tema>/solid/preview/`), gerada dos mesmos tokens, para revisão visual. Ela não substitui a validação no Plasma.

## Fora do escopo inicial, a decidir
- Ícones fora das pastas e da lixeira. Os demais ícones vêm do Breeze Dark; um conjunto completo próprio é um projeto à parte.
- O desenho da tela de bloqueio (que já recebe o papel de parede e as cores). Um defeito nela pode deixar a sessão bloqueada sem saída (ADR 0016).
- Aplicações GTK, Electron e libadwaita: dependem da sincronização de cores do KDE e respeitam os ajustes apenas em parte (ver `compatibility.md`).

## Regras
- Todo valor visual vem de `themes/<tema>/tokens.toml` (`<Id>` nas tabelas é o id do tema, ADR 0018). Os templates em `src/` referenciam tokens, nunca valores literais.
- Glass e Solid compartilham geometria e hierarquia. A única diferença é o material das superfícies do shell do Plasma.
- O layout (painéis e widgets) é descrito por `[layout]` nos tokens e aplicado só por `matiz-install layout apply` (ADR 0008).
- Widgets QML separam a view (só QtQuick, dados por propriedades) do `main.qml` que liga a view ao Plasma. Cores, raios e fontes vêm do `Style.qml` gerado; nenhum valor visual fica escrito nas views (ADR 0011).
- Molduras do tema do Plasma são geradas por `generator/matiz/frames.py` a partir de `src/plasma/frames.toml`. Elementos que o tema não fornece vêm do Breeze padrão e seguem as cores do tema pelo arquivo `colors`.
- A área de conteúdo do Dolphin e a área de texto do Konsole permanecem legíveis em Glass. No Konsole, a transparência se concentra na periferia. No Dolphin, a translucidez vem do Kvantum, com o alfa do nível de Glass (ADR 0012); com o Breeze, ele fica opaco (`compatibility.md`).
