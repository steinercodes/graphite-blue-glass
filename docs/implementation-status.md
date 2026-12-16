# Estado de implementação

Última verificação: 2026-12-16.

Este documento compara as especificações com o conteúdo real do repositório. Um requisito só muda para "Implementado" com evidência registrada (arquivo, comando executado e resultado).

## Conteúdo real do repositório

- `themes/obsidiana/tokens.toml` e `themes/brasa/tokens.toml`: o Obsidiana, completo (paleta, papéis semânticos, terminal, geometria, tipografia, layout da área de trabalho, matizes, modos Glass e Solid e 53 regras de contraste), e o Brasa, derivado dele com destaque âmbar (ADR 0018).
- `src/`: `src/components.toml`; templates do esquema de cores do KDE, do esquema e do perfil do Konsole, das prévias em SVG (tema e área de trabalho), dos metadados do tema do Plasma e do tema global (metadados, `defaults` e script de layout); o ícone do lançador; `src/plasma/frames.toml` (molduras); e os dez widgets QML em `src/plasma/plasmoids/` (ADR 0011).
- `generator/matiz/`: biblioteca e CLI (`validate`, `build`, `contrast --glass-level`), com validadores de contraste, KConfig, SVG, JSON e molduras, o gerador de molduras do Plasma (`frames.py`) e o cálculo do nível Glass máximo legível.
- `scripts/matiz_install/` e `scripts/matiz-install`: instalador com `doctor`, `status`, `backup`, `install`, `mode`, `layout apply|dock|revert`, `restore` e `uninstall` (ADRs 0007 e 0008).
- `tests/`: testes unitários e de integração; o instalador é testado com HOME temporário e KDE simulado (`tests/fakes.py`).
- `vendor/fonts/`: Inter 4.1 e JetBrains Mono 2.304 (OFL), copiadas para `build/` com sha256 conferido (ADR 0010).
- `i18n/`: traduções dos textos em inglês, espanhol, italiano e alemão (ADR 0019).
- `vitral/`: o Vitral, gerenciador de arquivos em C++ com KDE Frameworks e QML (ADR 0014).
- `pyproject.toml`, `Makefile`, documentação e ADRs 0001 a 0019.

`editor/matiz_editor/` tem o editor: núcleo, ponte e interface QML/Kirigami. Componentes e mecanismos: `components.md`; decisão de escopo do Glass: ADR 0006.

## Evidências (2026-12-16)

