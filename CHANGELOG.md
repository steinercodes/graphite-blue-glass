# Changelog

Formato baseado em [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/). O projeto ainda não tem versões publicadas.

## [Não publicado]

### Adicionado

- Configurações do Matiz, etapa 5: `make settings-install` instala o comando `matiz-settings` e o atalho "Configurações do Matiz" em `~/.local`. Com ele, a pílula das configurações rápidas, o sino, a bandeja, o menu "Sistema" (agora "Configurações"), os widgets de Som e Conexão e as páginas das Configurações na busca do lançador abrem o app do Matiz, na página certa (o som na página Som, por exemplo); sem ele, continuam abrindo as do KDE. O app fica numa janela só: abrir de novo leva a janela aberta à página pedida e a traz para a frente. `scripts/matiz-editor` sem argumentos abre a página Aparência.
- Configurações do Matiz, etapa 4: grupo **Computador** na lateral, com páginas próprias de **Som** (volume, mudo, saída em uso, "Volume acima de 100%" e microfone), **Rede** (rede, Wi-Fi, modo avião e as conexões), **Bluetooth** (ligar e os aparelhos pareados), **Tela e brilho** (o brilho de cada tela), **Luz noturna** (o estado e o módulo do KDE dentro), **Energia** (perfil de energia e bateria) e **Notificações** (Não perturbe e o módulo do KDE dentro). Usam o mesmo código das configurações rápidas da barra, e cada uma termina com o módulo do KDE com o resto das opções.
- Configurações do Matiz, etapa 3: páginas **Papel de parede** (o do tema, com aplicar e voltar ao anterior, e o módulo de papel de parede do KDE para qualquer imagem), **Dock e widgets** (posição, tamanho e visibilidade do dock, os apps fixos com busca para adicionar, altura da barra, texto do lançador e widgets da área de trabalho; aplica pelo `layout apply`, com backup) e **Atalhos** (os do Matiz e o módulo de atalhos do KDE).
- Configurações do Matiz, etapa 2: o editor de temas entra no app. A página **Aparência** tem o tema, cartões Solid e Glass com miniatura, o controle da transparência do Glass e a cor de destaque, que oferece só as cores da paleta que mantêm o texto legível e se desfaz num passo só. Também ganham página o **Editor do tema** (todos os tokens, contraste e prévia) e o **Aplicar no desktop**, e o pé da lateral tem **Restaurar padrões**. O rodapé desfaz, salva e aplica pelo plano do instalador, com confirmação. O app abre na Aparência.
- Configurações do Matiz (`scripts/matiz-settings`, ADR 0020), etapa 1: app de configurações no visual do Matiz, com barra de título e lateral próprias e blur no Glass. A lateral tem a página Sobre e as categorias das Configurações do Sistema; a busca acha os módulos pelo nome, pela descrição e pelas palavras-chave. Os módulos do KDE em QML abrem dentro do app, com Padrões, Restaurar e Aplicar; os ainda em Qt Widgets abrem na janela do KDE. O tema do app é instalado pelo novo componente `settings`. As Configurações do Sistema do KDE continuam instaladas.
- Engrenagem da sessão (`org.graphiteblue.power`) na ponta direita da barra superior, depois do sino: bloquear a tela, sair, reiniciar e desligar (os três últimos com a confirmação do Plasma). Essas ações saíram do menu "Sistema", que fica com as Configurações do Sistema, o Monitor do Sistema e o Terminal, e os botões redondos de captura de tela, Configurações, bloquear e desligar saíram das configurações rápidas. O `layout apply` põe a engrenagem; o `layout tray` a acrescenta a uma barra já aplicada, ou a leva para a ponta direita, com backup.
- Configurações rápidas em pílula, como no GNOME, no lugar dos ícones de rede, som e da Central de controle: na barra, um botão só com a rede, o som e a energia (ou a bateria, com a carga), mais a Luz noturna e o modo avião quando ligados e o Bluetooth quando há aparelho conectado; a roda muda o volume e o botão do meio, o mudo. No popup: captura de tela, Configurações do Sistema, bloquear e desligar (suspender, reiniciar, desligar, sair); volume, com as saídas e o microfone na seta; brilho; botões em pílula para rede (com a lista de conexões), Bluetooth (com os aparelhos pareados), energia (com os perfis), Luz noturna, Não perturbe e modo avião; e a mídia tocando. Nas saídas de som, a opção do sistema "Volume acima de 100%" (a mesma do applet de volume do Plasma): ligada, o volume vai até 150%, com uma marca no 100%; desligada, toda saída acima de 100% volta a 100%. `layout tray` faz a troca num layout já aplicado, com backup.
- Bandeja do Matiz (`org.graphiteblue.appicons`) no lugar da bandeja do Plasma, como a do Windows: os apps em segundo plano ficam na barra ou dentro do painel da seta, e cada um é arrastado de um lugar para o outro (passar arrastando sobre a seta abre o painel). Apps novos aparecem na barra. Clique abre o app, o botão do meio faz a ação secundária, a roda vai para o app, e o clique direito abre o menu do app desenhado como os popups do tema, com os submenus abrindo no lugar.
- Área de transferência e KDE Connect como itens da bandeja, começando dentro do painel da seta. A área de transferência abre o histórico do Klipper no visual do Matiz, com busca, estrela, remover e limpar; o Meta+V e o histórico gravado continuam os do Plasma.
- Sino de notificações (`org.graphiteblue.notifications`) na barra, depois do relógio, como nos modelos do usuário: um ponto avisa notificação nova e o sino cortado, o Não perturbe (o botão do meio liga e desliga). O histórico abre do sino, com "N novas", Não perturbe, marcar todas como lidas e limpar no cabeçalho, e um cartão por notificação com o ponto de nova, o app, a hora relativa ("Agora", "Há 4 min"), o título, o texto e os botões do app.
- Popup do relógio refeito: dia da semana, data por extenso e a hora com segundos; o calendário, com hoje num quadrado e um ponto nos dias com lembrete; a agenda do dia escolhido, com "+ Lembrete" (hora e título; na hora marcada, vira uma notificação); e um rodapé com a cidade, a temperatura do widget de Clima e a hora UTC.
- Avisos de notificação do Matiz, embaixo do sino, no lugar dos do Plasma: app, título, texto, ações do app e o andamento de cópias de arquivos, com pausar e cancelar. Seguem as regras do Plasma (tempo de cada aviso, que para com o mouse em cima, urgência, Não perturbe, som, apps bloqueados).
- Calendário próprio no popup do relógio, no lugar do calendário do Plasma: o dia de hoje por extenso e o mês numa grade de seis semanas, com setas, roda do mouse, Page Up e Page Down, e "Hoje" para voltar.

