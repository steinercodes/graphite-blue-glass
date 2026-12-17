# Configurações do Matiz

App de configurações no padrão visual do Matiz (ADR 0020), no lugar da moldura das Configurações do Sistema do KDE, que continuam instaladas. Esta página descreve a etapa 1; as próximas (Aparência com o editor, Papel de parede, Dock e widgets, Atalhos, páginas de sistema e integração com a barra) estão no ADR.

## Abrir

```sh
make settings         # compila o módulo QML em C++ (editor/settingshost/) em build-settings/
make settings-run     # gera os temas e abre o app; MODE=solid e THEME=brasa escolhem o tema
scripts/matiz-settings --module kcm_colors   # abre direto num módulo do KDE
scripts/matiz-settings --page appearance     # abre numa categoria (o id das categorias do KDE)
```

Exige PySide6 e o KCMUtils do KF6 (as mesmas bibliotecas das Configurações do Sistema). O tema do app é o `matiz-settings/theme.json` instalado pelo componente `settings` (`matiz-install install`), o do build do repositório ou o de `--theme-json`; trocar entre Glass e Solid regrava o arquivo, e a janela acompanha.

## O que tem

- Janela sem a decoração do KWin: barra de título, lateral e cabeçalhos desenhados com o tema do app (cores, medidas e símbolos dos tokens, como o Vitral), com blur no Glass. Arrasta pela barra de título, redimensiona pelas bordas e maximiza com duplo clique.
- Lateral com a página **Sobre** (o tema e o módulo "Sobre este sistema" do KDE) e as categorias das Configurações do Sistema (Entrada e saída, Dispositivos conectados, Rede, Aparência e estilo…), na ordem e com os nomes do KDE, no idioma do sistema.
- Busca pelo nome, pela descrição e pelas palavras-chave de cada módulo; Esc limpa.
- Módulos do KDE em QML abertos dentro da página, com **Padrões**, **Restaurar** e **Aplicar** (o cadeado aparece quando o módulo pede senha de administrador). As páginas que o módulo abre por cima voltam pela seta do cabeçalho. Um módulo que não abre mostra o motivo na página.
- Módulos ainda em Qt Widgets (conexões de rede, data e hora, fontes, Alt+Tab, entre outros) têm a seta de fora na lista e abrem na janela do KDE (`kcmshell6`).

## Limitações

- O miolo dos módulos do KDE segue o layout do KDE, com as cores, fontes e controles do tema.
- A relevância por hardware não é avaliada: a lista mostra todos os módulos instalados para desktop, como os metadados os declaram.
- Mensagens do KF6 no terminal ao abrir módulos estão descritas no ADR 0020; não afetam o módulo.

## Testes

- `tests/test_settings_catalog.py`: idiomas, categorias, filtros do KDE (sem categoria, `FormFactors`, plataforma, página inicial), agrupamento, ordem e busca; e a leitura dos módulos instalados, só leitura.
- `make settings-test`: o `KcmHost` em C++ abre um módulo do Plasma, troca de módulo, segue o tamanho do item e diz por que um módulo não abriu (QtTest fora da tela, com o D-Bus e o HOME isolados de `vitral/tests/isolated.sh`).