| Verificação | Comando | Resultado |
|---|---|---|
| Lint | `make lint` (ruff e ShellCheck) | sem problemas |
| Formatação | `make format-check` (ruff e shfmt) | 81 arquivos já formatados; shfmt sem diferenças |
| Tipos | `make typecheck` (mypy strict) | sem problemas em 42 arquivos |
| Testes | `make test` | 823 aprovados; `make vitral-test`: 2 de 2 (QtTest com 69 casos) |
| Tokens e contraste | `make validate` | Obsidiana: 104 cores, 53 regras x 2 modos, 1370 arquivos validados, nível Glass 0,4 (máximo legível 1). Brasa: o mesmo, com máximo legível 0,94 |
| Traduções | `make i18n-check` | 1216 textos traduzidos em en, es, it, de |
| Molduras do Plasma | `xmllint --noout` nas 32 molduras e `rsvg-convert` do painel e do menu | válidas; geometria conferida visualmente |
| Idempotência | `make build` seguido de `make build-check` | nenhuma diferença |
| Estrutura do `.colors` | comparação com `/usr/share/color-schemes/BreezeDark.colors` | mesmas seções e chaves |
| SVG | `xmllint --noout` e `rsvg-convert` nas duas prévias | válidos e renderizados |
| Sensibilidade dos testes | mutações manuais na composição Glass e na proteção de edição | testes falharam, como esperado |
| Sensibilidade dos testes do instalador | mutações: sem alternar para recarregar, sem diário, backup sem hash, substituição sem consentimento | as 4 foram pegas |
| Script de layout | `tests/test_layout_script.py`: o script gerado executado no `qml6` (Qt 6.12.1, offscreen) contra uma API do Plasma simulada | 8 aprovados |
| Sensibilidade dos testes de layout | 9 mutações (antes da troca do reinício pelas duas passadas, que teve mais 5, todas pegas): sem reiniciar o Plasma depois do `layout apply`, restaurar com o shell rodando, ignorar o marcador de conclusão, não registrar o ponto de retorno, `restore` sem reiniciar o shell; no script, sem atalho global, sem filtro de apps, removendo widgets alheios, ignorando o bloqueio | as 9 foram pegas |
| Widgets QML | `qmllint --max-warnings 0` nos dez pacotes; views no `qml6` offscreen; `plasmawindowed --smoke-test` de cada widget com dados isolados (`testing.md`); busca de cidade do Clima contra os provedores reais | sem avisos; 16 testes aprovados; os dez carregaram sem erros; a busca por uma cidade de exemplo trouxe 18 lugares de 5 provedores. Prévias dos cartões e do dock renderizadas e conferidas |
| Sensibilidade dos testes dos widgets | 18 mutações: glifo inexistente, maiúsculas, data abreviada, volta nas áreas de trabalho, unidade de taxa, escala do gráfico, arredondamento, acesso fora do escopo, fonte fixa no estilo, binding quebrado, ID diferente da pasta; no gerador, nome repetido, link simbólico, `.in` não renderizado, XML não validado, pasta ausente, extensão desconhecida, sufixo `.in` mantido | as 18 foram pegas |
| Sensibilidade dos testes do Clima e do dock | 11 mutações: ícone `few-clouds` trocado, conversão °F→°C, dias da previsão, índice do identificador, status `valid` ignorado, dia da semana minúsculo, glifo inexistente num ternário, comando `dock` sem o dock próprio; no layout, posição na tela inteira, coluna de baixo arredondada para cima, dock sempre visível sem reservar espaço | as 11 foram pegas |
| Sensibilidade dos testes da decoração | 6 mutações: `install` perdendo o registro, `uninstall` sem desfazer, registro regravado a cada `apply`, KWin sem reler, registro adulterado aceito, `BorderSizeAuto` ligado | as 6 foram pegas |
| Sensibilidade dos testes do Kvantum, dos ícones e do `style` | 14 mutações: troca de modo sem regravar o tema, sem checar `$XDG_DATA_HOME`, sem checar o Kvantum, sem exigir o componente `kvantum`, ícones no componente errado, `install` e registro perdendo `style`, conferência cruzada sem molduras ou indicadores, ícones sem os tamanhos pequenos, nomes repetidos aceitos, caminho SVG sem validação, pequenos sem a cor do tipo (versão anterior), filtro `byte` em minúsculas; depois do redesenho em traço, mais 5: pastas grandes sem o contorno comum, pequenos na cor das pastas, traço dos grandes igual ao dos pequenos (escapou na primeira vez; o teste passou a conferir as espessuras), `dolphin apply` sem `PreviewSize`, conferência cruzada sem interiores | as 19 foram pegas |
| Sensibilidade dos testes do Vitral | Mutações de 2026-12-15, cada uma recompilada e testada: componente `vitral` com o prefixo errado no instalador; no C++, posição da aba nova, fechar o painel ativo, gravidade do estado no Git, origem de renomeado no Git, zeros do número no lote, seleção por retângulo somando sempre, refino de busca no histórico, soltar na própria pasta, contador do lote; fase 3: aba provisória do `--daemon`, itens repetidos no "mostrar na pasta", seleção imediata numa pasta já listada, rolar até a seleção, URL sem esquema, linhas dos detalhes; no instalador (`vitral apply`): remover o serviço no revert, apagar as pastas criadas, recusar arquivo de serviço alheio, caminho inseguro no `Exec=`, procurar o `.desktop` em `$XDG_DATA_HOME`, plano do revert | todas pegas (as que escaparam na primeira rodada levaram a testes mais fortes: origem no Git e soltar na própria pasta, na fase 2; seleção imediata, rolar até a seleção e plano do revert, na fase 3) |
| Sensibilidade dos testes do Dolphin | 8 mutações: grupo aninhado num só `--group`, `install` perdendo o registro, KWin relido sem necessidade, registro não lido do arquivo, `uninstall` só da decoração, registro de outro conjunto aceito, registro regravado a cada `apply`, KDE simulado sem grupos aninhados | as 8 foram pegas |
| Prévia da etapa 2 | `rsvg-convert` das três cenas (2560x1080) nos dois modos | renderizada; aprovada pelo usuário em 2026-12-15 |
| Instalador no desktop real | `doctor`, `install --dry-run` e, com autorização, `install --yes` | primeiro `--dry-run` recusado, como esperado, pelo teste manual ainda aplicado; depois de desfeito, instalação concluída com backup (`compatibility.md`) |