- Widgets próprios de **Conexão** (ícone de cabo ou Wi-Fi; popup com as conexões e o interruptor do Wi-Fi) e **Som** (ícone pelo nível; roda de 5 em 5%, botão do meio para o mudo; popup com volume, saída e microfone), instaláveis à parte. A barra do Matiz usa a pílula das configurações rápidas no lugar deles.
- Lançador de aplicativos próprio (`org.graphiteblue.launcher`) no lugar do Kickoff na barra superior: busca de aplicativos e de páginas das Configurações, abas com as categorias do menu do sistema, grade com o ícone num cartão tingido, nome e descrição, clique direito com as ações do aplicativo e rodapé com o modo visual. Abre sempre no centro da tela, em qualquer resolução, e busca na web como o Spotlight do macOS: durante a busca, a linha "Pesquisar em <buscador> por …" abre o buscador padrão do KDE no navegador padrão (seta para cima, Ctrl+Enter, ou Enter quando nenhum aplicativo é encontrado). Um endereço digitado ganha ao lado a opção "Ir para https://…" (ou "Abrir" para pastas e arquivos locais), que o Enter abre quando nenhum aplicativo é encontrado. Abre com a tecla Meta, Alt+F1 e o botão de aplicativos do dock, e é navegável pelo teclado. `layout launcher` troca o menu de um layout já aplicado sem recriar a barra e o dock.
- Textos no idioma do sistema (ADR 0019): português, inglês, espanhol, italiano e alemão, e inglês em qualquer outro idioma. Valem para widgets, tela de login, Vitral, editor, instalador, script de sistema e gerador. Os catálogos ficam em `i18n/*.po`, conferidos por `make i18n-check`, que faz parte do `make check`. Os metadados dos widgets, do tema global, do papel de parede e da tela de login saem com o nome e a descrição em cada idioma. O rótulo do lançador segue o idioma do Plasma ao aplicar o layout.

### Alterado

- README refeito como guia completo, com imagens em `docs/images/`: prévias dos temas geradas dos tokens e capturas das Configurações do Matiz, do editor e do Vitral, feitas numa sessão isolada (KWin aninhado, HOME temporário), sem dados pessoais.
- `layout tray` tira da barra a bandeja do Plasma, com os itens dela (tela, energia, previsão do tempo, discos e dispositivos), e põe a bandeja do Matiz no lugar, com a pílula das configurações rápidas e o sino depois do relógio; antes, deixava a bandeja do Plasma reduzida a uma seta. Toda bandeja do Plasma do painel sai, e um painel só com o relógio ganha o que falta. Os avisos na tela ficam com um sino só, e só quando nenhum applet de notificações do Plasma sobra (numa bandeja de outro painel, por exemplo): assim nenhum aviso aparece duas vezes. `layout apply` segue a mesma regra com os painéis das outras telas e as áreas de trabalho. O comando lista só o que vai mudar e diz quando, com o Plasma parado, não havia mais nada a mudar.

### Corrigido

