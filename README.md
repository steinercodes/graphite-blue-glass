# Matiz

Gerenciador de temas para o KDE Plasma 6. Cada tema nasce de um arquivo central de tokens (cores, medidas, fontes, transparência) e vira, de uma vez, o esquema de cores, o tema do Plasma, a barra e o dock, os widgets, o estilo dos aplicativos, o perfil do Konsole, os cursores, o papel de parede, a tela de abertura e a tela de login. Tudo é instalado com backup e pode ser desfeito.

![Obsidiana Glass: barra superior, dock, widgets, gerenciador de arquivos e terminal](docs/images/preview-obsidiana-glass-desktop.png)

O Matiz traz dois temas, cada um em dois modos:

- **Obsidiana**: grafites quase pretos, bordas finas e destaque lilás.
- **Brasa**: derivado do Obsidiana, com destaque âmbar.
- **Glass**: barra, dock, menus, dicas e terminal translúcidos, com o desfoque do KWin por trás.
- **Solid**: superfícies opacas e sem desfoque, o modo mais leve e de leitura mais firme.

Além dos temas, o Matiz tem três aplicativos próprios:

- as **Configurações do Matiz**, que substituem a moldura das Configurações do Sistema;
- o **editor do tema**, com prévia ao vivo e trava de contraste;
- o **Vitral**, um gerenciador de arquivos que segue o tema.

> **Estado:** em desenvolvimento, em uso no desktop de referência. O que já foi verificado no Plasma real está em [`docs/compatibility.md`](docs/compatibility.md), e o que falta, em [`docs/implementation-status.md`](docs/implementation-status.md).