O esquema de cores e o tema do Plasma foram aplicados à mão em testes autorizados (`compatibility.md`). O tema está instalado pelo instalador desde 2026-12-15, no modo Glass.

## Requisitos

| Área | Requisito | Origem | Estado |
|---|---|---|---|
| Tokens | `themes/<tema>/tokens.toml` como fonte única de cores, tipografia, métricas, opacidades e estados de cada tema | ADR 0001, ADR 0018 | Implementado |
| Tokens | Tokens para hover, foco, pressionado, selecionado, desabilitado e erro | `design-system.md` | Parcial: falta "pressionado" e cores de estado próprias para a seleção |
| Tokens | Tokens de tipografia, raios, bordas, espaçamentos e dimensões de controles | `design-system.md` | Implementado; só a prévia os usa por enquanto |
| Tokens | Esquema dos tokens e sua validação | ADR 0001 | Implementado |
| Gerador | Biblioteca e CLI determinísticas e idempotentes, saída em `build/<tema>/glass` e `build/<tema>/solid` | ADR 0003, ADR 0018 | Implementado |
| Gerador | Modo de validação sem escrita | `development.md` | Implementado (`validate`, `build --check`) |
| Validadores | Contraste (inclusive sobre superfícies translúcidas), KConfig, SVG e referências internas | `architecture.md` | Implementado |
| Validadores | Referências a assets externos (arquivos SVG do Plasma, Kvantum, Aurorae) | `testing.md` | Kvantum: o build confere cada elemento do `.kvconfig` no SVG. Plasma e Aurorae: não implementado |
| Componentes | Vitral: gerenciador de arquivos que substitui o Dolphin (ADR 0014) | ADR 0014 | Fase 1 implementada em `vitral/` (C++20, Qt 6.12.1, KF 6.33):
  - listagem e ordenação pelo KIO, locais do KDE com dispositivos e rede, contagem em segundo plano;
  - operações por jobs do KIO com desfazer (Ctrl+Z), lixeira com restaurar e esvaziar, menu de contexto com "Abrir com" e ações de serviço, propriedades, terminal;
  - miniaturas, busca sem acentos, grade e lista, painel de detalhes, digitar para achar e atalhos do Dolphin;
  - tema gerado (`[[apptheme]]`) e componente `vitral` do instalador.
  
  Fase 2 implementada:
  - abas (Ctrl+T, Ctrl+W, Ctrl+Shift+T reabre, arrastar reordena, botão do meio abre pasta em aba) e painel dividido (F3, Shift+F5/F6 copia ou move para o outro lado);
  - caminho clicável que vira campo de texto (Ctrl+L), visão em colunas (Ctrl+3), zoom em cinco tamanhos;
  - seleção por retângulo, arrastar e soltar entre painéis, locais e outros apps, com o menu mover/copiar/vincular;
  - visualização rápida (Espaço), renomear em lote com prévia e desfazer, busca em subpastas por nome ou conteúdo (worker `filenamesearch`), estado do Git e ramo.
  
  
  Fase 3 implementada:
  - D-Bus `org.freedesktop.FileManager1` e modo `--daemon`; uma janela só, com outra execução virando abas;
  - `make vitral-install`/`vitral-uninstall`, e `matiz-install vitral apply`/`revert` (`mimeapps.list` e serviço D-Bus), testados com o KDE simulado;
  - ativação pelo D-Bus verificada num barramento isolado; medição contra o Dolphin (`compatibility.md`).
  
  - Testes: 60 em QtTest (com HOME temporário e barramento D-Bus próprio, `vitral/tests/isolated.sh`), 10 em Python do tema e 27 do `vitral apply`. Build oficial com CMake verificado em 2026-12-16 (`make vitral`, `vitral-test`, `vitral-install`); instalado em `~/.local` com autorização. Aberto no Wayland real.
  - `vitral apply` aplicado no desktop em 2026-12-16, com autorização; "mostrar na pasta" conferido na sessão real.
  - Atalho Meta+E passado ao Vitral pelo `vitral apply` (kglobalaccel), aplicado e conferido no desktop em 2026-12-16 |