- Configurações rápidas da barra: o nome da conexão de rede ligada e o do aparelho Bluetooth conectado não apareciam nunca. Os tipos internos que leem as listas se chamavam `Row`, o mesmo nome do posicionador do QtQuick, e a conversão `as Row` dava nulo sem erro (Qt 6.12.1). Um teste agora recusa componentes com nome de tipo do Qt em toda a QML do projeto.
- Bandeja do Matiz: os ícones não são mais refeitos a cada mudança de um app (o que podia derrubar um arrasto em andamento); um app sem menu próprio (`/NO_DBUSMENU`, dos apps Qt) não fica em "Carregando…"; dois apps com o mesmo Id aparecem os dois; clicar de novo no ícone fecha o menu ou o popup aberto; fechar um menu com um clique dentro do painel da seta não fecha o painel; a casa vazia do arrasto abre no ponto onde o item vai cair.
- Notificações: o texto de uma notificação com muitos `<` não trava mais o Plasma (a limpeza do HTML tinha custo quadrático) e "Reunião <importante>" não perde mais a palavra entre os sinais. O ponto de nova segue a mesma regra da contagem do Plasma. Os avisos voltam à tela quando a janela some sozinha com avisos na fila, e desligar a opção dos avisos não deixa o servidor de notificações inibido nem o som dos eventos calado.
- Lembretes: o do minuto atual toca na hora; um horário que já passou não é aceito; o que venceu com o computador suspenso ou o Plasma fechado toca quando ele volta, com a data certa no lugar de "Hoje".
- Configurações rápidas: os botões e a lista aberta não são refeitos a cada mudança de estado (a rolagem e o foco ficavam pelo caminho); com placa Wi-Fi, o botão de rede mostra e muda o Wi-Fi, mesmo com cabo; a lista de Bluetooth mostra só os pareados, com aviso quando não há nenhum e rolagem a partir de seis; tocar e pausar seguem o que o player permite; a lista de redes busca de novo a cada 15 s enquanto está aberta; o volume mostra o valor real mesmo acima do limite, e a roda para cima nunca o abaixa; sem o plasma-pa ou o PowerDevil, só o som ou o brilho somem, e a pílula continua.
- A dica do widget de Conexão mostra o nome da rede como texto puro.
- Segunda revisão: o texto das notificações não mostra mais o invólucro que o servidor do Plasma põe em todo corpo (`<?xml…?><html>…</html>`), e só marcas com atributos de verdade saem ("<i will be late>" fica); o tempo de um aviso recomeça quando o app o atualiza; fechar o Plasma com o Não perturbe ligado não desfaz mais o som calado; o resumo do Não perturbe não conta os avisos que já apareceram e some ao abrir o histórico. Na bandeja, mover um ícone para a direita na mesma fila cai onde a marca mostra (caía uma casa adiante); a fila não muda durante um arrasto (tirar o ícone arrastado podia derrubar o Plasma); um app com Id começando por `matiz:` não se passa pelos itens do Matiz; um submenu sem título tem como voltar; a área de transferência mostra o texto copiado como foi copiado. Nas configurações rápidas, sem placa Wi-Fi o botão de rede aceso é o da rede toda (o que o clique desliga); o controle de volume e a roda não abaixam o volume ao subir quando ele está acima do limite, e a roda de touchpads soma frações até um passo; ligar o Wi-Fi ou o Bluetooth sai do modo avião; a lua só aparece na barra com a Luz noturna agindo; sem saída de som, a barra não mostra um alto-falante cortado; botões, linhas e controles têm nome e papel para leitores de tela, M emudece pelo teclado e os botões de mídia aceitam o teclado. O `layout tray` também conta um sino fora dos painéis, põe a bandeja do Matiz antes da pílula nova e não reusa um id que sobrou na ordem dos widgets. Terceira revisão: os botões de mídia não perdem o foco do teclado ao tocar ou pausar; ligar o Wi-Fi ou o Bluetooth no modo avião liga só esse rádio (sair do modo avião pelo plasma-nm religava os outros); a lua da barra some de dia, mesmo com a Luz noturna programada; abaixar um volume acima do limite anda um passo (pulava para 100%), e M só emudece sem Ctrl ou Alt; parágrafos, itens e tabelas de uma notificação viram texto separado por espaço; soltar um ícone entre os de um app com dois ícones cai no lugar certo, e a marca de soltar mostra esse lugar (também depois do último ícone do painel da seta); a dica da área de transferência mostra o texto como foi copiado; um submenu sem título tem a linha sob "voltar"; um lembrete marcado no futuro (o relógio voltou) não esconde os lembretes perdidos. O `layout tray` não para o Plasma só para tirar a chave velha do relógio, dá os avisos ao sino da barra antes de um sino calado noutro lugar (como o script de layout), e não conta um applet de notificações ou um sino órfão (sem painel) como dono dos avisos; o script de layout passa a olhar as áreas de trabalho de todas as atividades, como o `layout tray`.
- Arrastar um item do painel da seta da bandeja do Matiz para a barra não fazia nada. Com a barra sem ícones (como logo depois de instalar), a seta ocupava toda a área e a soltura valia como "dentro da bandeja", onde o item já estava. Agora quem vem do painel sempre cai na barra, e, enquanto ele passa sobre a barra, ela abre uma casa vazia e acesa (o ícone só aparece depois de solto). A nova ordem só é guardada quando o arrasto termina, porque guardar refaz os ícones, inclusive o que está sendo arrastado. O painel acompanha o tamanho do conteúdo quando um item sai e fecha quando o último sai. O arrasto também passou a levar a chave do item num tipo do Matiz: no Wayland, a soltura é cancelada quando quem recebe não aceita nenhum tipo.
- Os avisos de notificação do Matiz não apareciam na tela: a janela esperava a altura dos cartões, que só existe com ela aberta. Também voltam a aparecer quando um aviso chega depois de os anteriores expirarem.
- A Central de controle não trocava o perfil de energia: o valor ia num variant que o módulo D-Bus do Plasma não empacota, e o pedido não saía.

- A tecla Meta abre só a janela do lançador: abria também, no canto superior esquerdo, o popup do Plasma vazio, que tirava o foco da janela e a impedia de fechar com um clique fora. O botão "Aplicativos" agora fica direto na barra, como o dock, e o Plasma não tem popup para abrir.

- O lançador abre no centro da tela já na primeira vez. Antes de abrir pela primeira vez, a janela do Plasma mede 0 por 0, e o canto dela ia para o centro da tela, o que a deixava para baixo e à direita; agora o centro usa o tamanho do conteúdo mais a moldura. Um teste abre a janela numa segunda tela e confere o centro na primeira abertura, ao reabrir, ao trocar de tela e ao mudar de tamanho.

- O botão "Aplicativos" do lançador voltou à barra superior: desde a janela centralizada, o widget não tinha `fullRepresentation`, e sem ela o Plasma não cria o botão (ficava um espaço vazio; a tecla Meta seguia funcionando). Um teste exige a `fullRepresentation` em todo widget com botão na barra.
- Os widgets mostram como texto puro o que vem de fora: título e artista da mídia, nome da rede, cidade e condição do tempo, cidades na busca do Clima e o nome do app na dica do dock. Antes, o QML interpretava HTML nesses textos, e uma imagem embutida (num título definido por um site, por exemplo) fazia o Plasma acessar a rede. Um teste com um servidor local confere que nenhum pedido sai.
- `restore` do backup que `layout revert` faz traz o layout de volta e também devolve ao registro o ponto de volta de antes do layout; antes, o registro ficava sem ele, e `layout revert` e `uninstall` não voltavam mais aos painéis originais.