## Sumário
- [Galeria](#galeria)
- [Configurações do Matiz](#configurações-do-matiz)
- [Editor do tema](#editor-do-tema)
- [Vitral](#vitral)
- [Requisitos](#requisitos)
- [Começar](#começar)
- [Instalar pelo terminal](#instalar-pelo-terminal)
- [Desfazer](#desfazer)
- [Tela de login](#tela-de-login)
- [Como funciona](#como-funciona)
- [Idiomas](#idiomas)
- [Desenvolvimento](#desenvolvimento)
- [Documentação](#documentação)
- [Segurança](#segurança)

## Galeria

As prévias abaixo são ilustrações que o próprio gerador desenha a partir dos tokens de cada tema (`build/<tema>/<modo>/preview/`). Elas mostram o layout e as cores, não capturas da tela.

| Obsidiana Glass | Obsidiana Solid |
|---|---|
| ![Obsidiana Glass](docs/images/preview-obsidiana-glass-desktop.png) | ![Obsidiana Solid](docs/images/preview-obsidiana-solid-desktop.png) |

| Brasa Glass | Lançador (tecla Meta) |
|---|---|
| ![Brasa Glass](docs/images/preview-brasa-glass-desktop.png) | ![Lançador de aplicativos do Obsidiana](docs/images/preview-obsidiana-glass-launcher.png) |

A área de trabalho do Matiz tem:

- uma barra superior com o lançador, as áreas de trabalho, as configurações rápidas (rede, som e energia), o relógio, o sino e a engrenagem da sessão;
- um dock embaixo ou na lateral, que se esconde sob as janelas;
- widgets de sistema, rede, clima e música.

Cada tema aplica as mesmas cores aos aplicativos KDE, como o Dolphin e o Konsole:

| Obsidiana | Brasa |
|---|---|
| ![Aplicativos com o Obsidiana Glass](docs/images/preview-obsidiana-glass-apps.png) | ![Aplicativos com o Brasa Glass](docs/images/preview-brasa-glass-apps.png) |

## Configurações do Matiz

![Configurações do Matiz, página Aparência](docs/images/settings-appearance.png)

As Configurações do Matiz são um app de configurações no padrão visual do tema. Elas ficam no lugar da moldura das Configurações do Sistema do KDE, que continuam instaladas (ADR 0020). A lateral tem duas seções:

**Matiz**
- Aparência: tema, modo Glass ou Solid e transparência.
- Papel de parede.
- Dock e widgets.
- Atalhos.
- Editor do tema.
- Aplicar no desktop: instalar, trocar de modo, desfazer e a tela de login, com o plano numa janela antes de cada passo.
- Sobre.

**Computador**
- Som, Rede, Bluetooth, Tela e brilho, Luz noturna, Energia e Notificações.
- São as mesmas fontes de dados das configurações rápidas da barra, com os módulos do KDE em "Mais opções".

| Dock e widgets | Som |
|---|---|
| ![Página Dock e widgets](docs/images/settings-dock.png) | ![Página Som](docs/images/settings-sound.png) |

Abaixo dessas seções, a lateral lista todas as categorias das Configurações do Sistema. Cada módulo do KDE (cores, teclado, contas, impressoras...) abre dentro do app, na mesma janela e com o tema:

![Módulo Cores do KDE dentro das Configurações do Matiz](docs/images/settings-kde-module.png)

Depois de `make settings-install`, a barra, o sino, a bandeja, o menu da sessão e as buscas do lançador passam a abrir este app; sem ele, abrem as Configurações do Sistema, como antes. O app fica numa janela só: uma chamada nova vai para a janela aberta, que vem para a frente na página pedida. Detalhes em [`docs/settings.md`](docs/settings.md).

## Editor do tema

![Editor do tema, aba Paleta, com a prévia Glass](docs/images/settings-editor.png)

O editor mostra todas as cores, medidas e fontes do tema, com a prévia ao vivo em Glass e Solid. As abas são:

- paleta e papéis de cor;
- geometria, tipografia e efeitos;
- decoração das janelas, Dolphin e layout;
- terminal e cores ANSI;
- contraste.

Nada é gravado sem Salvar. Nenhuma edição que deixe algum texto ilegível pode ser salva: o contraste de cada par de cores é conferido antes. As personalizações ficam num arquivo à parte, então o tema original continua no repositório. A página "Aplicar no desktop" instala o tema com elas. Detalhes em [`docs/editor.md`](docs/editor.md).

## Vitral

![Vitral, o gerenciador de arquivos do Matiz](docs/images/vitral.png)

O Vitral é o gerenciador de arquivos do Matiz (ADR 0014), em C++ com KDE Frameworks, KIO e QML. Ele segue as cores e o modo do tema instalado e oferece:

- visualizações em ícones, lista e colunas;
- painel de detalhes e prévia rápida;
- abas e painel dividido (F3);
- busca e renomeação em lote;
- lixeira, unidades e rede.

`make vitral vitral-install` instala o Vitral em `~/.local`, e `matiz-install vitral apply` o torna o gerenciador de arquivos padrão (dá para voltar com `vitral revert`).

## Requisitos

Verificado no ambiente de referência; outras versões não foram testadas:

| Item | Versão verificada |
|---|---|
| Sistema | CachyOS |
| KDE Plasma | 6.8.4, sessão Wayland |
| Qt | 6.12.1 |
| KDE Frameworks | 6.33.0 |
| Python | 3.11 ou superior |
| PySide6 | 6.12.1 (editor, Configurações e o desenho do papel de parede) |
| Kvantum | 1.1.9 (estilo dos aplicativos, ADR 0012) |
| Dolphin e Konsole | 26.12.0 |

Para compilar os módulos em C++ (Vitral e Configurações), também são necessários `cmake` e `extra-cmake-modules`, além do KIO, do Kirigami e do KCMUtils do KF6. Para gerar os cursores: `kcursorgen` (pacote `breeze`) e `xcursorgen`. A lista completa de dependências por comando está em [`docs/installation.md`](docs/installation.md#dependências).

## Começar

```sh
git clone https://github.com/steinercodes/graphite-blue-glass.git
cd graphite-blue-glass
make build                # gera build/<tema>/glass e build/<tema>/solid (não instala nada)
make settings             # compila o módulo das Configurações do Matiz
make settings-install     # comando matiz-settings e atalho no lançador, em ~/.local
matiz-settings            # abre o app; instale o tema em "Aplicar no desktop"
```

Para só olhar, sem instalar nada: `make settings-run` abre as Configurações com o tema gerado (`THEME=brasa` e `MODE=solid` escolhem outro), e `make vitral-run` abre o Vitral.

## Instalar pelo terminal

O instalador (`scripts/matiz-install`) faz o mesmo que a página "Aplicar no desktop". Tudo fica nas pastas do usuário, sem sudo, e cada operação mostra o plano e pede confirmação antes de mudar algo.

```sh
scripts/matiz-install doctor                      # diagnóstico, só leitura
scripts/matiz-install install --dry-run           # mostra o plano e não muda nada
scripts/matiz-install install --mode glass        # instala o Obsidiana Glass
scripts/matiz-install install --theme brasa       # troca para o Brasa
scripts/matiz-install mode solid                  # troca de modo
scripts/matiz-install layout apply                # barra superior, dock e widgets
scripts/matiz-install status                      # o que está instalado e aplicado
```

Os demais ajustes são opcionais e cada um tem o seu `revert`:

| Comando | O que aplica |
|---|---|
| `fonts apply` | Inter e JetBrains Mono em todos os aplicativos |
| `decoration apply` | decoração das janelas (título à esquerda, botões maiores, contorno fino) |
| `dolphin apply` | barra de ferramentas e visualização do Dolphin |
| `style apply` | estilo Kvantum e ícones de pastas do tema nos aplicativos Qt |
| `wallpaper apply` | papel de parede "Noite na serra" nas áreas de trabalho e na tela de bloqueio |
| `cursors apply` | cursores do tema |
| `splash apply` | tela de abertura |
| `vitral apply` | o Vitral como gerenciador de arquivos padrão |

A referência completa, com os componentes e as garantias, está em [`docs/installation.md`](docs/installation.md).

## Desfazer

```sh
scripts/matiz-install uninstall          # volta ao tema, painéis, fontes e ajustes de antes
scripts/matiz-install backup --list      # backups guardados
scripts/matiz-install restore <id>       # devolve um backup inteiro (antes, guarda o estado atual)
```

O instalador segue estas garantias:

- A primeira instalação faz backup das configurações de aparência e de layout, com sha256 de cada arquivo.
- O `uninstall` remove só os arquivos idênticos aos que instalou. Um arquivo editado depois fica onde está e é informado.
- Um arquivo que não é do Matiz nunca é sobrescrito sem `--replace-existing`, e o original vai para o backup.
- Se o valor anterior sumiu da máquina (por exemplo, o pacote foi desinstalado), o `revert` volta ao padrão do Plasma e avisa no plano.
- Uma instalação interrompida no meio é concluída na próxima execução.
- Os backups nunca são apagados.

## Tela de login

A tela de login é um tema do SDDM e precisa de root, por isso fica num script separado, `scripts/matiz-system`, que pede a senha pelo `pkexec`. O `matiz-install` não mexe no sistema.

```sh
sddm-greeter-qt6 --test-mode --theme build/obsidiana/glass/sddm/Obsidiana   # prévia numa janela, sem mexer no login
pkexec scripts/matiz-system install --mode glass
pkexec scripts/matiz-system enable       # troca o gerenciador de login pelo SDDM no próximo boot
pkexec scripts/matiz-system revert       # volta ao gerenciador anterior e remove o tema
```

Antes da troca, o `enable` abre o tema instalado no greeter, sem tela, e recusa a troca se houver qualquer erro. Ele também mostra o comando de recuperação. Detalhes em [`docs/installation.md`](docs/installation.md#tela-de-login).

## Como funciona

```text
themes/<tema>/tokens.toml ─┐
src/ (templates)           ├─► generator/matiz ─► build/<tema>/{glass,solid}/ ─► matiz-install ─► ~/.local/share, ~/.config
vendor/ (fontes)          ─┘         │                                              (com backup e registro por hash)
                                     └─► validadores: tokens, contraste, XML/SVG, referências
```

- **Tokens centralizados.** Uma cor ou medida é definida uma vez, em `themes/<tema>/tokens.toml`. Um tema novo é uma pasta em `themes/` e pode herdar de outro, como o Brasa herda do Obsidiana.
- **Geração reproduzível.** O gerador produz os mesmos arquivos para a mesma entrada e nunca escreve em `src/` (ADR 0003).
- **Legibilidade antes de transparência.** O contraste de cada par de texto e fundo, inclusive nos estados selecionado, desabilitado e com foco, é validado nos dois modos. O nível máximo de transparência do Glass é o último em que todo texto continua legível.
- **APIs oficiais do KDE.** O Matiz usa as ferramentas `plasma-apply-*`, o `kwriteconfig6` e o D-Bus do Plasma e do KWin, sem efeitos do KWin compilados para uma versão específica.

| Pasta | Conteúdo |
|---|---|
| `themes/` | um tema por pasta, com os tokens |
| `src/` | templates dos componentes KDE: esquema de cores, tema do Plasma, widgets QML, SDDM, Kvantum, Konsole |
| `generator/` | gerador e validadores (`python3 -m matiz`) |
| `scripts/` | `matiz-install`, `matiz-system`, `matiz-settings`, `matiz-editor` |
| `editor/` | Configurações do Matiz e editor (PySide6 e QML), e o módulo em C++ `settingshost/` |
| `vitral/` | gerenciador de arquivos (C++, KDE Frameworks, QML) |
| `i18n/` | traduções |
| `vendor/` | fontes de terceiros (Inter e JetBrains Mono, SIL OFL 1.1) |
| `tests/` | testes automatizados |
| `docs/` | especificações, guias e decisões (ADRs) |
| `build/` | artefatos gerados, não versionado |

## Idiomas

Os textos do Matiz seguem o idioma do sistema. Há traduções para português, inglês, espanhol, italiano e alemão; os demais idiomas recebem o inglês (ADR 0019). O texto em português no código é a chave, e as traduções ficam em `i18n/*.po`.

## Desenvolvimento

Leia [`AGENTS.md`](AGENTS.md), [`DEFINITION_OF_DONE.md`](DEFINITION_OF_DONE.md) e [`docs/development.md`](docs/development.md) antes de contribuir. Para desenvolver, nada precisa ser instalado: o `Makefile` monta o `PYTHONPATH`.

```sh
make check          # lint, formatação, tipos, testes, validação dos temas e das traduções
make build          # gera os temas em build/
make build-check    # confere se build/ está atualizado, sem escrever
make contrast       # tabela de contraste por tema e modo
make settings-test  # testes do módulo C++ das Configurações
make vitral-test    # testes do Vitral, num HOME e num D-Bus temporários
make i18n-check     # todo texto tem tradução nos quatro idiomas
```

Os testes do instalador usam um HOME temporário e um KDE simulado; nenhum teste toca a sessão real. Ruff, mypy e pytest fazem as verificações em Python, e ShellCheck e shfmt, as dos scripts.

## Documentação

| Documento | Assunto |
|---|---|
| [`docs/architecture.md`](docs/architecture.md) | arquitetura e fluxo de geração |
| [`docs/design-system.md`](docs/design-system.md) | sistema visual: tokens, cores, tipografia, Glass e Solid |
| [`docs/components.md`](docs/components.md) | componentes do KDE cobertos |
| [`docs/installation.md`](docs/installation.md) | instalação, componentes, garantias e desinstalação |
| [`docs/settings.md`](docs/settings.md) | Configurações do Matiz |
| [`docs/editor.md`](docs/editor.md) | editor do tema |
| [`docs/compatibility.md`](docs/compatibility.md) | ambiente verificado e testes no Plasma real |
| [`docs/testing.md`](docs/testing.md) | estratégia de testes |
| [`docs/implementation-status.md`](docs/implementation-status.md) | o que está pronto e o que falta |
| [`docs/decisions/`](docs/decisions/) | decisões de projeto (ADRs) |
| [`CHANGELOG.md`](CHANGELOG.md) | mudanças por versão |

## Segurança

- O `matiz-install` roda sem sudo e só escreve nas pastas do usuário.
- Cada operação mostra o plano, pede confirmação e faz backup antes de alterar algo.
- Arquivos de configuração que são links simbólicos (dotfiles, por exemplo) bloqueiam a operação antes de qualquer escrita.
- O `matiz-system` roda como root o código deste repositório. Rode-o só de uma cópia que você confere.
- O `matiz-system` lê o build sem seguir links simbólicos e grava com permissões fixas.