| Componentes | Dolphin: área de arquivos legível, transparência só na periferia, conforme suporte real | `design-system.md` | Ajustes por `dolphin apply` aplicados no desktop em 2026-12-15. Estilo Kvantum gerado e ícones de pastas (ADR 0012), com `style apply`/`revert` testados com o KDE simulado e o Dolphin real capturado com o plugin compilado localmente (`compatibility.md`). Pacote `kvantum` instalado e `style apply` aplicado no desktop em 2026-12-16, com autorização |
| Componentes | Esquema de cores do KDE | `components.md` | Gerado, com alfa no cabeçalho em Glass; aplicado e em uso no desktop de referência desde 2026-12-15 (`ObsidianaGlass` desde 2026-12-16). Sem revisão visual registrada, aplicativo por aplicativo |
| Glass | Nível ajustável com mínimo e máximo, padrão discreto, faixa inteira legível | pedido de 2026-12-15 | Implementado nos tokens, no gerador e no editor (página do Glass limitada ao máximo legível, `matiz_editor.bridge.glassLevel`/`glassRange`) |
| Componentes | Esquema e perfil do Konsole | `components.md` | Gerados, instalados e definidos como perfil padrão no desktop de referência (2026-12-16). Sem revisão visual registrada |
| Componentes | Tema do Plasma (painel, menus, dicas, widgets) | `components.md`, ADR 0006 | Gerado e aplicado no ambiente de teste; translucidez confirmada com blur (`compatibility.md`) |
| Componentes | Demais elementos do tema do Plasma (botões, campos, barras de rolagem do shell) | `components.md` | Não implementado; vêm do Breeze com as cores do tema |
| Componentes | Tema global (look-and-feel) com layout: barra superior, dock, lançador na tecla Meta, widgets da área de trabalho | `components.md`, ADR 0008 | Gerado, instalado e aplicado no desktop (`compatibility.md`); `layout dock` e `layout revert` só com KDE simulado |
| Layout | Posição do dock ajustável (embaixo, esquerda, direita) | pedido de 2026-12-15 | Implementado nos tokens, em `layout dock` e no editor (seção Layout, campo derivado do esquema); falta usar no desktop real |
| Layout | Menus "Locais" e "Sistema", áreas de trabalho em pílula, data e hora, relógio, player, Sistema e Rede como na referência 2 | ADR 0009, pedido de 2026-12-15 | Implementado com widgets próprios (ADR 0011): Locais, Sistema (menu), áreas de trabalho, data e hora, dock com cartões tingidos e lançador desenhado na barra; relógio, player, Sistema, Rede e Clima próprio na área de trabalho. Aplicados no desktop de referência (conferido em 2026-12-16 pela API de scripts do Plasma, só leitura) |
| Identidade | Papel de parede desenhado com a paleta e cursores minimalistas gerados dos tokens, com `wallpaper apply\|revert` e `cursors apply\|revert` (etapa 7) | ADR 0015, pedido de 2026-12-16 | Gerados e testados (`tests/test_cursors.py`, `tests/test_identity.py`: scripts do papel de parede no motor JS do Qt e instalador com o KDE simulado; 3 mutações do instalador pegas). Papel de parede em PNG desenhado no build desde 2026-12-16 (`tests/test_raster.py`: validação, desenho real reproduzível, aviso do QtSvg reprova). Prévias renderizadas com o QtSvg; cursores aprovados pelo usuário em 2026-12-16, papel de parede redesenhado e em avaliação. XCursor gerado de verdade com o `xorg-xcursorgen` 1.0.9 (instalado pelo usuário em 2026-12-16): 113 arquivos por modo, 11 tamanhos, reprodutível (`matiz build --check`) e com o teste da conversão real passando (522 testes, nenhum pulado). Aplicados no desktop de referência em 2026-12-16 (Plasma 6.8.4, Wayland): `wallpaper apply` em todas as áreas de trabalho e na tela de bloqueio; `cursors apply` depois de mover o tema para `~/.icons`, já que o `plasma-apply-cursortheme` recusou o tema em `~/.local/share/icons`. Conferido com `plasma-apply-cursortheme --list-themes` (Graphite Blue, tema atual) e `kcminputrc` (`GraphiteBlue-cursors`) |
| Identidade | Tela de abertura gerada dos tokens com `splash apply\|revert`; tela de login como tema do SDDM com `scripts/matiz-system` (etapa 8) | ADR 0016, pedido de 2026-12-16 | Gerados e testados: `tests/test_splash.py` (`ksplashqml` 6.8.4 sem tela, `qmllint`, progresso por etapa, instalador simulado), `tests/test_sddm.py` (fluxo de login com o SDDM simulado, `qmllint`, `sddm-greeter-qt6` 0.21 em modo de teste) e `tests/test_system.py` (raiz falsa, `systemctl` simulado, verificação do tema no greeter real antes da troca); revisão de 2026-12-16 com casos de borda (sem resposta do SDDM, mensagem do PAM, usuários ocultos, foto genérica, envio duplo) e reanálise com o código do SDDM 0.21 (todas as telas, Caps Lock em Wayland, sequência real da senha errada, resposta tardia, sem sessões, último usuário); `splash apply` exige o `Splash.qml` instalado; mutações pegas em todos. Aplicado no desktop de referência em 2026-12-16, com autorização: `splash apply` e `matiz-system install --mode glass` e `enable` (SDDM 0.21 no próximo boot; o tema abriu sem erros no greeter como usuário `sddm`). Primeiro boot com o SDDM confirmado pelo usuário em 2026-12-16 (login real, NVIDIA RTX 4060 Ti, Wayland) |
| Modos | Glass e Solid com mesma geometria e hierarquia | `design-system.md`, DoD | Implementado nos artefatos gerados (testado) |
| Editor | Edição de tokens com prévia Glass/Solid e contraste em tempo real | `editor.md` | Implementado (`matiz_editor.bridge` e `qml/`, PySide6 6.12.1): seções, controles derivados do esquema, página do Glass limitada ao máximo legível, página de contraste com falhas primeiro, prévia Glass/Solid sobre gradiente ou imagem, diálogo da diferença antes de salvar; o build roda em segundo plano, sem congelar a janela. 13 testes da ponte e do aplicativo offscreen, sem avisos do QML; 5 mutações pegas. Diferenças em `editor.md` |
| Editor | Aplicar e desfazer o tema pelo editor, com senha de administrador para o sistema | pedido de 2026-12-16, `editor.md` | Implementado (`matiz_editor.actions`, página Aplicar): plano do instalador numa janela antes de cada ação, `pkexec` para a tela de login, estado por `status --json`, nada aplicado sem salvar, plano de uso único. `tests/test_editor_actions.py`: cada comando validado no parser real, ponta a ponta pela ponte com o instalador real (HOME temporário, KDE simulado, raiz falsa, senha confirmada e cancelada); 10 mutações pegas. Estado real lido sem mudar nada em 2026-12-16; nenhuma ação rodada no desktop pelo editor ainda |
| Editor | Desfazer/refazer, diff antes de salvar, gravação atômica, recusa de arquivos inválidos | `editor.md` | Implementado e testado (`matiz_editor.session`, 17 testes; 8 mutações pegas): sobreposição, validação, contraste com grau AA, faixa segura do Glass, desfazer/refazer com edições contínuas agrupadas, diferença, gravação atômica com `.bak`, somente leitura em arquivo inválido, build |
| Temas | Um tema por pasta (`themes/`), herança (`extends`), build com todos os temas, troca de tema no instalador, no `matiz-system` e no editor; Obsidiana (antigo Graphite Blue) e Brasa | ADR 0018, pedido de 2026-12-16 | Implementado e testado: `tests/test_themes.py` (13: herança, ciclo, base ausente, chaves e meta desconhecidas, contraste herdado, nomes que não viram caminho, ids repetidos, layout do build e limpeza do build antigo), `tests/test_theme_switch.py` (21: troca com tudo aplicado, troca interrompida nas etapas e na escrita dos arquivos, volta ao tema anterior depois de uma falha (`install` e `mode`), escolhas das Configurações do Sistema reapontadas, `status` e `uninstall` sem build legível, desinstalar depois da troca, escolhas do usuário mantidas, `--no-apply` recusado, falha no meio repetível, tema desconhecido, registro de antes dos temas, chaves novas de um conjunto registradas antes de gravadas), 11 testes novos em `tests/test_system.py` (inclui manifesto ilegível, links no build, nome forjado e `/etc/sddm.conf`), 2 em `tests/test_install_units.py`, 4 do editor e 10 de nomes de tema em `tests/test_themes.py`; 11 mutações do instalador, 5 do `matiz-system` e 4 do editor pegas, mais 12 das correções da revisão de 2026-12-16 (dois revisores independentes). Desinstalação com o registro real, numa cópia em HOME temporário com o KDE simulado: 793 arquivos removidos, configurações de volta e nada citando GraphiteBlue; o mesmo depois da troca. Planos de `uninstall`, de cada `revert` e do `matiz-system revert` idênticos aos da versão 5ec988c (`--dry-run` na máquina real). Simulação na máquina de referência (`install --mode glass --dry-run` e `matiz-system install --theme obsidiana --mode glass --dry-run`, 2026-12-16): troca do Graphite Blue pelo Obsidiana, remoção só dos arquivos com o id antigo. Aplicado no desktop de referência em 2026-12-16 (Plasma 6.8.4, Wayland, SDDM 0.21): `matiz-install install --mode glass` trocou o Graphite Blue pelo Obsidiana (sessão, Dolphin, estilo, tela de abertura, cursores e papel de parede reapontados; nenhuma configuração cita mais `GraphiteBlue`), e `pkexec matiz-system install --theme obsidiana --mode glass` trocou a tela de login, conferida no greeter de teste, e removeu as pastas `GraphiteBlue` do sistema |
| Textos no idioma do sistema | Português, inglês, espanhol, italiano e alemão; inglês nos demais. Vale para widgets, tela de login, Vitral, editor, instalador, `matiz-system`, gerador, metadados, rótulo do lançador e lançadores em shell | ADR 0019, pedido de 2026-12-16 | Implementado e testado: 1216 textos marcados, traduzidos nos quatro catálogos de `i18n/`; `make i18n-check` OK. `tests/test_i18n.py` (63): escolha do idioma igual à do Qt, leitura e escrita dos `.po`, marcadores, extração e recusas, catálogo ilegível sem recursão, `Strings.js` carregado no `qml` do Qt 6.12.1 em cada idioma, metadados, filtro `translations`, status traduzido só na exibição, `--help` do instalador em inglês e em francês (que cai no inglês). Também `tests/test_layout_script.py` (rótulo do lançador pelo `locale` do Plasma, que dá `pt_BR` na máquina de referência) e `loadLanguage`, `chooseLanguage` e `parsePo` em `vitral/tests/test_vitral.cpp`. Uma mutação da proteção contra recursão foi pega. Conferido em 2026-12-16, com HOME de teste e fora da tela: Vitral em alemão e inglês, editor em espanhol, `matiz-install status` em en/de/es/it/fr e `matiz-system status` em alemão. Aplicado no desktop de referência em 2026-12-16: `matiz-install install --mode glass` (9 arquivos criados e 27 atualizados: Strings.js e metadados dos widgets), `make vitral-install` (o `vitral --help` sai em alemão com `LANG=de_DE.UTF-8`) e `pkexec matiz-system install --theme obsidiana --mode glass` (tela de login com Strings.js, conferida no greeter de teste antes da troca). O sistema está em português, então os textos visíveis não mudam |
| Scripts | `doctor`, `backup`, `install`, `mode glass\|solid`, `layout`, `fonts`, `restore`, `uninstall` | `installation.md` | Implementado e testado com KDE simulado; no desktop real: `doctor`, `install` (inclusive a troca de tema), `layout apply`, `fonts apply` `mode solid` com a volta por `mode glass`, `layout dock left` e `bottom`, `layout revert` e `restore` do backup que ele fez (2026-12-16). Falta usar `uninstall` no desktop (testado numa cópia do registro real) |
| Scripts | Manifesto de propriedade dos arquivos, escrita atômica, validação de caminhos | `installation.md` | Implementado (ADR 0007) |
| Testes | Testes de ambiente (Plasma real) | `testing.md` | Não implementado |
| Ferramentas | `pyproject.toml` e `make test`, `lint`, `format-check`, `validate`, `check` | `testing.md` | Implementado |