### Alterado
- O tema passa a se chamar **Obsidiana** (`themes/obsidiana/`, id `Obsidiana`): a cor de destaque é lilás, não azul. Os tokens saem de `palette/tokens.toml` para `themes/<tema>/tokens.toml`, e o build passa a `build/<tema>/<modo>/`, com todos os temas; o primeiro `make build` remove o formato antigo. Na máquina, a troca é um `install --mode <modo>`, que reaplica o que estiver aplicado e só então remove os arquivos do Graphite Blue; até lá, `status`, `revert` e `uninstall` continuam funcionando com o registro antigo (ADR 0018).
- O editor guarda uma sobreposição por tema, em `~/.config/matiz/themes/<tema>/overrides.toml`.
- A ferramenta passa a se chamar **Matiz**, um gerenciador de temas; o tema continua **Graphite Blue** (Glass e Solid). Comandos `scripts/matiz-install`, `scripts/matiz-system` e `scripts/matiz-editor`, gerador `python -m matiz`, pacotes `matiz`, `matiz_install` e `matiz_editor`. Os comandos `scripts/gbg-*` continuam como atalhos que avisam do nome novo. O que já está instalado continua funcionando: ids do tema, `org.graphiteblue.vitral` e as pastas de registro não mudam, e as marcas antigas (manifesto do build, serviço do Vitral, marcador e configuração do SDDM) continuam reconhecidas, regravadas com a marca nova na próxima aplicação (ADR 0017, `tests/test_legacy_names.py`). O editor guarda a sobreposição em `~/.config/matiz/` e o build em `~/.cache/matiz/`.

### Adicionado
- Vários temas (ADR 0018): um por pasta em `themes/`, com herança (`[meta] extends`), validados um a um (`matiz validate`, `contrast` e `build` com `--theme`). Segundo tema: **Brasa**, derivado do Obsidiana com destaque âmbar.
- Nome de exibição de tema validado (sem aspas, barras, `< >` nem caracteres de controle), porque vai sem escape para os arquivos gerados; o `matiz-system` lê o build sem seguir links simbólicos (ADR 0018).
- Troca de tema: `matiz-install install --theme <tema>` reaplica fontes, decoração, Dolphin, estilo, Vitral e tela de abertura com o tema novo, passa a ele os cursores e o papel de parede que ainda eram do anterior e mantém os pontos de volta; `matiz-system install --theme <tema>` troca a tela de login e remove as pastas do tema anterior. No editor, uma escolha de tema no topo da barra lateral; a página Aplicar mostra o tema instalado e faz a troca.
- Editor: página Aplicar no desktop. Instala, atualiza, troca de modo e desinstala o tema, e aplica ou desfaz layout, fontes, decoração, Dolphin, estilo, Vitral, papel de parede, cursores e tela de abertura; no sistema, instala o tema da tela de login e troca o gerenciador de login. Cada ação gera o tema da sobreposição gravada, mostra o plano do instalador e só roda com a confirmação; o que é do sistema pede a senha pelo `pkexec` e continua depois dela. A sobreposição fica em `~/.config/matiz/themes/<tema>/overrides.toml` e o tema gerado em `~/.cache/matiz/build` (docs/editor.md).
- `scripts/matiz-editor`, que abre o editor; `status --json` no `matiz-install` e no `matiz-system`.
- Documentação inicial integrada na raiz: `README.md`, `AGENTS.md`, `DEFINITION_OF_DONE.md`, `docs/` e ADRs 0001 e 0002.
- `docs/implementation-status.md`: requisitos especificados e ainda não implementados, mais as questões resolvidas e em aberto.
- Verificação somente leitura das versões do ambiente de referência em `docs/compatibility.md`.
- Medições de contraste da paleta provisória e as variantes Mineral Blue Light e Mineral Blue Deep em `docs/design-system.md`.
- ADR 0003 (estrutura do repositório e saída em `build/`), ADR 0004 (editor em PySide6 + Kirigami) e ADR 0005 (decoração com Aurorae).
- Referências visuais descritas em `docs/design-system.md`.
- Especificações do aplicativo editor (`docs/editor.md`) e dos componentes do tema (`docs/components.md`).
- Repositório git e `.gitignore`.

- Tokens em `palette/tokens.toml`: paleta, papéis semânticos, terminal, geometria, tipografia, modos Glass/Solid e 35 regras de contraste.
- Gerador `matiz` (`generator/matiz/`): expressões de cor (`mix`, referências), validação de esquema com erros acumulados, sobreposição do usuário, validação de contraste com composição Glass sobre o pior fundo, templates com filtros explícitos, build atômico e idempotente com manifesto, `build --check` e recusa de destinos inseguros.
- Artefatos gerados para Glass e Solid: esquema de cores do KDE, esquema do Konsole e prévia em SVG.
- `pyproject.toml`, `Makefile` (`check`, `test`, `lint`, `format-check`, `typecheck`, `validate`, `build`, `build-check`, `contrast`) e 126 testes.

- Nível do Glass (`modes.glass.level`, com `level_min`, `level_max`, `opacity` e `opacity_strong`), cálculo do nível máximo legível e `matiz contrast --glass-level`.
- Alfa no cabeçalho e na barra de título do esquema de cores Glass, para translucidez com o Breeze.
- Regras de contraste para o texto de menus e do painel.

- Tema do Plasma gerado (`desktoptheme`) para Glass e Solid: molduras do painel, menus, dicas e widgets nas quatro variantes, com máscara de blur e sombra, mais `colors`, `plasmarc` e `metadata.json`.
- Tokens `geometry.frame_padding`, `geometry.shadow_size`, `effects.shadow_opacity` e `color.shadow.base`; filtro de template `json`.
- ADR 0006: Glass no shell do Plasma e decoração Breeze.

- Instalador (`scripts/matiz_install/`, atalho `scripts/matiz-install`): `doctor`, `status`, `backup`, `install`, `mode`, `restore` e `uninstall`, com plano e confirmação, backup verificável, propriedade por sha256, diário contra interrupções, trava e recusa de links simbólicos. ADR 0007 e `make doctor`.

