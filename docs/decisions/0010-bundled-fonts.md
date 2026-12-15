# ADR 0010 — Fontes distribuídas com o tema

- Status: Aceito (2026-12-15).
- Contexto: a referência 2 (ADR 0009) usa uma sans geométrica e uma mono, que não estavam instaladas. O usuário pediu que as fontes necessárias "venham junto com o pacote/instalador". O projeto não usa `sudo` nem o gerenciador de pacotes (`AGENTS.md`), e o instalador deve funcionar sem rede.
- Decisão:
  - Fontes escolhidas: Inter (família "Inter Variable") para a interface e JetBrains Mono para o terminal e os números dos widgets. Ambas têm licença SIL OFL 1.1 e versões variáveis, em que um arquivo cobre todos os pesos. A correspondência com a referência é visual e aproximada; a referência não informa as fontes.
  - Os arquivos ficam versionados em `vendor/fonts/` com as licenças. A origem, a versão e os sha256 estão em `vendor/README.md`.
  - O gerador copia os arquivos para `build/<modo>/fonts/GraphiteBlue/` sem alteração (`[[asset]]` em `src/components.toml`). Ele confere o sha256 de cada um e interrompe o build se algum arquivo mudou ou sumiu.
  - O instalador ganha o componente `fonts`, que instala em `$XDG_DATA_HOME/fonts/GraphiteBlue/`, com a mesma propriedade por hash e a mesma remoção dos outros componentes. Depois de mudar as fontes, roda `fc-cache -f` nessa pasta, se o `fc-cache` existir.
  - `typography.ui_family` e `typography.mono_family` passam a ser "Inter Variable" e "JetBrains Mono". O perfil do Konsole define a fonte.
  - A fonte global do KDE (`kdeglobals`) não é trocada pelo `install`, porque é uma configuração pessoal que afeta todos os aplicativos. O comando explícito `fonts apply` faz isso, depois de registrar os valores atuais; `fonts revert` e `uninstall` voltam a eles. A barra de título usa `typography.title_weight` (500).
- Consequências:
  - O repositório cresce cerca de 2,4 MB, e o `build/` tem uma cópia por modo.
  - Uma atualização das fontes é feita trocando os arquivos em `vendor/` e os sha256 juntos.
