# Compatibilidade

## Ambiente de referência
- CachyOS
- KDE Plasma 6.8.4
- Wayland
- Qt 6.12.1
- KDE Frameworks 6.33.0
- Dolphin 26.12.0
- Konsole 26.12.0

### Verificação do ambiente (2026-12-15)
Versões lidas na máquina de referência com comandos somente leitura. Isso confirma o ambiente, não a compatibilidade de nenhum componente do tema.

| Item | Comando | Resultado |
|---|---|---|
| Distribuição | `/etc/os-release` | CachyOS |
| Plasma | `plasmashell --version` | 6.8.4 |
| Sessão | `$XDG_SESSION_TYPE` | wayland |
| Qt | `qtpaths --qt-version` | 6.12.1 |
| KDE Frameworks | `pacman -Q kirigami` | 6.33.0 |
| PySide6 | `import PySide6` | não instalado |
| Dolphin | `dolphin --version` | 26.12.0 |
| Konsole | `konsole --version` | 26.12.0 |
| Kvantum | `pacman -Q kvantum` | não instalado (esperado nesta fase) |

Ainda não verificados: GPU e monitor de referência citados em `AGENTS.md`.

### Teste: Breeze com cabeçalho translúcido (2026-12-15)
Autorizado pelo usuário. Esquema `GraphiteBlueGlass` (nível Glass 1, alfa 209 = 0,82 em `Colors:Header` e `[WM]`) instalado em `~/.local/share/color-schemes` e aplicado com `plasma-apply-colorscheme`. Decoração ativa: Breeze 6.8.4. Pixels medidos em capturas do Spectacle:

| Área | Cor medida | Cor opaca do token | Esperado com alfa 0,82 |
|---|---|---|---|
| Barra de título (Dolphin aberto depois da aplicação) | 28,32,41 | 28,32,42 | cerca de 30,37,48 |
| Barra de ferramentas (Dolphin) | 28,32,42 | 28,32,42 | cerca de 30,37,48 |
| Barra de ferramentas (Konsole aberto antes da aplicação) | 28,32,42 | 28,32,42 | — |

Resultado: neste ambiente, o Breeze não aplicou o alfa do esquema de cores nem no estilo das aplicações nem na decoração. As cores do tema foram aplicadas normalmente.

### Teste: tema do Plasma Glass (2026-12-15)
Autorizado pelo usuário. Tema `GraphiteBlueGlass` (nível 0,4) copiado para `~/.local/share/plasma/desktoptheme/` e aplicado com `plasma-apply-desktoptheme`. Antes, `~/.config/plasmarc` não existia (tema padrão).

Ambiente da sessão, lido com `qdbus6 org.kde.KWin /KWin supportInformation`: composição OpenGL ES com o renderizador `llvmpipe` (software, Mesa). Não é a GPU NVIDIA citada em `AGENTS.md`; as capturas saíram em 1280×800.

| Condição | Painel | Lançador | Leitura |
|---|---|---|---|
| Blur do KWin não carregado (estado da sessão) | 28,32,42 | 28,32,42 | O Plasma usou as variantes opacas, como previsto |
| Blur carregado só na sessão (`loadEffect blur`, sem gravar no `kwinrc`) | 25,33,46 sobre wallpaper 2,37,57 | 25,32,44 | Variante `translucent` ativa; esperado cerca de 25,33,44 com opacidade 0,888 |

Resultado: o tema gerado funciona nos dois caminhos do Plasma (com e sem blur), e a translucidez corresponde à opacidade do nível. O desempenho do blur com `llvmpipe` não foi medido.

### Teste: primeira instalação real pelo instalador (2026-12-15)
Autorizado pelo usuário. Antes, o teste manual foi desfeito com `plasma-apply-colorscheme BreezeDark` e `plasma-apply-desktoptheme default`, apagando as cópias manuais e o `~/.config/plasmarc` criado por ele. Depois: `scripts/gbg-install install --dry-run` e `scripts/gbg-install install --yes` (commit `9d1dee3`).

| Verificação | Resultado |
|---|---|
| Plano | 43 arquivos a criar, backup de 13 configurações, 3 passos na sessão |
| Backup `20261215-110237-823999` | 9 dos 13 arquivos existiam; `kdeglobals` da cópia com `ColorScheme=BreezeDark` |
| Registro | Anterior: BreezeDark, `default`, sem perfil do Konsole. Pastas criadas: só `plasma/desktoptheme` e as dos dois temas |
| Sessão | `status`: esquema e tema GraphiteBlueGlass, perfil `GraphiteBlue.profile` (`konsole --list-profiles` lista `GraphiteBlue`). Captura: lançador e painel com o tema aplicado |
| `doctor` depois | tudo ok; aviso de blur do KWin desligado (sessão reiniciada desde o teste anterior) |

Não testados no desktop: `mode`, `restore`, `uninstall` e a releitura de um tema regenerado.