- Prévia da etapa 2 (`src/preview/desktop.svg.in`, 2560x1080): área de trabalho, lançador e dock na lateral, aprovada em 2026-12-15.
- Tokens de layout (`[layout]`): barra superior, dock (posição, ícones, visibilidade, atalhos) e widgets da área de trabalho, com validação.
- Tema global (look-and-feel) por modo, com `defaults` e script de layout: barra superior com lançador na tecla Meta, nome do app ativo, áreas de trabalho, bandeja e relógio; dock flutuante; relógio, player, monitores e clima na área de trabalho. Ícone do prisma para o lançador. Formato `js` no gerador, com checagem de pares.
- Instalador: componente `global-theme` e comandos `layout apply`, `layout dock` e `layout revert`. `uninstall` e `restore` voltam os painéis com o Plasma parado. ADR 0008.
- Testes que executam o script de layout no motor JavaScript do Qt contra uma API do Plasma simulada.
- `layout apply` reinicia o Plasma no fim: os monitores do sistema criados por script ficavam vazios até o reinício (verificado no Plasma 6.8.4).
- Registro da primeira aplicação real do layout em `compatibility.md`.

- Fontes Inter e JetBrains Mono (OFL) em `vendor/fonts/`, copiadas pelo gerador com sha256 conferido (`[[asset]]`), e componente `fonts` do instalador, com `fc-cache`. Tokens de tipografia e o perfil do Konsole passam a usá-las. ADR 0010.
- `matiz-install fonts apply` e `fonts revert`: Inter e JetBrains Mono como fontes de todos os aplicativos (`kdeglobals`), com os valores anteriores registrados e restaurados também no `uninstall`. Token `typography.title_weight`.

- Widgets QML próprios (`src/plasma/plasmoids/`, ADR 0011):
  - na barra superior: menus Locais e Sistema, áreas de trabalho em pílula, data e hora com calendário;
  - na área de trabalho: relógio com o progresso do dia, player MPRIS com controles, Sistema com anéis de CPU, memória e disco, Rede com taxas e gráfico.
- Estilo dos widgets gerado dos tokens e ícones de traço próprios (`Glyph.qml`).
- `[[bundle]]` no gerador: pastas de `src/` com arquivos renderizados ou copiados e validados por extensão (QML, JS, JSON, XML, SVG).
- O componente `global-theme` instala os widgets. O script de layout passa a usá-los e recusa rodar se faltarem.
- Testes dos widgets: pacotes, `qmllint` e a lógica das views no `qml6`.
- Widget Clima próprio, pelo motor `weather` do Plasma: condição, temperatura, máxima e mínima e a previsão de três dias, com glifos de nuvem, chuva, tempestade, neve e névoa. A cidade é buscada em todos os provedores na configuração.
- Dock próprio: apps fixos e abertos em cartões tingidos pela cor do ícone, ponto para janela aberta, traço violeta para a ativa e laranja para quem pede atenção, mais botão de aplicativos e lixeira. Funciona nas três bordas.
- Estilo Kvantum gerado dos tokens (`src/kvantum/`, `matiz/kvantum.py`), um tema por modo: SVG de painéis, indicadores e linhas, e `.kvconfig` com raio dos tokens e translucidez com blur no Glass. O build confere cada elemento citado no `.kvconfig` contra o SVG. Filtro de template `byte`.
- Tema de ícones `GraphiteBlue` (`src/icons/places.toml`, `matiz/icons.py`), em traço como na referência 2: pastas grandes em contorno ciano; na barra lateral, o símbolo de cada local na cor do tipo (pastas do usuário, lixeira, Rede, Recentes e discos); três tamanhos, herdando o Breeze Dark.
- Vitral (`vitral/`, ADR 0014), gerenciador de arquivos do tema em C++ com KDE Frameworks, para substituir o Dolphin. Fase 1:
  - listagem, locais e operações pelo KIO, com desfazer (Ctrl+Z), progresso nas notificações do Plasma e diálogo de conflitos do KDE;
  - menu de contexto com "Abrir com", ações de serviço e propriedades; miniaturas;
  - janela com a cara da referência 2, tema gerado dos tokens e trocado ao vivo com o modo;
  - `make vitral`, `make vitral-test` e `make vitral-run`.
- Vitral, fase 2:
  - abas e painel dividido, cada lado com a própria pasta, histórico e seleção;
  - caminho clicável e editável, visão em colunas, zoom;
  - seleção por retângulo, arrastar e soltar (painéis, locais, outros apps) com o menu mover/copiar/vincular;
  - visualização rápida (Espaço), renomear em lote com prévia e desfazer;
  - busca em subpastas por nome ou conteúdo, estado do Git nos itens e o ramo na barra de status.
- `vitral apply` passa o atalho global Meta+E do Dolphin para o Vitral (kglobalaccel por D-Bus, como as Configurações do Sistema), guardando os atalhos anteriores; `vitral revert` e `uninstall` os devolvem.
- Vitral, fase 3:
  - interface D-Bus `org.freedesktop.FileManager1` ("mostrar na pasta" dos aplicativos: abre a pasta com os itens selecionados) e modo `--daemon`, iniciado pelo D-Bus;
  - uma janela só: outra execução do `vitral` vira abas na janela aberta;
  - `make vitral-install` e `vitral-uninstall` (em `~/.local`, sem sudo);
  - `matiz-install vitral apply`/`revert`: o Vitral como gerenciador de arquivos padrão (`mimeapps.list` e serviço D-Bus), com registro para voltar ao anterior;
  - medição contra o Dolphin 26.12.0 (`compatibility.md`).
