# Configurações do Matiz

App de configurações no padrão visual do Matiz (ADR 0020), no lugar da moldura das Configurações do Sistema do KDE, que continuam instaladas. Esta página descreve as cinco etapas: 1 (moldura e módulos do KDE), 2 (Aparência e o editor do tema), 3 (Papel de parede, Dock e widgets, Atalhos), 4 (páginas de sistema) e 5 (a barra, o lançador e o `matiz-editor` abrem o app).

## Abrir

```sh
make settings         # compila o módulo QML em C++ (editor/settingshost/) em build-settings/
make settings-run     # gera os temas e abre o app; MODE=solid e THEME=brasa escolhem o tema
scripts/matiz-settings --module kcm_colors   # abre direto num módulo do KDE (kcm_pulseaudio abre a página Som)
scripts/matiz-settings --page dock           # appearance (padrão), wallpaper, dock, shortcuts, editor, apply, about, uma página de sistema ou uma categoria do KDE
make settings-install # o comando matiz-settings e o .desktop em ~/.local; a barra e o lançador passam a abrir o app
make settings-uninstall
```

Exige PySide6 e o KCMUtils do KF6 (as mesmas bibliotecas das Configurações do Sistema). O tema do app é o `matiz-settings/theme.json` instalado pelo componente `settings` (`matiz-install install`), o do build do repositório ou o de `--theme-json`; trocar entre Glass e Solid regrava o arquivo, e a janela acompanha.

## Integração com a barra (etapa 5)

`make settings-install` instala, em `~/.local` e sem sudo, como o Vitral, o comando `matiz-settings` (que chama o app deste repositório; o app continua rodando daqui, com o módulo de `build-settings/`) e o `org.graphiteblue.settings.desktop` ("Configurações do Matiz" no lançador). `make settings-uninstall` tira exatamente os arquivos que a instalação listou. Com o comando no PATH, os widgets do Matiz abrem o app; sem ele, abrem as Configurações do Sistema do KDE, como antes:

- a pílula das configurações rápidas (rede, Bluetooth, Luz noturna e o som abrem as páginas deles);
- o sino (página Notificações), a bandeja (módulo do KDE Connect) e os widgets avulsos de Som e Conexão;
- o menu "Sistema", que tem "Configurações" no lugar de "Configurações do Sistema";
- as páginas das Configurações achadas na busca do lançador; o app em si aparece entre os aplicativos.

O `scripts/matiz-editor` sem argumentos abre a página Aparência; com argumentos (`--theme`, `--overrides`, `--build`, `--page`), o editor à parte de antes, para editar outro tema ou arquivo.

O app fica numa janela só. Uma chamada nova (da barra, do lançador, do terminal) manda o pedido à janela aberta por um soquete na pasta de execução do usuário (`$XDG_RUNTIME_DIR/matiz-settings.socket`, só do usuário) e sai; a janela vai à página, ou ao módulo com a categoria dele marcada na lateral, e vem para a frente com o token de ativação que o `kstart` deu à chamada (sem token, o KWin pode só destacar a janela na barra). Um pedido que não seja uma página, um módulo e um token com nomes simples é ignorado. Sem pasta de execução, cada chamada abre uma janela; a captura de verificação (`--screenshot`) sempre abre a dela.

## O que tem

- Janela sem a decoração do KWin: barra de título, lateral e cabeçalhos desenhados com o tema do app (cores, medidas e símbolos dos tokens, como o Vitral), com blur no Glass. Arrasta pela barra de título, redimensiona pelas bordas e maximiza com duplo clique.
- Lateral com a página **Sobre** (o tema e o módulo "Sobre este sistema" do KDE) e as categorias das Configurações do Sistema (Entrada e saída, Dispositivos conectados, Rede, Aparência e estilo…), na ordem e com os nomes do KDE, no idioma do sistema.
- Busca pelo nome, pela descrição e pelas palavras-chave de cada módulo; Esc limpa.
- Módulos do KDE em QML abertos dentro da página, com **Padrões**, **Restaurar** e **Aplicar** (o cadeado aparece quando o módulo pede senha de administrador). As páginas que o módulo abre por cima voltam pela seta do cabeçalho. Um módulo que não abre mostra o motivo na página.
- Módulos ainda em Qt Widgets (conexões de rede, data e hora, fontes, Alt+Tab, entre outros) têm a seta de fora na lista e abrem na janela do KDE (`kcmshell6`).

