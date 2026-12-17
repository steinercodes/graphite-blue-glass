# Instalação e ciclo de vida

> Implementado em `scripts/matiz_install/` (atalho: `scripts/matiz-install`). Testado com um HOME temporário e um KDE simulado (`tests/test_installer.py`, `tests/test_layout_installer.py`). A primeira instalação real foi feita em 2026-12-15 (`compatibility.md`); `mode`, `restore`, `uninstall` e os comandos `layout` ainda não foram usados no desktop. Decisões de projeto: ADR 0007 (instalador) e ADR 0008 (layout).

## Uso
Gere os artefatos e confira o ambiente antes de instalar:

```sh
make build
scripts/matiz-install doctor            # diagnóstico, só leitura
scripts/matiz-install install --dry-run # mostra o plano, não altera nada
scripts/matiz-install install           # mostra o plano e pede confirmação
```

| Operação | O que faz |
|---|---|
| `doctor` | Diagnóstico somente leitura: desktop, sessão, versão do Plasma, ferramentas, build, links simbólicos nas configurações, registro da instalação, backups e blur do KWin. Sai com 1 se algo impede a instalação |
| `status` | O que está instalado, o que está aplicado agora e quantos backups existem |
| `backup [--list]` | Backup das configurações de aparência e layout, ou a lista dos backups |
| `install [--theme TEMA] [--mode glass\|solid] [--component ID]...` | Instala ou atualiza os arquivos e aplica na sessão. Padrão: o tema instalado (numa instalação nova, `obsidiana`), modo Glass, todos os componentes. Com outro tema, troca de tema (veja Temas, abaixo) |
| `mode glass\|solid` | Troca de modo: reaplica os nomes do outro modo e o perfil do Konsole correspondente |
| `layout apply` | Troca os painéis pela barra superior e pelo dock e põe os widgets na área de trabalho, sem reiniciar o Plasma. Na primeira vez, guarda os painéis atuais num backup |
| `layout dock bottom\|left\|right` | Muda o dock de borda na sessão |
| `layout tray` | Arruma a barra num layout aplicado antes: põe a engrenagem da sessão (bloquear, sair, reiniciar e desligar) na ponta direita, depois do sino, ou a leva para lá; tira a bandeja do Plasma, com os itens dela, e põe no lugar a bandeja do Matiz (apps em segundo plano, área de transferência e KDE Connect) e as configurações rápidas (a pílula com rede, som e energia, no lugar dos ícones separados de rede e de som); põe o sino de notificações depois do relógio, com os avisos na tela, e copia ao relógio a cidade do widget de Clima. Só muda um painel que tenha o relógio do Matiz, e só o que falta. Faz backup antes e reinicia o Plasma; `restore` desse backup traz a barra anterior de volta |
| `layout launcher` | Troca o menu de aplicativos padrão (Kickoff) da barra pelo lançador do Matiz, no mesmo lugar, para layouts aplicados antes dele existir. Faz backup antes e reinicia o Plasma; `restore` desse backup traz o menu de volta |
| `layout revert` | Volta aos painéis guardados antes do primeiro `layout apply` (reinicia o Plasma) |
| `fonts apply` | Usa Inter e JetBrains Mono em todos os aplicativos: grava as chaves de fonte do `kdeglobals` e avisa os apps abertos e o KWin. Na primeira vez, registra os valores atuais |
| `fonts revert` | Volta às fontes registradas antes do primeiro `fonts apply` |
| `decoration apply` | Ajusta a decoração Breeze das janelas: título à esquerda, botões e barra maiores, sem borda e com contorno de 1 px. Grava no `breezerc` e no `kwinrc` e pede ao KWin que releia. Na primeira vez, registra os valores atuais |
| `decoration revert` | Volta à decoração registrada antes do primeiro `decoration apply` |
| `dolphin apply` | Ajusta o Dolphin: barra de ferramentas só com ícones, barra de status na largura toda (com o espaço livre), ícones de 48 px e até duas linhas no nome dos arquivos na visualização em ícones. Grava no `dolphinrc`; vale ao reabrir as janelas do Dolphin. Na primeira vez, registra os valores atuais |
| `dolphin revert` | Volta aos ajustes do Dolphin registrados antes do primeiro `dolphin apply` |
| `style apply` | Usa o estilo Kvantum do modo e os ícones de pastas do tema em todos os aplicativos Qt. Precisa do pacote `kvantum` e dos componentes `kvantum` e `icons`. Vale ao reabrir os aplicativos. Na primeira vez, registra os valores atuais |
| `style revert` | Volta ao estilo e aos ícones registrados antes do primeiro `style apply` |
| `vitral apply` | Torna o Vitral o gerenciador de arquivos padrão: pastas abertas por outros aplicativos e o "mostrar na pasta" (D-Bus `org.freedesktop.FileManager1`). Precisa do Vitral instalado (`make vitral vitral-install`) e do componente `vitral`. Na primeira vez, registra o padrão atual |
| `vitral revert` | Volta ao gerenciador de arquivos registrado antes do primeiro `vitral apply` e remove o serviço D-Bus do Vitral |
| `wallpaper apply` | Usa o papel de parede do tema ("Noite na serra") em todas as áreas de trabalho e na tela de bloqueio. Precisa do componente `wallpaper`. Na primeira vez, registra o papel de parede de cada área de trabalho |
| `wallpaper revert` | Volta ao papel de parede registrado de cada área de trabalho e da tela de bloqueio |
| `cursors apply` | Usa os cursores do tema, com o `plasma-apply-cursortheme`. Precisa do componente `cursors`. Na primeira vez, registra o tema de cursores atual |
| `cursors revert` | Volta ao tema de cursores registrado antes do primeiro `cursors apply` |
| `splash apply` | Usa a tela de abertura do tema do modo (aparece no próximo login). Precisa do componente `global-theme` e do `ksplashqml`. Na primeira vez, registra a tela de abertura atual, inclusive "nenhuma" |
| `splash revert` | Volta à tela de abertura registrada antes do primeiro `splash apply` |
| `restore [ID]` | Restaura um backup (padrão: o mais recente) |
| `uninstall` | Volta ao que estava aplicado antes da instalação e remove os arquivos instalados |