### Layout da área de trabalho (`layout apply`), 2026-12-15
Plasma 6.8.4, Wayland, sessão em 1280x800. Autorizado pelo usuário. Commit `1896af6`. Antes, `install --component color-scheme --component plasma-theme --component konsole --component global-theme` criou 7 arquivos e não mudou os 43 existentes.

| Verificação | Resultado |
|---|---|
| Backup `20261215-134943-924813` | `plasma-org.kde.plasma.desktop-appletsrc` e `plasmashellrc` antes do layout, registrado como ponto de retorno |
| Barra superior | Kickoff com o ícone do prisma e "Aplicativos", nome do app ativo, bandeja, relógio "ter., 15 de dez. 10:49" (`dateDisplayFormat` gravado como número e aceito) |
| Seletor de áreas de trabalho | Não aparece com uma só área de trabalho (comportamento do Plasma) |
| Dock | Flutuante, centralizado, ajustado ao conteúdo (`lengthMode = "fit"` aceito), `dodgewindows`. Atalhos: Arquivos, Firefox, Konsole, Kate, Configurações; o Elisa, não instalado, foi ignorado |
| Tecla Meta | `kglobalshortcutsrc`: `activate widget 26=Alt+F1` no "Lançador de aplicativos" (Kickoff); o dock não recebeu atalho |
| Área de trabalho | Relógio grande e player à esquerda; Sistema, Rede e Clima à direita; wallpaper mantido |
| Monitores do sistema | **Vazios logo depois do script**: o log mostra `FullRepresentation.qml: Cannot read property 'fullRepresentation' of null` (`faceController` nulo). Depois de `systemctl --user restart plasma-plasmashell.service` (autorizado), carregaram: grade com três anéis (CPU, memória, disco; grupo `org.kde.ksysguard.facegrid/General` aceito) e gráfico da rede. Por isso `layout apply` passou a reiniciar o Plasma no fim |
| Player sem mídia | Mostra o ícone grande de "parado" do Plasma |
| Clima | Pede a cidade (comportamento esperado) |

Não testados no desktop: `layout dock`, `layout revert` e o reinício automático depois do `layout apply`.

### Paleta da referência 2 e fontes, 2026-12-15
Autorizado pelo usuário. Commits `7d0d4d9` (paleta) e seguinte (fontes).

| Verificação | Resultado |
|---|---|
| `install` com a paleta nova | 39 arquivos atualizados; esquema de cores e tema do Plasma reaplicados passando pelo Solid. Captura: prisma e traço do app ativo no dock em violeta, barra e dock em `#11121A`, widgets em cartões escuros |
| `install --component ... --component fonts` | 6 arquivos criados em `~/.local/share/fonts/GraphiteBlue/`, perfil do Konsole atualizado com `Font=JetBrains Mono,10,...`, `fc-cache -f` executado |
| `fc-list` / `fc-match` | "Inter Variable" e "JetBrains Mono" resolvem para os arquivos instalados |


### Fontes globais (`fonts apply`), 2026-12-15
Autorizado pelo usuário.

| Verificação | Resultado |
|---|---|
| `kdeglobals` depois | `font`, `menuFont`, `toolBarFont` = `Inter Variable,10,...`; `smallestReadableFont` = `Inter Variable,8,...`; `fixed` = `JetBrains Mono,10,...`; `[WM] activeFont` = `Inter Variable,10,...,500,...`. Antes, as seis chaves estavam ausentes (padrão do sistema), e isso ficou registrado para `fonts revert` |
| Apps abertos | Não mudaram, nem com `KGlobalSettings.notifyChange` nem com `KDEPlatformTheme.refreshFonts`: um processo Qt só conhece as fontes que existiam quando abriu |
| Processo Qt novo | `qml6` com `QT_QPA_PLATFORMTHEME=kde`: fonte padrão "Inter Variable"; "JetBrains Mono" resolvida |
| Plasma reiniciado (autorizado) | Barra superior, relógio, data e widgets em Inter |
| Barras de título | Dependem do KWin, que só muda ao sair e entrar na sessão |

### Widgets QML próprios, 2026-12-15
Plasma 6.8.4, Wayland, sessão em 1280x800. Autorizado pelo usuário. Commits `cf6930e`, `86ce02b` e `baa9737`.