## Questões resolvidas

| Questão | Resolução |
|---|---|
| Local dos validadores (`generator/` ou `validators/`) | `generator/matiz/validators/` e `generator/matiz/build.py` (ADR 0003) |
| Fonte ou saída gerada em `src/` | `src/` é só fonte; a saída vai para `build/`, não versionado (ADR 0003) |
| Nome do design system | "Obsidiana" (modos Glass e Solid), antes "Graphite Blue"; os nomes anteriores ficaram registrados em `design-system.md` (ADR 0018) |
| Nome da ferramenta | Matiz, gerenciador de temas; os identificadores da ferramenta gravados nas máquinas não mudam (ADR 0017, 2026-12-16) |
| Status do ADR 0001 | Aceito |
| Linguagem dos scripts | Python sobre a biblioteca do gerador (ADR 0003) |
| Paleta | Medida na referência 2 e ajustada onde o contraste não passa (ADR 0009, `design-system.md`) |
| Controle de versão | Repositório git iniciado em 2026-12-15 |
| Tecnologia do editor | PySide6 + QML/Kirigami (ADR 0004 aceito) |
| Personalizações do usuário | Arquivo de sobreposição no perfil do usuário (`editor.md`) |
| Decoração de janela | Breeze, sem Aurorae (ADR 0006, substitui o 0005) |
| Identidade git | Configurada só neste repositório |
| Ordem das etapas | Instalador, layout (barra superior, dock, lançador), lançador próprio, editor, Dolphin, identidade completa (pedido de 2026-12-15) |
| SDDM ou Plasma Login Manager | O desktop de referência vinha com o Plasma Login Manager 6.8.4, sem temas (verificado em 2026-12-16); a tela de login do tema é do SDDM, a pedido do usuário (ADR 0016) |
| Contraste da seleção como indicação de estado | Mantido como está, por decisão do usuário (2026-12-16): o texto selecionado passa (4,5:1 ou mais); o fundo da seleção sobre o conteúdo fica em 2,03:1 (`#4C475D` sobre `#141621`) e o da seleção inativa em 1,59:1, abaixo dos 3:1 da WCAG para indicar estado sem texto, para preservar a seleção "quase neutra" da referência |
| SDDM em uso | Trocado em 2026-12-16 (`matiz-system enable`); o primeiro boot funcionou, segundo o usuário (caminho de volta em `installation.md`) |
| Instalação do PySide6 | Instalado, com autorização: `pyside6` 6.12.1 (conferido com `pacman -Q` em 2026-12-16) |
| Aparência dos widgets padrão (monitor e player do Plasma) | Superada: a barra e a área de trabalho usam os widgets próprios (ADR 0011) |