- Tema de aplicativo gerado (`[[apptheme]]`, `matiz/apptheme.py`): `build/<modo>/vitral/theme.json`, instalado pelo novo componente `vitral`.
- Símbolos de tipos de arquivo em `src/icons/places.toml` e da interface do Vitral em `src/vitral/glyphs.toml`; `matiz.icons.parse_glyphs` passou a ser público.
- Instalador: componentes `kvantum` e `icons`, e `matiz-install style apply` e `style revert` (estilo Kvantum e ícones, com registro e reversão; a troca de modo troca o tema do Kvantum). ADR 0012, que adota o Kvantum por decisão do usuário.
- `matiz-install dolphin apply` e `dolphin revert`: barra de ferramentas só com ícones, barra de status flutuante e até duas linhas no nome dos arquivos, a partir dos novos tokens `dolphin.*`, editáveis no editor. A decoração e o Dolphin passam a usar o mesmo mecanismo de registro e reversão, e o instalador grava grupos aninhados do KConfig.
- Interface do editor em PySide6 + QML/Kirigami (`make editor OVERRIDES=...`): seções de tokens com controles derivados do esquema, página do Glass limitada ao nível legível, página de contraste, prévia Glass/Solid sobre gradiente ou imagem, desfazer e refazer, diferença antes de salvar e geração em `build/`.
- Núcleo do editor (`editor/matiz_editor/`), sem interface gráfica: sessão sobre os padrões e a sobreposição do usuário, com validação e contraste pela biblioteca do gerador, faixa segura do Glass, desfazer e refazer, diferença antes de salvar, gravação atômica com cópia anterior e modo somente leitura para arquivos inválidos.
- `matiz-install decoration apply` e `decoration revert`: decoração Breeze com título à esquerda, botões e barra maiores, sem borda e com contorno de 1 px, a partir dos novos tokens `decoration.*`. Os valores anteriores ficam registrados, e o `uninstall` também volta a eles.
- Token `geometry.card_padding` (16 px), recuo do conteúdo dos cartões, e a escala de espaçamento dos widgets (4, 8, 12 e 16 px) em `design-system.md`.

- Ícones: cores de pasta do Dolphin (`folder-red`, `folder-brown` e as demais, token novo `color.tint.brown`), pastas de cofres e criptografadas (`folder-locked`/`unlocked`, `encrypted`/`decrypted`), `folder-new`/`folder-add` e `drive-harddisk-encrypted`. Sem elas, o KIconLoader encurtava esses nomes para `folder` e `drive-harddisk` no nosso tema antes de olhar o Breeze. Um teste compara com os nomes do Breeze 6.33 (`tests/data/`) e exige motivo para cada nome encoberto.
- Validação das chaves do `.kvconfig` contra as que o Kvantum 1.1.9 lê (`matiz/kvantum_keys.py`): o Kvantum ignora uma chave com erro de digitação sem aviso.
- Testes do Vitral isolados da sessão (`vitral/tests/isolated.sh`, usado pelo `ctest`): barramento D-Bus próprio que só ativa os serviços do KIO, HOME temporário também para eles, e encerramento do que o barramento ativou. Antes, rodavam no barramento real: os jobs de teste apareciam nas notificações do Plasma, e os plugins do menu de contexto ativavam o KDE Connect e as Atividades num barramento de teste, o que segurava o `ctest` por 10 minutos.

- Etapa 7, identidade (ADR 0015):
  - papel de parede "Noite na serra" (`src/wallpaper/`): serra nevada à noite sobre um lago, com brilho violeta no vale, Via Láctea, névoa, floresta, abetos no primeiro plano e reflexo; um SVG de 2560×1080 num pacote de imagens do Plasma, só com cores da paleta;
  - tema de cursores `GraphiteBlue-cursors`, gerado de `src/cursors/cursors.toml` por `matiz/cursors.py` (`[[cursortheme]]`): 45 cursores e os 68 apelidos do Breeze 6.8.4, desenho minimalista (corpo quase preto com contorno branco e sombra suave; mãos e lupa claras; a mão de apontar ergue o dedo do meio, a pedido), giro animado em 18 quadros; SVGs para o KWin e arquivos XCursor convertidos pelo `kcursorgen` no `matiz build` (exige o pacote `xorg-xcursorgen`); instalado em `~/.icons/`, o único lugar de usuário em que o `plasma-apply-cursortheme` e as Configurações procuram cursores;
  - instalador: componentes `wallpaper` e `cursors`; `wallpaper apply|revert` (todas as áreas de trabalho, pela API de scripts do Plasma, e a tela de bloqueio) e `cursors apply|revert` (`plasma-apply-cursortheme`), que registram o estado anterior (se a troca de cursor falha, o registro é desfeito); `uninstall` e `status` cobrem os dois.

- Etapa 8, tela de abertura e tela de login (ADR 0016):
  - tela de abertura no tema global de cada modo (`src/plasma/look-and-feel/Splash.qml.in`): o céu noturno do papel de parede, o nome do tema e uma linha de progresso pelas etapas do login; só QtQuick, gerada dos tokens;
  - `matiz-install splash apply|revert`: grava e desfaz o `ksplashrc` (`Engine=KSplashQML`, `Theme` do modo), registrando os valores anteriores; a troca de modo regrava o tema; `uninstall` e `status` cobrem o comando;
  - testes: carregamento real no `ksplashqml` sem tela, achando o tema pelo nome e conferindo o arquivo carregado; `qmllint` sem avisos; linha de progresso em cada etapa no `qml` do Qt;
  - tela de login: tema do SDDM `GraphiteBlue` gerado dos tokens (`src/sddm/`), com o papel de parede "Noite na serra", relógio grande, cartão de vidro (desfoque do papel de parede no Glass, opaco no Solid) com foto, nome e senha, tremida e aviso na senha errada, aviso de Caps Lock, vários usuários ou campo de usuário, escolha de sessão, layout do teclado e botões de energia; leva a fonte Inter e o papel de parede, porque o usuário do SDDM não lê a pasta pessoal. O Plasma Login Manager 6.8.4, que vinha no desktop, não tem temas;
  - `scripts/matiz-system` (`install`, `enable`, `revert`, `status`, com `--dry-run`): instala o tema e os cursores no sistema e troca o gerenciador de login, registrando o anterior; separado do `matiz-install`, que só escreve na pasta pessoal;
  - testes do tema com o SDDM simulado no `qml`, `qmllint` e o `sddm-greeter-qt6` em modo de teste; testes do script numa raiz falsa;
  - gerador: formato `qml` em `[[component]]`.

