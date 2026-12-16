# ADR 0011 — Widgets QML próprios

- Status: Aceito (2026-12-15).
- Contexto: a etapa 3 pede a barra superior e os widgets da referência 2 (ADR 0009) com o mesmo nível de detalhe. Os widgets padrão do Plasma não chegam lá. Não existem menus "Locais" e "Sistema". O seletor de áreas de trabalho some com uma só área. O monitor do sistema não aceita os rótulos da referência. O player mostra um ícone grande de "parado". O relógio não tem a linha de progresso. O ADR 0008 usava só widgets padrão e deixou isso para esta etapa.
- Decisão:
  - Onze plasmoids próprios, com os IDs `org.graphiteblue.*`, em `src/plasma/plasmoids/<nome>/`:
    - na barra superior: `launcher` (lançador de aplicativos, desde 2026-12-16, no lugar do Kickoff), `places` (Locais), `session` (Sistema), `workspaces` (áreas de trabalho em pílula) e `topclock` (data e hora, com calendário);
    - na área de trabalho: `clock`, `player`, `system`, `network` e `weather` (Clima);
    - no dock: `dock`, com os apps fixos e abertos em cartões tingidos, o botão de aplicativos e a lixeira.
  - Espaçamento: o componente comum `Card` recua o conteúdo até `geometry.card_padding` e não o estica. As alturas seguem a grade de 16 px do Plasma (`design-system.md`).
  - Os pacotes usam só QML interpretado (`metadata.json` com `KPackageStructure` "Plasma/Applet", API mínima 6.0) e nada compilado, para não depender de uma versão exata do Plasma (`AGENTS.md`).
  - Cada widget tem uma view pura, que usa só QtQuick e recebe dados por propriedades e emite sinais, e um `main.qml` fino que liga a view ao Plasma. As views são testadas no `qml6` sem sessão; o `main.qml` passa pelo `qmllint` e pelo `plasmawindowed --smoke-test`.
  - Estilo: `common/contents/ui/Style.qml.in` é gerado dos tokens (cores, raios, espaçamento, fontes). Os ícones de traço ficam em `Glyph.qml` (QtQuick.Shapes, 24x24) e vieram dos glifos da prévia. Os componentes compartilhados (`Card`, `CardHeader`, `MenuRow`, `MenuLabel`) também ficam em `common/`. Um plasmoid não importa arquivos de outro, então o gerador copia `common/` para dentro de cada pacote.
  - O gerador ganha `[[bundle]]` em `src/components.toml`: uma lista de pastas de `src/` que vira uma pasta de saída. Arquivos `.in` são renderizados com os tokens; os demais são copiados. Cada arquivo é validado pela extensão (`.qml`/`.js` com checagem de pares, `.json`, `.xml`, `.svg`); extensão desconhecida, nome repetido e link simbólico interrompem o build.
  - O instalador inclui `plasma/plasmoids/` no componente `global-theme`. O script de layout usa os widgets próprios e se recusa a rodar, sem mudar nada, se algum não estiver em `knownWidgetTypes`.
  - Dados e ações, verificados no Plasma 6.8.4:

    | Widget | Fonte | Observação |
    |---|---|---|
    | Sistema e Rede | `org.kde.ksysguard.sensors` | sensores `cpu/all/usage`, `memory/physical/usedPercent`, `disk/all/usedPercent`, `network/all/download` e `/upload` |
    | Nome da rede | NetworkManager pelo D-Bus do sistema, só leitura (`org.kde.plasma.workspace.dbus`) | a resposta chega em `.value` |
    | Player | `org.kde.plasma.private.mpris` | módulo **privado**, o mesmo do widget de mídia padrão |
    | Menu Sistema | `org.kde.plasma.private.sessions` | módulo **privado**; sair, reiniciar e desligar pedem confirmação do Plasma |
    | Abrir aplicativos | `kstart --application` pelo motor `executable` do Plasma5Support | |
    | Áreas de trabalho | `org.kde.taskmanager.VirtualDesktopInfo` | troca por `org.kde.KWin.setCurrentDesktop` no D-Bus |
    | Locais | `Qt.openUrlExternally` | pastas XDG e `trash:/` |
    | Clima | motor `weather` do Plasma5Support | fonte `provedor\|weather\|lugar\|id` na configuração; a busca da cidade consulta `provedor\|validate\|texto` em todos os provedores; atualização a cada 30 min |
    | Lançador | `org.kde.plasma.private.kicker` (`RootModel` e `RunnerModel`) | módulo **privado**, o mesmo do Kickoff; categorias do menu do sistema (os nomes já vêm traduzidos pelo KDE, sem id fixo), busca pelos runners `krunner_services` e `krunner_systemsettings`, busca na web pelo `krunner_webshortcuts` (o buscador padrão dos atalhos web do KDE, ou o de um prefixo como `gg:`, aberto no navegador padrão; montar o endereço é local) e o endereço digitado pelo `locations` (sites, pastas, arquivos e `mailto:`; não roda comandos), em modelos separados porque, juntos, o Plasma esconde a busca na web quando há um endereço; clique direito com o `actionList` do modelo. `X-Plasma-Provides: org.kde.plasma.launchermenu` faz a tecla Meta e o `activateLauncherMenu` do dock o abrirem; lê as chaves `icon` e `menuLabel` do Kickoff. O painel é uma janela `PlasmaCore.Dialog` (moldura e Glass do tema) centralizada na tela da barra (`screenGeometry` do widget), não o popup do Plasma, que fica preso ao botão |
    | Dock | `org.kde.taskmanager.TasksModel` | apps agrupados, atalhos em `launchers`; cor do cartão pela cor dominante do ícone (`Kirigami.ImageColors`); o botão de aplicativos chama `org.kde.PlasmaShell.activateLauncherMenu` |