`install`, `mode`, `layout apply|dock|revert`, `fonts apply|revert`, `decoration apply|revert`, `dolphin apply|revert`, `style apply|revert`, `vitral apply|revert`, `wallpaper apply|revert`, `cursors apply|revert`, `splash apply|revert`, `restore` e `uninstall` aceitam `--dry-run` (mostra o plano e para) e `--yes` (não pergunta). Fora de um terminal, sem `--yes`, a operação é recusada. Códigos de saída: 0 sucesso ou simulação; 1 recusado, cancelado ou falhou; 2 uso incorreto.

## Temas
O build tem todos os temas de `themes/` (`build/<tema>/`, ADR 0018): hoje o `obsidiana` e o `brasa`. Os nomes instalados seguem o id do tema (`<Id>` nas tabelas abaixo: `Obsidiana`, `Brasa`); a pasta das fontes, os widgets (`org.graphiteblue.*`) e o Vitral são os mesmos para todos.

`install --theme <tema>` com outro tema instalado faz a troca:
- instala os arquivos do tema novo e aplica o esquema de cores, o tema do Plasma e o perfil do Konsole;
- reaplica, com os valores do tema novo, cada conjunto já aplicado: fontes, decoração, Dolphin, estilo, Vitral e tela de abertura;
- troca cursores, papel de parede (áreas de trabalho e tela de bloqueio), ícones, estilo Kvantum, tela de abertura e tema global onde a sessão ainda usa um pacote do tema que sai, mesmo escolhido nas Configurações do Sistema; o que aponta para outra coisa fica;
- só então remove os arquivos do tema anterior. Se a troca parar no meio (falha, Ctrl+C, disco cheio), os arquivos dos dois temas ficam e o registro fica "em andamento" com o tema anterior: `install --theme <novo>` conclui a troca, e `install` ou `mode` voltam ao anterior; os dois reaplicam tudo antes de remover os arquivos do outro;
- não mexe no layout (os widgets passam às cores do tema novo; `layout apply` aplica o arranjo do tema novo) nem nos pontos de volta: `uninstall` e cada `revert` voltam ao que havia antes do primeiro `install` e de cada `apply`.

A troca exige aplicar na sessão (`--no-apply` é recusado). `status` mostra o tema instalado.

Um registro de antes dos temas (sem tema gravado) é o do Graphite Blue, o nome antigo do Obsidiana, que o build não tem mais. `status`, `revert` e `uninstall` funcionam com ele; os comandos que leem o build do tema instalado (`<nome> apply`, `mode`, `layout apply`) pedem `install --mode <modo>`, que troca para o Obsidiana.