## Questões em aberto

1. **Versão mínima de Python.** Declarada como 3.11 em `pyproject.toml` (exigência de `tomllib`), mas só o Python 3.14.10 foi testado.
2. **Intensidade máxima do Glass.** Com a política do pior wallpaper (branco), mesmo o nível 1 é discreto (0,82 a 0,90 nas superfícies com texto). Uma translucidez mais visível exige mudar essa política.
3. **Cores de estado sobre a seleção.** O grupo `Selection` do esquema de cores reutiliza as cores de link, erro, aviso e positivo, que têm contraste baixo sobre o fundo de seleção.
4. **Ambiente de teste diferente da referência.** A sessão usada nos testes renderiza por software (`llvmpipe`, 1280×800), não na RTX 4060 Ti a 2560×1080 citada em `AGENTS.md`. Sombras, margens e o desempenho do blur ainda precisam ser avaliados no hardware de referência.
5. **Operações do instalador ainda não usadas no desktop:** `uninstall` (testado numa cópia do registro real, em HOME temporário). `layout dock left` e `bottom` usados no desktop em 2026-12-16, com os apps fixados e a cidade do Clima mantidos; `layout revert` voltou ao painel padrão de antes do Matiz, e `restore` do backup que ele fez trouxe de volta o layout exato e, com a correção do mesmo dia, o ponto de volta no registro. `mode solid` usado no desktop de referência em 2026-12-16: esquema de cores, tema do Plasma, Kvantum e tela de abertura passaram a `ObsidianaSolid` (conferido com `kreadconfig6`), sem reiniciar o Plasma; `mode glass` voltou tudo a `ObsidianaGlass`. A releitura de um tema regenerado também funcionou (`install` de 2026-12-16, sem cache aparente).
6. **Layout no desktop real.** Aplicado em 2026-12-15 (`compatibility.md`); `layout dock` e `layout revert` usados em 2026-12-16 (questão 5). Falta confirmar apertando a tecla Meta depois de um `restore` do layout (o atalho global fica no kglobalaccel, fora dos arquivos restaurados).
7. **Vitral numa montagem de rede que parou de responder.** A contagem de itens das pastas roda em threads; ao fechar, o Vitral espera a contagem em andamento, e um `readdir` preso numa montagem NFS morta segura o fechamento. A listagem pelo KIO tem o mesmo limite.