| Verificação | Resultado |
|---|---|
| Registro do instalador | O `install` da paleta nova tinha apagado o ponto de retorno do layout. Corrigido no código (`86ce02b`), e o registro foi reparado com o backup `20261215-134943-924813` ("antes de aplicar o layout") |
| `install` | 66 arquivos criados (os oito widgets em `~/.local/share/plasma/plasmoids/`) e 2 atualizados |
| `knownWidgetTypes` | Os widgets recém-instalados já aparecem, sem reiniciar o Plasma |
| Primeiro `layout apply` (ainda com reinício) | Widgets carregados, mas empilhados no canto no tamanho padrão: o reinício veio antes de o Plasma gravar as posições |
| Uma chamada só | Posições gravadas, mas os widgets da esquerda desviaram dos removidos (x 240 e 208 em vez de 48): o Plasma só descarta os removidos quando o script termina. A API ignora `widget.geometry = ...` |
| Duas chamadas (limpeza e layout), sem reinício | Posições exatas: esquerda x 48, direita x 944. `layout apply` passou a fazer isso (`baa9737`) |
| Barra superior | Aplicativos, Locais, Sistema, pílula "1•" no centro, bandeja, "Ter, 15 de Dez" e a hora em negrito |
| Sistema e Rede | Dados ao vivo sem reiniciar o Plasma (CPU, memória, disco; "Conexão cabeada 1", taxas e gráfico) |
| Player sem mídia | "Nada tocando", com os controles desabilitados |
| Log do plasmashell | Nenhum erro de `org.graphiteblue` |

Não testados no desktop: os popups Locais, Sistema e calendário abertos, a troca de área de trabalho com mais de uma área e o player com mídia tocando.

### Clima, dock, área útil e decoração, 2026-12-15
Plasma 6.8.4, Breeze 6.8.4, Wayland, sessão em 1280x800. Autorizado pelo usuário. Commits `555507c`, `85e239b` e `1936ccb`.

| Verificação | Resultado |
|---|---|
| `install` | 31 arquivos criados (Clima, dock e `Card.qml` nos pacotes) e 50 atualizados; o ponto de retorno do layout foi mantido |
| Primeiro `layout apply` | Dock próprio com cartões tingidos e traço violeta no app ativo. O player ficou com 128 px em vez de 144 e deslocado: o script calculava na tela inteira |
| Área útil | `_NET_WORKAREA` = 0, 36, 1280, 764: só a barra superior reserva espaço; o dock em "esquivar" não. O `desktopcontainment` posiciona os widgets a partir desse canto |
| `layout apply` corrigido (`85e239b`) | Esquerda x 48, y 336 e 496; direita x 928, y 48, 208 e 384 (coordenadas da área útil), todos com o tamanho planejado |
| Código QML novo | O plasmashell só carregou o `WeatherView.qml` novo, e o espaçamento novo dos cartões, depois de reiniciado (autorizado); as posições não mudaram |
| `decoration apply` | Título à esquerda, botões grandes, sem borda e com contorno. Barra de título de 28 px (padrão) para 33 px, medida no screenshot |

### Dolphin, 2026-12-15
Dolphin 26.12.0, Breeze 6.8.4, KDE Frameworks 6.33. Só leitura de arquivos do sistema; nada foi aplicado.

| Verificação | Resultado |
|---|---|
| Opções do Dolphin | `/usr/share/config.kcfg/dolphin_*settings.kcfg`: `ShowStatusBar` (Small, FullWidth, Disabled), `MaximumTextLines` em `[IconsMode]`. Os tokens `dolphin.*` usam esses nomes |
| Barra de ferramentas | O KXmlGui 6.33 lê `ToolButtonStyle` do grupo `[MainWindow][Toolbar mainToolBar]` do `dolphinrc`. O `kwriteconfig6` e o `kreadconfig6` gravam e leem esse grupo com um `--group` por nível (conferido num arquivo temporário) |
| Translucidez | O plugin de estilo `breeze6.so` não tem opção de translucidez para o Dolphin nem para menus (nenhuma chave como `TransparentDolphinView` ou `MenuOpacity`). Somado à medição de 2026-12-15 (o Breeze ignora o alfa do esquema), o Dolphin fica opaco nos dois modos. O caminho seria um estilo Kvantum, fora do escopo atual (ADR 0006) |
| Barra de ferramentas personalizada | A disposição dos botões fica no `dolphinui.rc` embutido e compactado no binário. Uma cópia local sobrescreveria as atualizações do Dolphin, então não foi adotada |

## Política de suporte
O ambiente acima é referência de desenvolvimento. Não implica suporte automático a outras versões ou distribuições.

Para cada componente, registrar:
- versão testada;
- sessão Wayland/X11;
- mecanismo utilizado;
- resultado visual/funcional;
- limitações conhecidas.

## Limitações esperadas a validar
- Kvantum afeta aplicações Qt Widgets compatíveis; não presumir que Kirigami/QtQuick adote o mesmo estilo.
- GTK4/libadwaita e aplicações Electron podem não respeitar todas as cores/transparências.
- Blur depende do compositor, configuração e suporte da aplicação.
- Dolphin não possui um mecanismo único de tema que controle todos os seus elementos.
- Mudanças em decoração ou estilo podem exigir reabrir aplicações.
- Não prometer cantos inferiores arredondados ou efeitos KWin não suportados nativamente.

Atualizar esta página somente com evidências verificadas.