## Páginas do Matiz

As páginas do Matiz usam o editor de temas (`matiz_editor`, `editor.md`): a mesma edição, o mesmo arquivo de sobreposição (`~/.config/matiz/themes/<tema>/overrides.toml`), a mesma validação e o mesmo caminho até o desktop. O app abre no tema instalado.

- **Aparência**, como no modelo do usuário:
  - **Tema**: Obsidiana ou Brasa (com alterações não salvas, a troca é recusada, como no editor).
  - **Modo visual**: cartões Solid e Glass, com uma miniatura no modo e as cores da edição atual. O escolhido é o do desktop; clicar no outro pede o plano do instalador para reinstalar no modo novo.
  - **Transparência do Glass**: o nível do Glass (`modes.glass.level`), limitado ao máximo legível, com a opacidade resultante da barra e dos menus. A intensidade do desfoque é do KWin: a linha abre o módulo de efeitos do KDE dentro do app.
  - **Cor de destaque**: as cores vivas da paleta com que todas as regras de contraste continuam valendo. Escolher uma troca o acento, o foco e a seleção numa edição só (um Ctrl+Z volta tudo); uma cor que deixaria texto ilegível é recusada.
- **Papel de parede**: o do tema, com a miniatura, se está em uso, e "Aplicar"/"Voltar ao anterior" pelo plano do instalador (`wallpaper apply` e `revert`); abaixo, o módulo de papel de parede do KDE, para qualquer outra imagem. Esse módulo precisa do Plasma rodando, como nas Configurações do Sistema.
- **Dock e widgets**: os tokens de `[layout]` (ADR 0008) com controles no tema: posição, tamanho dos ícones e visibilidade do dock; os apps fixos, com nome e ícone, para subir, descer, tirar e adicionar (um app que não está instalado aparece marcado); altura da barra e texto do lançador; widgets da área de trabalho. Aqui "Salvar e aplicar" roda o `layout apply`, que recria a barra e o dock com backup do layout atual.
- **Atalhos**: os que o Matiz grava (Meta e Alt+F1 para o lançador, Meta+E para o Vitral) e o Meta+V do Klipper; abaixo, o módulo de atalhos do KDE, onde todos se mudam.
- **Editor do tema**: todas as seções de tokens, a página de contraste e a prévia Glass/Solid do editor.
- **Aplicar no desktop**: a página Aplicar do editor (tema, layout, fontes, decoração, Dolphin, estilo, Vitral, papel de parede, cursores, tela de abertura e tela de login).
- **Restaurar padrões**, no pé da lateral: todos os tokens voltam aos do projeto, sem gravar nada.
- Rodapé das páginas Aparência, Dock e widgets e Editor: alterações não salvas, **Desfazer** (Ctrl+Z), **Refazer** (Ctrl+Shift+Z), **Salvar** (Ctrl+S) e **Salvar e aplicar**. Salvar mostra antes a diferença; aplicar gera o tema, roda o instalador em simulação e só aplica depois da confirmação do plano, que diz o que vai ter backup. Com tudo salvo, o botão principal vira **Aplicar**.

## Páginas de sistema

O grupo **Computador** da lateral tem páginas próprias para o que mais se muda no dia a dia, com o código das configurações rápidas da barra (o widget `org.graphiteblue.controlcenter`): as mesmas fontes de som, rede, Bluetooth e brilho, as mesmas regras em JS e os mesmos símbolos, sem cópia. A QML do app importa a pasta `quicksettings`, que não existe no repositório: ao carregar, o app a troca pela pasta do widget (a do build do repositório, que vem junto com o código do app, ou a instalada). Sem os widgets, o app avisa e não abre. Cada fonte carrega à parte: sem o módulo do Plasma dela (plasma-pa, plasma-nm, bluez-qt, PowerDevil), só a página dela avisa. No fim de cada página, **Mais opções** abre o módulo do KDE com o resto (dentro do app, com Voltar, ou na janela do KDE para os em Qt Widgets).

