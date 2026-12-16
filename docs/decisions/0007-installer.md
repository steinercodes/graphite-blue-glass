# ADR 0007 — Instalador: estado, backups e reversão

- Status: Aceito (2026-12-15).
- Contexto: o tema vai alterar o layout e a aparência do desktop por etapas (painéis, dock, lançador, Dolphin). Cada etapa precisa ser reversível, e o usuário pediu um sistema "à prova de falhas". `installation.md` lista os requisitos.
- Decisão:
  - O instalador é o pacote Python `scripts/matiz_install/`, sobre a biblioteca do gerador (ADR 0003). O atalho `scripts/matiz-install` só define o `PYTHONPATH`.
  - A aplicação na sessão usa só as ferramentas oficiais do KDE (`plasma-apply-*`, `kreadconfig6`, `kwriteconfig6`), atrás de um `Runner` injetável. Os testes usam um KDE simulado sobre arquivos reais de um HOME temporário.
  - O estado fica em `$XDG_STATE_HOME/graphite-blue-glass/`: `installed.json` (propriedade por sha256, pastas criadas, originais substituídos, nomes aplicados antes da instalação) e `backups/`.
  - Há duas formas de voltar atrás. `uninstall` reaplica os nomes anteriores e preserva outras mudanças do usuário. `restore` devolve arquivos inteiros e faz antes um backup do estado atual.
  - Os dois modos são instalados juntos; trocar de modo é reaplicar nomes.
  - A instalação é recusada quando um tema Graphite Blue já está aplicado sem registro, em vez de adivinhar o estado anterior.
- Consequências:
  - As próximas etapas (layout, lançador, Dolphin) entram como novos componentes do mesmo instalador e herdam backup, plano, confirmação e reversão.
  - O backup completo inclui desde já os arquivos de layout (`plasma-org.kde.plasma.desktop-appletsrc`, `plasmashellrc`, `kglobalshortcutsrc`).
  - Configurações que são links simbólicos não são suportadas: a operação é recusada antes de qualquer alteração.