## Componentes
| Id | Arquivos em `$XDG_DATA_HOME` (exceto `cursors`) | Aplicação na sessão |
|---|---|---|
| `color-scheme` | `color-schemes/<Id>{Glass,Solid}.colors` | `plasma-apply-colorscheme` |
| `plasma-theme` | `plasma/desktoptheme/<Id>{Glass,Solid}/` | `plasma-apply-desktoptheme` |
| `konsole` | `konsole/<Id>{Glass,Solid}.colorscheme` e `konsole/<Id>.profile` | `DefaultProfile` em `konsolerc`, via `kwriteconfig6`; vale para janelas novas |
| `fonts` | `fonts/GraphiteBlue/`: Inter e JetBrains Mono (fontes variáveis) e suas licenças | `fc-cache -f` na pasta, se existir; o fontconfig também detecta sozinho. Não troca a fonte global do KDE (ADR 0010) |
| `cursors` | `~/.icons/<Id>-cursors/` (no `$HOME`, ver abaixo): SVGs (`cursors_scalable/`, para o KWin no Wayland) e arquivos XCursor (`cursors/`, para aplicativos X11 e GTK 3), com cópias no lugar de links | Nenhuma no `install`; `cursors apply` |
| `wallpaper` | `wallpapers/<Id>/`: pacote de imagens do Plasma com PNG de 2560×1080 e 5120×2160 | Nenhuma no `install`; `wallpaper apply`. Também aparece em Configurações do Sistema > Papel de parede |
| `global-theme` | `plasma/look-and-feel/<Id>{Glass,Solid}/`, os widgets `plasma/plasmoids/org.graphiteblue.*/` e `icons/hicolor/scalable/apps/graphite-blue.svg` | Nenhuma no `install`. O layout só é aplicado por `layout apply`. O tema global também aparece em Configurações do Sistema > Tema global |

Os dois modos são instalados juntos, então trocar de modo não copia temas inteiros. O perfil do Konsole, os widgets e o tema do Vitral (`$XDG_DATA_HOME/vitral/theme.json`, componente `vitral`, ADR 0014) têm o mesmo nome nos dois modos e recebem o conteúdo do modo ativo. Componentes podem ser acrescentados com `install --component`, listando também os que já estão instalados. Por exemplo, numa instalação anterior ao layout: `install --component color-scheme --component plasma-theme --component konsole --component global-theme`. Numa instalação anterior à etapa 7, acrescente `--component cursors --component wallpaper` aos componentes já instalados (o `status` os lista). Para retirar um, use `uninstall` e instale de novo.

## Layout
`layout apply` roda o script do tema global instalado (conferido pelo sha256) no plasmashell, pelo D-Bus. O script:
- troca todos os painéis pela barra superior (lançador, Locais, Sistema, áreas de trabalho, a bandeja do Matiz, as configurações rápidas, data e hora, e o sino) e pelo dock próprio;
- troca na área de trabalho só os widgets de relógio, player, Sistema, Rede e Clima, sejam os próprios (ADR 0011) ou os padrões do Plasma usados antes;
- mantém o wallpaper e os outros widgets.

O instalador roda o script em duas chamadas. A primeira, com `var gbgClearOnly = true;` na frente, só remove os widgets da área de trabalho. A segunda aplica o layout. O Plasma só descarta um widget removido quando o script termina, e um widget novo no mesmo lugar desviaria dele (verificado no Plasma 6.8.4). Cada chamada imprime um marcador, que o instalador confere. O Plasma não é reiniciado: os widgets próprios carregam direto. Antes, o reinício servia ao monitor do sistema padrão, e um reinício logo depois do script perdia as posições dos widgets, ainda não gravadas. Pelas Configurações do Sistema, o script roda numa chamada só, e os widgets podem desviar dos antigos. Se os widgets estiverem bloqueados, ou se os widgets do Matiz não estiverem instalados, o script recusa e nada muda. O Clima pede a cidade na primeira vez: o botão Configurar do cartão abre a busca, que consulta os provedores do Plasma (BBC, DWD, Environment Canada, NOAA, wetter.com).

O lançador da barra é o widget próprio `org.graphiteblue.launcher` (ADR 0011): busca de aplicativos, de páginas das Configurações e na web, com a opção de abrir um endereço digitado (site, pasta ou arquivo), abas com as categorias do menu do sistema e grade de aplicativos, numa janela no centro da tela; a tecla Meta, Alt+F1 e o botão de aplicativos do dock o abrem. Num layout aplicado antes dele, `layout launcher` troca o Kickoff pelo lançador sem recriar a barra e o dock: com o Plasma parado, muda só a linha `plugin=` do widget no `plasma-org.kde.plasma.desktop-appletsrc`. O id do widget fica, e com ele a posição, o atalho global, o ícone e o texto (o lançador lê as mesmas chaves `icon` e `menuLabel`). `layout apply` também o traria, mas recriaria a barra e o dock, e com eles os apps fixos e a cidade do Clima. A API de scripts do Plasma não move um widget de lugar (`Widget::setIndex` é vazio no código do Plasma 6.4.5), por isso a troca é no arquivo.

