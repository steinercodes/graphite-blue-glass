# ADR 0011 — Widgets QML próprios

- Status: Aceito (2026-12-15).
- Contexto: a etapa 3 pede a barra superior e os widgets da referência 2 (ADR 0009) com o mesmo nível de detalhe. Os widgets padrão do Plasma não chegam lá. Não existem menus "Locais" e "Sistema". O seletor de áreas de trabalho some com uma só área. O monitor do sistema não aceita os rótulos da referência. O player mostra um ícone grande de "parado". O relógio não tem a linha de progresso. O ADR 0008 usava só widgets padrão e deixou isso para esta etapa.
- Decisão:
  - Oito plasmoids próprios, com os IDs `org.graphiteblue.*`, em `src/plasma/plasmoids/<nome>/`:
    - na barra superior: `places` (Locais), `session` (Sistema), `workspaces` (áreas de trabalho em pílula) e `topclock` (data e hora, com calendário);
    - na área de trabalho: `clock`, `player`, `system` e `network`.
  - O Clima continua com o widget padrão do Plasma por enquanto.
  - Os pacotes usam só QML interpretado (`metadata.json` com `KPackageStructure` "Plasma/Applet", API mínima 6.0) e nada compilado, para não depender de uma versão exata do Plasma (`AGENTS.md`).
  - Cada widget tem uma view pura, que usa só QtQuick e recebe dados por propriedades e emite sinais, e um `main.qml` fino que liga a view ao Plasma. As views são testadas no `qml6` sem sessão; o `main.qml` passa pelo `qmllint` e pelo `plasmawindowed --smoke-test`.
  - Estilo: `common/contents/ui/Style.qml.in` é gerado dos tokens (cores, raios, espaçamento, fontes). Os ícones de traço ficam em `Glyph.qml` (QtQuick.Shapes, 24x24) e vieram dos glifos da prévia. Os componentes compartilhados (`CardHeader`, `MenuRow`, `MenuLabel`) também ficam em `common/`. Um plasmoid não importa arquivos de outro, então o gerador copia `common/` para dentro de cada pacote.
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
- Consequências:
  - Os dois módulos privados podem mudar entre versões do Plasma. Se um widget quebrar, o widget padrão equivalente continua disponível e o layout pode voltar a ele.
  - Cada pacote leva uma cópia dos arquivos compartilhados (cerca de 20 KB), e o teste confere que as cópias são iguais.
  - `desktopNames` do `VirtualDesktopInfo` derruba o `plasmawindowed` offscreen (sem plataforma de janelas), então o seletor mostra números, não nomes.
  - Os ícones de `Glyph.qml` e os da prévia SVG são duas cópias do mesmo desenho; mudar um exige mudar o outro.