### Corrigido
- `matiz-system status`: "Cursores …: instalados" voltou ao plural.
- Repetir `<nome> apply` depois que o conjunto ganhou chaves (o Dolphin ganhou `IconSize` e `PreviewSize`) gravava as chaves novas sem registrar o valor anterior, e `revert` não as desfazia. Agora elas entram no registro antes de gravadas, também na troca de tema.
- Instalador: o `revert` e o `uninstall` paravam no meio quando o esquema de cores, o tema do Plasma ou os cursores de antes tinham sido removidos da máquina (as ferramentas do Plasma recusam o nome), e devolviam ao Plasma imagens de papel de parede que não existiam mais. Agora conferem o que ainda existe e, para o que sumiu, voltam ao padrão do Plasma, com aviso no plano (`matiz_install/available.py`).
- Instalador: reinstalar ou trocar de modo apagava o registro do `wallpaper apply` e do `cursors apply`, e o `revert`/`uninstall` deles perdia o valor anterior. O `install` agora copia todos os registros dos outros comandos, inclusive os que vierem a existir.
- Tela de login: no modo de teste do SDDM, depois de digitar a senha, o cartão ficava preso esperando uma resposta que nunca vem. Agora o tema reconhece o modo de teste e avisa na hora que a senha não é conferida; no login real, sem resposta em 15 s, destrava com um aviso. Revisão completa do tema: fundo no primeiro quadro (PNG síncrono, sem a transição de 0,9 s nem a entrada de 0,7 s do cartão), motivo do sistema na senha recusada, "Outro usuário" e usuários ocultos, senha limpa ao trocar de usuário, sem envio duplo, foto genérica do SDDM trocada pelas iniciais, layout do teclado pelo teclado, hibernar, clique fora devolve o foco (ADR 0016).
- Papel de parede: o Plasma, a tela de bloqueio e o SDDM desenhavam o SVG a cada login (1,5 a 2 s). Agora o `matiz build` gera PNG de 2560×1080 e 5120×2160 (`[[raster]]`, `matiz/svgraster.py`, com o PySide6), que abrem em cerca de 20 ms; um aviso do QtSvg reprova o build (ADR 0015).
- `matiz-system enable` só troca o gerenciador de login se o tema instalado abrir sem erros no greeter real, como o usuário `sddm`.
- Tela de login, reanálise com o código do SDDM 0.21: cartão em todas as telas (o SDDM não atualiza a tela principal), foco na tela ativa, Caps Lock deduzido das teclas em Wayland, "Senha incorreta" no lugar do texto genérico do PAM, a recusa repetida não apaga a nova digitação, sem reenvio enquanto espera, aviso quando não há sessão instalada e o último usuário já no campo de nome (ADR 0016).
- `matiz-system`: troca do gerenciador com `systemctl enable --force` (sem momento sem gerenciador), arquivo `zz-graphite-blue.conf` com aviso quando `/etc/sddm.conf` o sobrepõe, leitura do build sem seguir links e com arquivos comuns apenas, permissões fixas e `revert` que recusa um serviço anterior inexistente.
- `matiz build`: os desenhos do papel de parede rodam com um prazo só e são encerrados em qualquer erro ou Ctrl+C; as regras de log do usuário não escondem mais os avisos do QtSvg; o `PYTHONPATH` de quem chama é mantido.
- Instalador: `splash apply` exige o `Splash.qml` instalado e íntegro (registro antigo pede `install`); `install --no-apply` com troca de modo avisa das chaves que ficam no modo anterior; uma atualização do papel de parede aplicado avisa que a imagem nova aparece no próximo login.
- Editor: "Gerar em build/" roda em segundo plano; a janela não congela mais durante os segundos do build.
- Tela de abertura: o nome e a barra entram em 200 ms (eram 600 ms), e a barra anda em 250 ms por etapa.
- Papel de parede: o QtSvg 6.12 pulava o desfoque do brilho das estrelas a 2560×1080 (região de filtro de 500%, acima do limite de memória dele) e vários desfoques em 4K. As regiões de filtro agora são justas: imagem igual, desenho mais rápido (1,9 s) e nenhum filtro perdido até 5120×2160 (ADR 0015).
- Instalador:
  - `uninstall` confere todos os registros (atalhos, `busctl`, serviço D-Bus) antes de mudar qualquer coisa; uma falha no meio diz o que já foi desfeito;
  - `vitral revert` não trava mais quando o arquivo do serviço D-Bus foi trocado por outro depois do `apply`: deixa o arquivo como está e avisa;
  - se o kglobalaccel não aceitar o Meta+E para o Vitral, o Dolphin fica com ele (antes, a tecla podia ficar sem dono); o atalho é movido depois que o barramento relê os serviços;
  - `install` com o estilo aplicado regrava as chaves do modo (tema do Kvantum) também quando o modo não mudou, por exemplo depois de uma troca de modo interrompida; chaves que já têm o valor certo não são regravadas;
  - o Kvantum é achado quando `~/.local/share` é um link simbólico;
  - o registro do instalador tem versão de esquema (2, que ainda lê a 1) e recusa campos desconhecidos em vez de descartá-los;
  - `doctor` avisa quando o Vitral está aplicado mas o programa, o `.desktop` ou o serviço sumiram;
  - `make vitral-uninstall` recusa enquanto o Vitral é o padrão (desfaça antes com `vitral revert`).
