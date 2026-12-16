# ADR 0003 — Estrutura do repositório e destino dos artefatos gerados

- Status: Aceito (2026-12-15)
- Contexto: os documentos iniciais divergiam em dois pontos. O `README.md` colocava os validadores em `generator/`, enquanto `docs/architecture.md` mostrava um diretório `validators/`. A regra 5 do `AGENTS.md` separava fonte (`src/`) de artefatos gerados, mas o diagrama mostrava o gerador escrevendo em `src/`. O escopo também passou a incluir um aplicativo editor do tema.
- Decisão:
  - `palette/`: tokens (`palette/tokens.toml`) e metadados. É a única fonte de valores visuais. Desde o ADR 0018: `themes/<tema>/tokens.toml`, um por tema, e o build em `build/<tema>/<modo>/`.
  - `src/`: fontes escritas à mão para cada componente KDE (templates, SVGs, QML, metadados). O gerador lê de `src/`, mas nunca escreve nele.
  - `generator/`: biblioteca Python e CLI. Carrega e valida os tokens, renderiza os templates e contém os validadores. O pacote Python fica em `generator/matiz/` e os validadores em `generator/matiz/validators/`. Não há diretório `validators/` na raiz.
  - `build/`: saída padrão do gerador, separada por modo (`build/glass/`, `build/solid/`). Não é versionada e pode ser apagada e regenerada a qualquer momento.
  - `scripts/`: operações no ambiente do usuário (`doctor`, `backup`, `install`, `mode`, `restore`, `uninstall`), escritas em Python sobre a mesma biblioteca do gerador. Wrappers Shell só quando necessários.
  - `editor/`: aplicativo editor do tema. Usa a biblioteca de `generator/` para ler, validar e gerar, sem duplicar essa lógica.
  - `tests/`: testes automatizados.
- Consequências: há um único caminho de dados (`palette/` + `src/` → `generator/` → `build/` → `scripts/`). O editor e a CLI compartilham validação, o que impede que o editor grave tokens que a CLI rejeitaria. Os artefatos gerados não aparecem no diff, então a revisão se concentra em tokens, templates e código.