- Consequências:
  - Os três módulos privados podem mudar entre versões do Plasma. Se um widget quebrar, o widget padrão equivalente continua disponível e o layout pode voltar a ele.
  - Cada pacote leva uma cópia dos arquivos compartilhados (cerca de 20 KB), e o teste confere que as cópias são iguais.
  - O dock próprio não tem miniaturas de janelas, arrastar para reordenar nem o menu completo do gerenciador de tarefas padrão. O menu tem Nova janela, Fixar ou Remover do dock e Fechar.
  - `desktopNames` do `VirtualDesktopInfo` derruba o `plasmawindowed` offscreen (sem plataforma de janelas), então o seletor mostra números, não nomes.
  - Os ícones de `Glyph.qml` e os da prévia SVG são duas cópias do mesmo desenho; mudar um exige mudar o outro. `arrow-right` e `sparkle`, do lançador, existem só em `Glyph.qml`.
  - O modelo de busca do Plasma mantém os resultados da busca anterior até a nova terminar, mesmo com a busca vazia (verificado no Plasma 6.8.4). O lançador só abre um resultado com Enter quando a busca dele terminou; antes disso, o Enter espera por ela.
  - Todo texto que vem de fora sai como texto puro (`Text.PlainText`): no lançador, nomes e descrições de aplicativos, resultados da busca e o texto do botão; nos demais, título e artista da mídia, nome da rede, cidade e condição do tempo e o nome do app na dica do dock. Nas cidades da busca do Clima, que aparecem num botão sem `textFormat`, os sinais `<` e `>` saem do texto mostrado. `tests/test_plasmoids.py` confere com um servidor local que nenhum pedido sai. No modo padrão, o `Text` do QML interpreta HTML, e um `<img>` no nome de um `.desktop` faria o Plasma buscar a imagem na rede (verificado no Qt 6.12.1).
  - A busca na web só vale se os atalhos web do KDE estiverem ligados (o padrão); desligados, a opção da web não aparece. Com um endereço digitado, a linha mostra "Ir para …" (ou "Abrir …") e a busca na web lado a lado; sem aplicativo encontrado, Enter abre o endereço, e Ctrl+Enter é sempre a busca na web. Montar as duas opções não usa a rede (verificado sem interface de rede, num namespace isolado). O texto da linha é o do próprio KDE, já traduzido e com o nome do buscador.
  - O `PlasmaCore.Dialog` mede 0 por 0 até a primeira abertura (o tamanho só vem ao ficar visível; verificado no Plasma 6.8.4). O centro usa, até lá, o tamanho do conteúdo mais as margens da moldura (`CenteredDialog.qml`), e a janela volta ao centro quando o tamanho ou a tela mudam com ela aberta. O widget precisa de uma `fullRepresentation`, mesmo vazia: sem ela, o Plasma não cria o botão da barra.
  - A janela centralizada fecha ao perder o foco. Um clique no botão da barra com ela aberta a fecha antes do clique; o lançador ignora um novo pedido de abertura por 250 ms depois de fechar, para o clique não a reabrir.
  - O lançador não tem favoritos, recentes, ações de energia (ficam no menu Sistema) nem arrastar um app para a área de trabalho ou o dock.