O ponto de retorno é o backup feito antes do primeiro `layout apply`; aplicar de novo não o troca. `layout revert`, `uninstall` e `restore` desses arquivos param o `plasma-plasmashell.service`, gravam os arquivos e iniciam o serviço de novo, porque o plasmashell grava os painéis que tem em memória ao sair. Antes, o layout atual vai para um novo backup. Sem o serviço ativo, os comandos de layout são recusados.

## Fontes globais
`fonts apply` exige o componente `fonts` instalado e íntegro. Ele grava, com `kwriteconfig6 --notify`, as chaves `font`, `menuFont`, `toolBarFont`, `smallestReadableFont` e `fixed` de `[General]` e `activeFont` de `[WM]` em `kdeglobals`. Os valores vêm de `build/<tema>/<modo>/installer/fonts.kconfig`, gerado dos tokens `typography.*`. Antes, registra os valores atuais, e uma chave ausente fica registrada como ausente. `fonts revert` e `uninstall` gravam de volta esses valores ou removem as chaves que não existiam.

Depois de gravar, o instalador emite com `dbus-send` os mesmos sinais do módulo de fontes das Configurações do Sistema: `org.kde.KDEPlatformTheme.refreshFonts`, que a integração do Plasma escuta, e `org.kde.KGlobalSettings.notifyChange`. Também pede ao KWin, com `qdbus6`, que releia a configuração. Um aplicativo Qt só conhece as fontes que existiam quando ele abriu. Por isso, na primeira vez, os aplicativos abertos só mudam ao reabrir, e os painéis e as barras de título ao sair e entrar na sessão (verificado no Plasma 6.8.4).

## Decoração das janelas
`decoration apply` grava, com `kwriteconfig6 --notify`, `TitleAlignment` e `ButtonSize` de `[Windeco]` e `OutlineEnabled` de `[Common]` em `breezerc`, e `library`, `theme`, `BorderSize` e `BorderSizeAuto` de `[org.kde.kdecoration2]` em `kwinrc`. Os valores vêm de `build/<tema>/<modo>/installer/decoration.kconfig`, gerado dos tokens `decoration.*`. Os nomes são os das opções do Breeze e do KWin 6.8.4 (`/usr/share/config.kcfg/breeze-decoration.kcfg` e `kwindecorationsettings.kcfg`). Como nas fontes, os valores atuais ficam registrados antes, e `decoration revert` e `uninstall` voltam a eles. Depois de gravar, o instalador pede ao KWin, com `qdbus6`, que releia a configuração. As outras chaves de decoração, como os botões de cada lado, não são tocadas.

## Dolphin
`dolphin apply` grava no `dolphinrc`, com `kwriteconfig6 --notify`:
- `ShowStatusBar` de `[General]`;
- `MaximumTextLines`, `IconSize` e `PreviewSize` de `[IconsMode]` (com as prévias ligadas, o padrão, as pastas usam `PreviewSize`);
- `ToolButtonStyle` de `[MainWindow][Toolbar mainToolBar]`, um grupo aninhado (um `--group` por nível).

Os valores vêm de `build/<tema>/<modo>/installer/dolphin.kconfig`, gerado dos tokens `dolphin.*`. Os nomes são os das opções do Dolphin 26.12.0 (`dolphin_generalsettings.kcfg` e `dolphin_iconsmodesettings.kcfg`) e da barra de ferramentas do KXmlGui 6.33.

Como na decoração, os valores atuais ficam registrados antes, e `dolphin revert` e `uninstall` voltam a eles. O revert também desfaz uma mudança que você tenha feito depois no Dolphin, nessas chaves (inclusive o zoom do modo de ícones). As cores do Dolphin vêm do esquema de cores. O desenho dos botões, campos, abas e seleção vem do estilo, em `style apply`.

## Estilo dos aplicativos e ícones
`style apply` grava, com `kwriteconfig6 --notify`:
- `widgetStyle=kvantum` em `[KDE]` do `kdeglobals`;
- `Theme=<Id>` em `[Icons]` do `kdeglobals`;
- `theme=<Id>Glass` ou `<Id>Solid` em `[General]` do `$XDG_CONFIG_HOME/Kvantum/kvantum.kvconfig`. As outras chaves desse arquivo, como temas por aplicativo, não são tocadas.

Os valores vêm de `build/<tema>/<modo>/installer/style.kconfig`. O tema Kvantum fica em `$XDG_DATA_HOME/themes/<Id><Modo>/Kvantum/` (componente `kvantum`) e o de ícones em `$XDG_DATA_HOME/icons/<Id>/` (componente `icons`). Com o `style apply` em uso, `mode glass|solid` também troca o tema do Kvantum.

