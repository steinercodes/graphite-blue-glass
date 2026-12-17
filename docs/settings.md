# Configurações do Matiz

App de configurações no padrão visual do Matiz (ADR 0020), no lugar da moldura das Configurações do Sistema do KDE, que continuam instaladas. Esta página descreve as etapas 1 (moldura e módulos do KDE), 2 (Aparência e o editor do tema) e 3 (Papel de parede, Dock e widgets, Atalhos); as próximas (páginas de sistema e integração com a barra) estão no ADR.

## Abrir

```sh
make settings         # compila o módulo QML em C++ (editor/settingshost/) em build-settings/
make settings-run     # gera os temas e abre o app; MODE=solid e THEME=brasa escolhem o tema
scripts/matiz-settings --module kcm_colors   # abre direto num módulo do KDE
scripts/matiz-settings --page dock           # appearance (padrão), wallpaper, dock, shortcuts, editor, apply, about ou uma categoria do KDE
```

Exige PySide6 e o KCMUtils do KF6 (as mesmas bibliotecas das Configurações do Sistema). O tema do app é o `matiz-settings/theme.json` instalado pelo componente `settings` (`matiz-install install`), o do build do repositório ou o de `--theme-json`; trocar entre Glass e Solid regrava o arquivo, e a janela acompanha.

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

## Limitações

- O miolo dos módulos do KDE segue o layout do KDE, com as cores, fontes e controles do tema.
- A relevância por hardware não é avaliada: a lista mostra todos os módulos instalados para desktop, como os metadados os declaram.
- Mensagens do KF6 no terminal ao abrir módulos estão descritas no ADR 0020; não afetam o módulo.

## Testes

- `tests/test_settings_apps.py`: apps do menu (só os visíveis, a pasta do usuário antes da do sistema, ids de subpastas), nomes dos atalhos do dock (padrões do sistema e app ausente) e a imagem do papel de parede do tema (pacote instalado antes do build, a imagem mais larga).

- `tests/test_settings_appearance.py`: edições em grupo e tentativas na sessão, escolha e troca da cor de destaque nos dois temas (inclusive a recusa da que falha no contraste), a ponte, e o app aberto fora da tela nas páginas Aparência, Papel de parede, Dock e widgets, Atalhos, Editor, Aplicar e numa categoria do KDE, sem avisos de QML e sem gravar nada.

- `tests/test_settings_catalog.py`: idiomas, categorias, filtros do KDE (sem categoria, `FormFactors`, plataforma, página inicial), agrupamento, ordem e busca; e a leitura dos módulos instalados, só leitura.
- `make settings-test`: o `KcmHost` em C++ abre um módulo do Plasma, troca de módulo, segue o tamanho do item e diz por que um módulo não abriu (QtTest fora da tela, com o D-Bus e o HOME isolados de `vitral/tests/isolated.sh`).
