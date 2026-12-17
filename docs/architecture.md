# Arquitetura

## Visão geral
O projeto separa definição visual, geração, artefatos de tema e operações no sistema.

O diagrama descreve a arquitetura decidida no ADR 0003. `editor/` tem o núcleo (`matiz_editor.session`), a ponte e a interface QML. `vitral/` tem o Vitral (ADR 0014), em C++, que lê o tema gerado pelo `matiz` (`build/<tema>/<modo>/vitral/theme.json`). O instalador (`scripts/`) segue o ADR 0007. Há um tema por pasta em `themes/`, que pode herdar de outro (ADR 0018). Ver `implementation-status.md`.

```text
themes/<tema>/tokens.toml  src/ (templates e assets escritos à mão)  vendor/ (fontes de terceiros)
          \                 /
           v               v
      generator/ (biblioteca + CLI, inclui generator/validators/)
           |          ^
           |          | mesma biblioteca
           v          |
      build/<tema>/glass/    editor/ (edita um tema, prévia, gera o build dele)
      build/<tema>/solid/
           |
           v
      scripts/ (diagnóstico, backup, instalação, modo, layout, restauração)
```

## Responsabilidades
- **Tokens:** fonte única de cores, tipografia, métricas, opacidades e estados.
- **Gerador:** transforma tokens e templates em arquivos de saída determinísticos.
- **Validadores:** verificam esquema, contraste, XML/SVG, referências e consistência entre modos.
- **src:** arquivos-fonte escritos à mão para os componentes KDE, inclusive os widgets QML (`src/plasma/plasmoids/`, copiados como pastas inteiras por `[[bundle]]`, ADR 0011). Só são lidos pelo gerador.
- **vendor:** arquivos de terceiros (fontes) copiados sem alteração, com origem, licença e sha256 registrados (ADR 0010).
- **build:** saída do gerador, por modo. Não versionada e descartável.
- **Editor:** interface para editar tokens com prévia e validação. Não aplica o tema; delega ao instalador (`editor.md`).
- **Configurações do Matiz:** app de configurações (ADR 0020, `settings.md`): a moldura e as páginas do Matiz em Python e QML (`editor/matiz_settings/`), e os módulos do KDE dentro dela por um módulo QML em C++ (`editor/settingshost/`). O tema vem de `[[apptheme]]`, instalado pelo componente `settings`.
- **Vitral:** gerenciador de arquivos do tema (ADR 0014), em C++ com KIO. O tema vem de `[[apptheme]]` (cores e medidas dos tokens; símbolos de `src/icons/places.toml` e `src/vitral/glyphs.toml`), instalado pelo componente `vitral`.
- **Scripts:** operações explícitas no ambiente do usuário; não devem ser executadas durante a geração.


## Princípios de dependência
- O gerador pode ler tokens e templates, mas não deve depender de configurações do desktop ativo.
- Validadores devem funcionar sem aplicar o tema.
- Duas etapas do `matiz build` chamam programas externos, por injeção: a conversão dos cursores para XCursor (`kcursorgen` e `xcursorgen`) e o desenho dos SVG de `[[raster]]` em PNG (`matiz/svgraster.py`, com o PySide6, ADR 0015). `matiz validate` e os testes não dependem deles.
- Scripts de instalação consomem artefatos validados; não geram estilos ad hoc.
- O editor depende da biblioteca do gerador, nunca o contrário. O núcleo (tokens, validação, geração) usa só a biblioteca padrão do Python.
- Nenhum componente deve escrever em diretórios pessoais durante testes unitários.

## Modos Glass e Solid
Os modos compartilham identidade, geometria, tipografia, ícones, espaçamento e estados. A diferença primária é o tratamento de superfícies:
- Glass: translucidez seletiva e blur quando suportados.
- Solid: superfícies opacas.

Não prometer transparência em aplicações que não respeitam o mecanismo utilizado. A área de conteúdo do Dolphin deve permanecer altamente legível.

## Instalação e restauração
Implementada em `scripts/matiz_install/` (`installation.md`, ADR 0007). A instalação:
1. Detectar ambiente e dependências.
2. Mostrar o plano de alterações.
3. Criar backup dos arquivos que serão alterados.
4. Preservar valores existentes e evitar sobrescrita silenciosa.
5. Aplicar somente componentes selecionados.
6. Registrar o que foi aplicado.
7. Oferecer restauração correspondente.

A restauração deve operar somente sobre arquivos/configurações registrados pelo instalador e nunca apagar dados não pertencentes ao projeto.