O pacote `kvantum` precisa estar instalado (no CachyOS: `sudo pacman -S --needed kvantum`); sem o `kvantummanager`, o comando recusa sem mudar nada. O Kvantum 1.1.9 só procura temas do usuário em `~/.local/share/themes`. Com `$XDG_DATA_HOME` em outro lugar, `style apply` recusa e explica. Aplicativos QML/Kirigami não usam o estilo Kvantum. Como nos outros conjuntos, `style revert` e `uninstall` voltam aos valores registrados.

O tema global também pode ser aplicado em Configurações do Sistema > Tema global. Com a opção de layout marcada, o próprio Plasma troca os painéis e volta o wallpaper ao padrão, sem o backup do instalador. Prefira `layout apply`.

## Vitral como gerenciador de arquivos padrão
O programa é instalado à parte, sem sudo: `make vitral vitral-install` compila com o CMake e instala `~/.local/bin/vitral` e `~/.local/share/applications/org.graphiteblue.vitral.desktop`. `make vitral-uninstall` remove exatamente os arquivos que a instalação listou (`build-vitral/install_manifest.txt`), e recusa enquanto o Vitral é o gerenciador padrão (rode `vitral revert` antes: sem o programa, as pastas e o "mostrar na pasta" ficariam sem ninguém para abrir). Com o Vitral aplicado, o `doctor` confere que o programa, o `.desktop` e o serviço D-Bus continuam no lugar. O tema do Vitral vem do componente `vitral` do instalador.

`vitral apply` então:
- grava `inode/directory=org.graphiteblue.vitral.desktop` em `[Default Applications]` do `mimeapps.list`, com `kwriteconfig6 --notify` (a mesma chave que "Aplicativos padrão > Gerenciador de arquivos" das Configurações do Sistema grava);
- cria `$XDG_DATA_HOME/dbus-1/services/org.graphiteblue.vitral.FileManager1.service`, que inicia `vitral --daemon` quando um aplicativo pede `org.freedesktop.FileManager1` e o Vitral não está aberto. O arquivo leva uma linha de marca; um arquivo com esse nome sem a marca não é trocado nem removido. Depois de criar (ou, no revert, remover) o arquivo, pede ao barramento da sessão que releia os serviços (`ReloadConfig`);
- passa o atalho global Meta+E do Dolphin para o Vitral pela interface D-Bus do kglobalaccel (`doRegister` e `setForeignShortcutKeys`, as mesmas da página de atalhos das Configurações do Sistema). No Plasma 6 o serviço de atalhos guarda tudo em memória: editar o `kglobalshortcutsrc` com ele rodando não teria efeito. Os atalhos anteriores dos dois aplicativos ficam no registro; outros atalhos do Dolphin continuam com ele. Se outro aplicativo usa Meta+E, o comando avisa e não força a troca. Sem o `busctl`, o atalho fica como estava.

Os valores vêm de `build/<tema>/<modo>/installer/vitral.kconfig`. O comando recusa, sem mudar nada, se o `vitral` não estiver no PATH, se o `.desktop` não estiver em nenhuma pasta `applications` do XDG ou se o caminho do programa tiver espaços ou aspas (ele vai no `Exec=` do serviço). Como nos outros conjuntos, `vitral revert` e `uninstall` voltam ao padrão anterior; também removem o serviço e as pastas `dbus-1/services` que o apply criou, se ficarem vazias, e devolvem os atalhos (Meta+E volta ao Dolphin; no `kglobalshortcutsrc` ele fica gravado explicitamente, `_launch=Meta+E`, em vez de vir só do `.desktop`).

O Vitral só atende `org.freedesktop.FileManager1` quando é o padrão (ou quando o D-Bus o inicia com `--daemon`). Com o Dolphin ainda como padrão, os pedidos continuam indo para o Dolphin. Por que o serviço do Vitral passa à frente do serviço do Dolphin, em `/usr/share`: ver `compatibility.md`.

## Papel de parede
O papel de parede de cada área de trabalho mora na configuração do plasmashell, que ele mantém em memória. Por isso `wallpaper apply` não edita o arquivo: lê e troca pela API de scripts do Plasma, pelo D-Bus (`evaluateScript`), como o `plasma-apply-wallpaperimage`. O comando:
- lê o plugin (`wallpaperPlugin`) e a imagem do plugin de imagem (`Image`) de cada área de trabalho e os guarda no registro, junto com a imagem da tela de bloqueio (`kscreenlockerrc`, `[Greeter][Wallpaper][org.kde.image][General] Image`);
- põe o plugin de imagem com a pasta do pacote `$XDG_DATA_HOME/wallpapers/<Id>/` em todas as áreas de trabalho, e a mesma imagem na tela de bloqueio, com `kwriteconfig6 --notify`.