- O tema global não escolhe mais o estilo dos aplicativos (`widgetStyle=Breeze` saiu do `defaults`): aplicar o tema global pelas Configurações do Sistema desfazia o Kvantum do `style apply`.
- Vitral:
  - renomear em lote não sobrescreve mais um item da seleção cujo nome atual é o nome novo de outro (por exemplo, renumerar a partir de 2 ou trocar dois nomes);
  - o estado do Git não executa mais comandos do repositório: pastas com `core.fsmonitor` ou filtros (`filter.*`) ficam sem estado do Git, e o `git status` roda sem travas opcionais e sem pedir senha;
  - a busca em pastas com `#`, `&` ou `+` no nome procurava em outra pasta;
  - no modo `--daemon`, um primeiro pedido sem itens válidos deixava a aba provisória pendente, e o pedido seguinte fechava abas do usuário; a aba provisória agora sai pela identidade, não pela posição;
  - os pedidos D-Bus aceitam caminhos absolutos sem `file://`, e `vitral arquivo` abre a pasta com o arquivo selecionado, em vez de tentar abrir o arquivo como pasta;
  - um `vitral --daemon` iniciado pelo D-Bus que encontra uma janela já aberta passa o `FileManager1` para ela, em vez de abrir uma aba da pasta pessoal;
  - no modo `--daemon`, fechar a janela durante uma cópia deixava o processo vivo, sem janela, para sempre;
  - o menu de contexto agia sobre a linha clicada: se a lista mudasse com o menu aberto, "Abrir" e "Renomear" pegavam outro item; com a aba fechada, as ações usavam um modelo apagado;
  - a âncora do Shift+clique seguia a linha, não o item;
  - "Nova pasta" e "Colar" ficam desabilitados numa busca; soltar uma pasta nela mesma ou numa subpasta deixa a pasta de fora, com aviso;
  - as miniaturas podiam ser apagadas pela thread da QML no meio de um callback da thread principal.
- Widgets:
  - o `layout.js` apagava os painéis de todas as telas e recriava a barra e o dock só na primeira;
  - a roda nas áreas de trabalho trocava de área a cada evento do touchpad; agora soma até um clique de roda;
  - "Fixar no dock"/"Remover do dock" podia mostrar o rótulo velho;
  - os relógios redesenhavam a cada segundo para mostrar só a hora e o minuto;
  - os botões do player eram recriados a cada play/pause.
- O validador de scripts JS aceita apóstrofo em comentário de bloco e template strings de várias linhas.
- `docs/testing.md`: o smoke test dos widgets escondia o código de saída do `plasmawindowed` atrás de um pipe.
- `vitral apply` e `revert` pedem ao barramento da sessão que releia os serviços D-Bus (`ReloadConfig`): o dbus-broker não observava a pasta de serviços criada pelo próprio `apply`, e o "mostrar na pasta" continuava indo para o Dolphin até a próxima sessão.
- Vitral: o build oficial (CMake com ECM, que liga `QT_USE_QSTRINGBUILDER`) não compilava; uma soma de textos devolvida como `QVariant` agora vira `QString` explicitamente.
- Vitral: com vários itens selecionados, ou nas linhas depois de "Tipo" de um item, o painel de detalhes mostrava letras soltas: `QVariantList::append` com outra lista juntava os elementos, em vez de acrescentar a linha.
- Vitral: contagens com separador de milhar ("20.200 itens") e o campo "Local" dos detalhes com `~`.
- O validador de KConfig recusava chaves de tipos MIME (`inode/directory`, `image/svg+xml`).
- `install` apagava o ponto de retorno do layout e as fontes registradas por `fonts apply`.
- Espaçamento interno dos widgets: todos os cartões usam o mesmo recuo (16 px até a borda) e a mesma escala. As alturas acompanham a grade de 16 px do Plasma, e os cartões ficam a 16 px uns dos outros. O título "Locais" saiu do menu, como no menu Sistema.
- Posição dos cartões da área de trabalho: o script de layout calculava na tela inteira, mas o Plasma posiciona os widgets na área útil, abaixo da barra superior. Em telas baixas, o player encostava no dock e era encolhido.
- Clima sem cidade: o cartão mantém a altura e o cabeçalho no topo, e o convite para configurar fica centralizado.
- `layout apply` não reinicia mais o Plasma: o reinício logo depois do script perdia as posições dos widgets. O script passa a rodar em duas chamadas (limpeza e layout), para que os widgets novos não desviem dos removidos.

### Alterado
- Barra de status do Dolphin na largura toda (`dolphin.status_bar = "FullWidth"`) e ícones de 48 px no modo de ícones (novo token `dolphin.icon_size`, que grava `IconSize` e `PreviewSize` de `[IconsMode]`), como na referência 2.
- Nova direção visual (ADR 0009), medida na referência 2. Paleta de grafites quase pretos e acentos violeta, ciano, verde, laranja, rosa, amarelo e vermelho. Novos papéis `surface.panel`, `surface.card`, `surface.card_raised`, `surface.input`, `surface.active`, `text.muted` e o grupo `color.tint`, com 14 regras de contraste novas. Raios de 6, 8 e 12 px, controles de 28 px e barra de título de 40 px. O terminal usa a paleta nova. Barra e dock usam `surface.panel`, e widgets usam `surface.card`.
- Perfil do Konsole gerado (`konsole/GraphiteBlue.profile`) que usa o esquema do modo.
- O pytest guarda só as pastas temporárias dos testes que falharam (`tmp_path_retention_policy = "failed"`). Uma execução completa ocupa cerca de 1 GB no `/tmp`, e guardar as três últimas, como é o padrão, estourava a cota do tmpfs.

### Alterado
- Padrão do Glass discreto (nível 0,4); `opacity_strong` de cada superfície é a menor opacidade legível.
- ADR 0005 (Aurorae) substituído pelo ADR 0006: decoração Breeze, Glass restrito ao shell do Plasma.
- Texto secundário, texto desabilitado e preto brilhante do terminal ficaram mais claros, e a barra lateral do Glass passou a 0,88 de opacidade, para atender às regras de contraste.
- ADR 0001 passou de "Proposto" para "Aceito".
- Validadores definidos em `generator/matiz/validators/`; `src/` passa a ser só fonte, com a saída do gerador em `build/`.