- **Som**: volume da saída em uso (até 150% com "Volume acima de 100%", a opção do sistema), mudo, a saída em uso escolhida na lista, e o volume e o mudo do microfone. Módulo: Som.
- **Rede**: a conexão ligada, os interruptores de rede, Wi-Fi e modo avião (como na barra: ligar um rádio no modo avião liga só ele) e as conexões para ligar e desligar; a lista de Wi-Fi se atualiza a cada 15 s com a página aberta. Uma Wi-Fi nova pede a senha pela janela do Plasma. Módulo: Wi-Fi e rede (Qt Widgets, na janela do KDE).
- **Bluetooth**: ligar e desligar e os aparelhos pareados, para conectar e desconectar; sem adaptador, a página diz que não há. Parear um novo fica no módulo do KDE.
- **Tela e brilho**: o brilho de cada tela que o PowerDevil controla (nunca zero, como na barra); resolução, escala e posição no módulo de telas.
- **Luz noturna**: o estado (ligada, pausada, desligada) e a temperatura agora, pelo KWin, e o módulo da Luz noturna dentro da página. A pausa rápida fica só na barra: o KWin solta a pausa quando o programa que a pediu fecha, e a do app acabaria com a janela.
- **Energia**: o perfil do power-profiles-daemon (os que a máquina tem) e a bateria, quando há; suspensão e tela no módulo de energia.
- **Notificações**: o Não perturbe, com a regra da barra (desligar encerra também o silêncio pedido pelos apps), e o módulo de notificações dentro da página.

Os controles próprios das páginas agem na hora, como na barra, sem o rodapé de salvar; os módulos do KDE dentro delas têm o Aplicar deles.

## Limitações

- O miolo dos módulos do KDE segue o layout do KDE, com as cores, fontes e controles do tema.
- A relevância por hardware não é avaliada: a lista mostra todos os módulos instalados para desktop, como os metadados os declaram.
- Mensagens do KF6 no terminal ao abrir módulos estão descritas no ADR 0020; não afetam o módulo.

## Testes

- `tests/test_settings_apps.py`: apps do menu (só os visíveis, a pasta do usuário antes da do sistema, ids de subpastas), nomes dos atalhos do dock (padrões do sistema e app ausente) e a imagem do papel de parede do tema (pacote instalado antes do build, a imagem mais larga).

- `tests/test_settings_appearance.py`: edições em grupo e tentativas na sessão, escolha e troca da cor de destaque nos dois temas (inclusive a recusa da que falha no contraste), a ponte, e o app aberto fora da tela nas páginas Aparência, Papel de parede, Dock e widgets, Atalhos, Editor, Aplicar, nas sete páginas de sistema e numa categoria do KDE, sem avisos de QML e sem gravar nada.

- `tests/test_settings_launch.py`: a página de cada módulo, o pedido pelo soquete (ida e volta, e tudo o que não é pedido recusado), a pasta do soquete, a entrega à janela aberta (com e sem janela, e o soquete que sobrou de um app que caiu), uma segunda chamada do app de verdade entregando `--module kcm_pulseaudio` como a página Som, e o `matiz-editor` com e sem argumentos.
- `tests/test_settings_quick.py`: a pasta do widget (a do build antes da instalada; uma pasta sem as fontes não conta) e o redirecionamento da pasta `quicksettings`, só dentro dela.
- `tests/test_plasmoids.py`: a regra de volume comum à barra e às Configurações (`Sound.setLevel`), o comando que os widgets rodam para abrir as Configurações (`Settings.command`, com a volta ao KDE e um módulo estranho que não chega ao shell) e o módulo de um resultado da busca, e nenhum componente interno da QML do projeto com o nome de um tipo do Qt.
- `tests/test_settings_catalog.py`: idiomas, categorias, filtros do KDE (sem categoria, `FormFactors`, plataforma, página inicial), agrupamento, ordem e busca; e a leitura dos módulos instalados, só leitura.
- `make settings-test`: o `KcmHost` em C++ abre um módulo do Plasma, troca de módulo, segue o tamanho do item e diz por que um módulo não abriu (QtTest fora da tela, com o D-Bus e o HOME isolados de `vitral/tests/isolated.sh`).