Aplicar de novo não troca o ponto de retorno, mas acrescenta o de áreas de trabalho novas (outra tela, outra atividade). `wallpaper revert` e `uninstall` devolvem o plugin e a imagem de cada área de trabalho registrada. Uma imagem que não estava configurada volta vazia, que o plugin de imagem lê como a padrão do Plasma; a chave da tela de bloqueio que não existia é removida. Os scripts imprimem marcadores que o instalador confere; uma resposta inesperada do Plasma é recusada antes de qualquer mudança. Precisa do `qdbus6` e do plasmashell rodando.

O plugin de imagem escolhe, na pasta `contents/images/` do pacote, a imagem mais próxima do tamanho de cada tela. O pacote tem um SVG só (2560×1080), que o QtSvg desenha em qualquer resolução: em telas de outra proporção, o preenchimento padrão (`FillMode` 2, cortar mantendo a proporção) corta as bordas.

## Cursores
`cursors apply` chama `plasma-apply-cursortheme <Id>-cursors`, o mesmo caminho do módulo de cursores das Configurações do Sistema: grava `[Mouse] cursorTheme` no `kcminputrc`, avisa o KWin, que troca o cursor na hora, e põe o tema no ambiente dos aplicativos iniciados depois (`XCURSOR_THEME`). Aplicativos X11 e GTK 3 que já estavam abertos trocam o cursor ao reabrir. O tema anterior fica no registro; `cursors revert` e `uninstall` o reaplicam. Se não havia a chave, reaplicam o padrão do Plasma 6.8.4 (`breeze_cursors`) e removem a chave.

O `plasma-apply-cursortheme` só reconhece temas que tenham arquivos XCursor (`cursors/left_ptr`), por isso o tema traz os dois formatos. Do usuário, ele só procura em `~/.icons` (ou no `XCURSOR_PATH`, se definido), não em `$XDG_DATA_HOME/icons`: verificado no 6.8.4 com um HOME temporário, em que o mesmo tema aparecia em `~/.icons` e sumia em `~/.local/share/icons`. As Configurações usam a mesma lista, e o KDE instala lá os temas de cursor baixados. Por isso o componente `cursors` é o único fora de `$XDG_DATA_HOME`; se o instalador criar a pasta `~/.icons`, o `uninstall` a remove quando ela ficar vazia. O tema herda o Breeze (`Inherits=breeze_cursors`): os dois nomes que não desenhamos (`pirate` e `wayland-cursor`) vêm de lá.

## Tela de abertura
A tela de abertura fica no pacote do tema global de cada modo (`contents/splash/Splash.qml`), instalado pelo componente `global-theme`, mas só é usada depois de `splash apply`. O comando grava `[KSplash] Engine=KSplashQML` e `Theme=<Id><Modo>` no `ksplashrc`. A troca de modo regrava o `Theme`, e `splash revert` e `uninstall` voltam aos valores registrados, inclusive a tela de abertura desligada (`Engine=none`). Se o QML falhar, o `ksplashqml` termina e o login segue sem ela (ADR 0016).

## Pelo editor
O editor (`scripts/matiz-editor`, docs/editor.md) tem a página Aplicar no desktop: os mesmos comandos desta página, com o plano numa janela antes de cada um e a senha de administrador pedida pelo `pkexec` no que é do sistema. Ele instala o tema gerado com as personalizações, em `~/.cache/matiz/build`. `scripts/matiz-install status --json` e `scripts/matiz-system status --json` dão o estado para programas, sem mudar nada.

## Tela de login
O desktop de referência vinha com o Plasma Login Manager 6.8.4, que não aceita temas (ADR 0016). A tela de login do tema é um tema do SDDM (`build/<tema>/<modo>/sddm/<Id>/`), instalado no sistema por um script separado, `scripts/matiz-system`, que precisa de root. O `matiz-install` não mexe no sistema.

| Comando | O que faz |
|---|---|
| `matiz-system install [--theme TEMA] --mode glass\|solid` | Copia o tema para `/usr/share/sddm/themes/<Id>/` e os cursores para `/usr/share/icons/<Id>-cursors/`, e escolhe os dois em `/etc/sddm.conf.d/zz-graphite-blue.conf` (o `zz` faz ele ser lido por último entre os `.conf.d`; um `Current=` em `/etc/sddm.conf` ainda vence, e o `install` avisa). As pastas de outro tema instalado por este script saem depois que a configuração aponta para o novo, menos as que `/etc/sddm.conf` escolhe à mão. O build é lido sem seguir links simbólicos. Não troca o gerenciador de login. Padrão do tema: `obsidiana` |
| `matiz-system enable` | Troca o gerenciador de login atual pelo SDDM, no próximo boot, e registra o anterior em `/var/lib/graphite-blue-glass/display-manager` |
| `matiz-system revert` | Volta ao gerenciador registrado e remove o tema, os cursores e o arquivo de configuração |
| `matiz-system status` | Mostra o gerenciador ativo e o que está instalado |

