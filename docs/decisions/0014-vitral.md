# ADR 0014 — Vitral, o gerenciador de arquivos do tema, em C++ com KDE Frameworks

- Status: Aceito (2026-12-15). Substitui o ADR 0013 (app "Arquivos" em Python).
- Contexto:
  - O usuário quer um substituto do Dolphin, não um complemento: "deverá ser extremamente completo", "infinitamente melhor, completo e performático", "já pode até substituir por padrão".
  - O app em Python do ADR 0013 tinha a cara da referência, mas:
    - não usava o KIO por dentro: as operações passavam por `kioclient` e `ktrash6`;
    - por isso ficava sem pastas remotas, miniaturas, desfazer, ações de serviço, dispositivos e progresso integrado;
    - um processo Python com Qt abre mais devagar e ocupa mais memória que um binário.
  - O KIO, a base de tudo isso no KDE, só tem API em C++. Não há ligação oficial para Python nem para Rust.
  - Opções apresentadas ao usuário: C++ com KDE Frameworks, Rust com cxx-qt e manter Python. O usuário escolheu **C++ com KDE Frameworks** e o nome **Vitral** (vidro trabalhado em painéis: o Glass e a janela em painéis).
- Decisão:
  - **Código:** `vitral/`, em C++20, Qt 6 e KDE Frameworks 6. Interface em QML, a mesma do ADR 0013 adaptada, compilada no binário por `qml.qrc`. Build com CMake e extra-cmake-modules (`vitral/CMakeLists.txt`), o padrão dos aplicativos do KDE.
  - **Base:** as mesmas peças que o Dolphin usa, sem reescrever o que o KDE já resolve.
    - Listagem: `KDirModel`/`KDirLister`. É assíncrona, acompanha mudanças no disco e funciona em pastas locais e remotas (sftp, smb e outros workers).
    - Ordem: `KDirSortFilterProxyModel`, com ordem natural e pastas primeiro.
    - Locais: `KFilePlacesModel`, os mesmos do Dolphin e do diálogo de arquivos, com dispositivos (montar e ejetar) e rede.
    - Operações: jobs do KIO (`copy`, `move`, `trash`, `del`, `mkdir`, `storedPut`, `moveAs`, `paste`, `restoreFromTrash`, `emptyTrash`).
      - O desfazer é o do `FileUndoManager`, compartilhado com o Dolphin.
      - O progresso aparece nas notificações do Plasma, e os conflitos usam o diálogo do KDE.
    - Menu de contexto: "Abrir com" e as ações de serviço dos outros apps (`KFileItemActions`), mais as propriedades (`KPropertiesDialog`).
    - Miniaturas: `KIO::PreviewJob`, com os plugins e o cache do freedesktop, os mesmos do Dolphin, carregadas de forma assíncrona.
  - **Desempenho:**
    - o tipo MIME vem só pela extensão durante a listagem (`setDelayedMimeTypes`);
    - a contagem de itens de cada subpasta roda num `QThreadPool` próprio (`DirCounter`, com `readdir` e sem `stat` por item), em vez da contagem síncrona do `KDirModel`;
    - as visões só criam e reaproveitam os delegates visíveis (`reuseItems`).
  - **Tema:** o `matiz` gera `build/<modo>/vitral/theme.json` (`[[apptheme]]`, `matiz/apptheme.py`) com cores, opacidades, medidas, fontes e símbolos resolvidos.
    - O componente `vitral` do instalador o grava em `$XDG_DATA_HOME/vitral/theme.json`, só o do modo ativo.
    - O Vitral vigia o arquivo e troca de tema na hora quando o modo muda.
    - Os símbolos são os de `src/icons/places.toml` (os mesmos do tema de ícones) e de `src/vitral/glyphs.toml`.
  - **Janela:** sem a moldura do sistema, como na referência. O blur atrás da janela vem da API C++ do KWindowSystem (`KWindowEffects::enableBlurBehind`), pedido só se o efeito estiver carregado.
  - **Fases:**
    1. Base: listagem, locais, operações com desfazer, menu de contexto completo, miniaturas, propriedades, terminal, tema e testes.
    2. Abas, painel dividido, barra de endereço editável com migalhas, visão em colunas, arrastar e soltar, seleção por retângulo, visualização rápida, busca recursiva e por conteúdo (pelo worker `filenamesearch` do KIO, o mesmo do Dolphin; ele não depende do índice do Baloo), renomear em lote, zoom e status do Git.
    3. Substituir o Dolphin:
       - instalar o binário e o `.desktop` (`make vitral-install`, em `~/.local`);
       - `vitral apply`/`revert` (associação `inode/directory` e serviço D-Bus, com registro para reverter);
       - interface D-Bus `org.freedesktop.FileManager1`, que é o "mostrar na pasta" dos navegadores e outros apps;
       - medição de desempenho contra o Dolphin.

       Implementada em 2026-12-15. O atalho Meta+E, que no Plasma 6.8.4 vem do próprio `.desktop` do Dolphin (`X-KDE-Shortcuts=Meta+E`), passa ao Vitral pelo `vitral apply` desde 2026-12-16, pela interface D-Bus do kglobalaccel, e volta ao Dolphin no revert.
- Consequências:
  - O Vitral herda do KIO a compatibilidade com tudo o que o Dolphin abre. A interface e o comportamento ficam por conta do projeto.
  - Dependências de build: CMake e extra-cmake-modules (pacotes `cmake` e `extra-cmake-modules`), mais os cabeçalhos do Qt 6 e do KF6, que no Arch e no CachyOS vêm nos próprios pacotes. Dependências de execução: só bibliotecas que o Plasma já instala.
  - O app Python do ADR 0013 saiu do repositório. Os símbolos e a interface QML dele foram reaproveitados.
  - Os testes do Vitral (QtTest) criam o próprio HOME temporário antes de usar o KIO. Os workers herdam o ambiente, então lixeira, locais e cache ficam na pasta do teste.