`install`, `enable` e `revert` aceitam `--dry-run` (sem root) e `--yes`. Uso: `pkexec scripts/matiz-system install --mode glass`, depois `pkexec scripts/matiz-system enable`. Pré-requisito: o pacote `sddm` (0.21). A configuração do pacote do CachyOS, em `/usr/lib/sddm/sddm.conf.d`, fica como está: o SDDM roda em Wayland, com o KWin.

Para ver o tema antes de trocar, numa janela da sessão atual, sem mexer no login: `sddm-greeter-qt6 --test-mode --theme build/obsidiana/glass/sddm/Obsidiana`. No modo de teste não há o serviço do SDDM: a senha não é conferida (o cartão avisa na hora) e os botões de energia não aparecem. Feche a janela para sair.

Antes de trocar o gerenciador, o `enable` abre o tema instalado no greeter, sem tela, como o usuário `sddm`, e recusa a troca se houver qualquer erro.

Se o login gráfico não aparecer depois da troca: Ctrl+Alt+F3, entre com seu usuário e rode `sudo systemctl enable --force plasmalogin.service` e `sudo reboot` (o `--force` troca o `display-manager.service` de uma vez). O `enable` mostra o comando antes de trocar.

O que o tema faz no login (ADR 0016): o cartão aparece em todas as telas, e a que fica ativa recebe o foco; em Wayland o SDDM 0.21 não informa o Caps Lock, e o tema o deduz das letras digitadas; uma senha errada mostra "Senha incorreta" (o texto genérico do PAM é trocado pelo do tema, e um motivo específico, como conta bloqueada, aparece no lugar); a recusa repetida que o SDDM manda não apaga o que já se digita de novo; sem nenhuma sessão instalada, o cartão diz isso em vez de esperar; sem a lista de usuários, o campo de nome já vem com o último que entrou.

Segurança do `matiz-system`: ele roda como root o código deste repositório (`scripts/matiz_install/system.py`); rode-o só de uma cópia sua, que você confere. Ele lê o build sem seguir links simbólicos, recusa arquivos que não são comuns, com mais de um link ou de outro dono, copia tudo para a memória antes de pedir confirmação e grava com permissões fixas (0755/0644), sem depender do umask de quem chama.

Trocar de modo ou de tema no `matiz-install` não muda a tela de login; repita `matiz-system install --theme <tema> --mode <modo>` para isso.

## Garantias
- **Desfazer mesmo quando o anterior sumiu.** Antes de voltar a um valor registrado, o `revert` e o `uninstall` conferem se ele ainda existe na máquina, nas mesmas pastas em que o KDE procura (`$XDG_DATA_HOME`, `$XDG_DATA_DIRS`, `~/.icons`, `~/.config/Kvantum`). O que sumiu (pacote desinstalado, arquivo apagado) volta ao padrão do Plasma, e o plano avisa:
  - esquema de cores: BreezeLight; se nem ele existir, o `uninstall` pede `--force`, como quando não há esquema anterior;
  - tema do Plasma: `default`; perfil do Konsole: o de fábrica;
  - cursores: `breeze_cursors`, com a mesma regra do `plasma-apply-cursortheme` 6.8.4 (tema com `cursors/left_ptr`; do usuário, só em `~/.icons`); sem ele, só a chave é removida;
  - papel de parede: a imagem padrão do plugin de imagem, quando a imagem ou o plugin sumiram; na tela de bloqueio, a chave é removida;
  - ícones, tema do Kvantum e tela de abertura: a chave é removida, e vale o padrão.
- **Plano antes de agir.** Toda operação que altera algo monta o plano inteiro, recusa conflitos antes de qualquer escrita, mostra o plano e pede confirmação.
- **Backup verificável.** A primeira instalação copia as configurações de aparência e layout (`kdeglobals`, `plasmarc`, `plasmashellrc`, `plasma-org.kde.plasma.desktop-appletsrc`, `kwinrc`, `kwinrulesrc`, `kglobalshortcutsrc`, `kcminputrc`, `ksplashrc`, `kscreenlockerrc`, `breezerc`, `konsolerc`, `dolphinrc`). Ficam em `$XDG_STATE_HOME/graphite-blue-glass/backups/<id>/`, com sha256, permissões e a ausência dos arquivos que não existiam. O backup é montado numa pasta temporária e só recebe o nome final completo; um backup corrompido é recusado inteiro.
- **Nada alheio é sobrescrito sem consentimento.** Um arquivo que já existe e não foi instalado pelo projeto exige `--replace-existing`; o original vai para o backup e volta no `uninstall`. Um arquivo instalado e depois editado exige `--force`, e a versão editada vai para o backup.
- **Propriedade por hash.** O registro (`installed.json`) guarda o sha256 de cada arquivo instalado. A remoção só apaga arquivos idênticos ao instalado; os editados são mantidos e informados. Só são apagadas as pastas que o instalador criou, e só se estiverem vazias.
- **À prova de interrupção.** Gravação atômica, trava contra execuções simultâneas e um diário: se a instalação parar no meio, a próxima execução reconhece o que já foi gravado e conclui.
- **Caminhos seguros.** Recusa `..`, caminhos absolutos em registros e backups, e links simbólicos. Arquivos de configuração que são links (por exemplo, dotfiles) bloqueiam a operação antes de qualquer alteração.
- **Sem sudo.** Tudo fica nas pastas XDG do usuário.

## Desinstalar e restaurar
- `uninstall` é cirúrgico. Reaplica o esquema de cores e o tema do Plasma que estavam ativos antes da instalação, devolve o perfil anterior do Konsole (ou apaga a chave, se não havia) e remove os arquivos instalados. Outras mudanças feitas depois em `kdeglobals` ou `konsolerc` são preservadas. Se a reaplicação falhar, nenhum arquivo é removido.
- `uninstall` também volta os painéis ao backup de antes do layout, as fontes às de antes do `fonts apply`, a decoração à de antes do `decoration apply`, o Dolphin aos ajustes de antes do `dolphin apply`, o estilo e os ícones aos de antes do `style apply`, o gerenciador de arquivos ao de antes do `vitral apply`, o papel de parede ao de antes do `wallpaper apply`, os cursores aos de antes do `cursors apply` e a tela de abertura à de antes do `splash apply`, quando foram aplicados.
- `restore` devolve arquivos inteiros. Antes, guarda o estado atual num novo backup, então todo restore pode ser desfeito. Também reaplica o esquema de cores e o tema do Plasma registrados no backup. Se o backup inclui os painéis, o Plasma é parado e iniciado de novo. Atalhos e efeitos do KWin podem exigir sair e entrar na sessão.
- `restore` não mexe no registro do instalador: os conjuntos aplicados (`fonts`, `decoration`, `dolphin`, `style`, `vitral`, `wallpaper`, `cursors`) continuam registrados com os valores de antes do primeiro `apply`. Os atalhos globais (Meta+E) ficam no kglobalaccel, fora dos arquivos do backup, e o serviço D-Bus do Vitral não está no backup. Para voltar ao estado de antes, prefira `<conjunto> revert` ou `uninstall`.
- O instalador nunca apaga backups.

## Limitações conhecidas
- Se um tema do Matiz já estiver aplicado sem ter sido instalado pelo instalador (cópia manual), a instalação é recusada, porque o estado anterior não pode ser registrado. Volte ao tema anterior e remova as cópias antes.
- As ferramentas `plasma-apply-*` ignoram um nome já aplicado. Para recarregar um tema regenerado (por exemplo, com outro nível Glass), o instalador aplica o do outro modo e volta. Se o Plasma ainda mostrar a versão antiga por cache, isso precisa ser verificado no desktop real.
- O build não é comparado com os tokens: o instalador confere a integridade de `build/` pelo manifesto, mas não se ele está atualizado. Rode `make build` depois de mudar tokens.
- Não há rollback perfeito para configurações que o KDE ou os aplicativos reescrevem por conta própria.

## Dependências
Obrigatórias: Python 3.11 ou superior, `kreadconfig6`, `kwriteconfig6`, `plasma-apply-colorscheme` e `plasma-apply-desktoptheme`. Para o layout: `qdbus6` e `systemctl`, com o plasmashell rodando como `plasma-plasmashell.service` (padrão do Plasma 6). O `doctor` também usa o `qdbus6` para consultar o blur. Opcional: `fc-cache`, para atualizar o cache de fontes na hora. Para `style apply`: o pacote `kvantum` (ADR 0012). Para `wallpaper apply`: o `qdbus6`. Para `cursors apply`: o `plasma-apply-cursortheme` (pacote `plasma-workspace`). Para `splash apply`: o `ksplashqml` (pacote `plasma-workspace`). Para gerar os cursores XCursor no `make build`: o `kcursorgen` (pacote `breeze`) e o `xcursorgen` (pacote `xorg-xcursorgen`), ADR 0015.
