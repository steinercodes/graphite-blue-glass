# Matiz

Gerenciador de temas para KDE Plasma. Cada tema é gerado de um conjunto central de tokens, ajustado num editor com prévia e validação de contraste e instalado de forma reversível: no usuário (`scripts/matiz-install`) e, para a tela de login, no sistema (`scripts/matiz-system`, com a senha pelo `pkexec`).

Os temas são o **Obsidiana**, grafite com destaque lilás, e o **Brasa**, derivado dele com destaque âmbar, cada um com duas apresentações, **Glass** e **Solid**. Um tema novo é uma pasta em `themes/`, e pode herdar de outro. O Matiz traz também o **Vitral**, um gerenciador de arquivos que segue o tema. O nome da ferramenta está no ADR 0017; os temas, no ADR 0018 (o Obsidiana é o antigo Graphite Blue).

> Estado: em desenvolvimento, em uso no desktop de referência (`docs/compatibility.md`). Já existem o gerador, o instalador com backup e restauração, o editor (`scripts/matiz-editor`), o Vitral e a tela de login. Ver `docs/implementation-status.md`.

## Objetivos
- Identidade escura, sofisticada e minimalista.
- Grafites quase pretos, bordas finas e acentos saturados em pontos pequenos: violeta para estado, ciano, verde, laranja e rosa para tipos e dados (ADR 0009).
- Wallpaper continua sendo o protagonista.
- Dolphin prioriza legibilidade e navegação.
- Glass usa translucidez/blur de forma contida; Solid mantém superfícies opacas.
- Instalação, alternância de modo, atualização e restauração devem ser reversíveis.
- Editor gráfico para ajustar cores, transparência, blur, geometria e tipografia sem gerar um tema ilegível ou corrompido.
- Textos no idioma do sistema: português, inglês, espanhol, italiano e alemão; inglês nos demais (ADR 0019).

## Princípios
1. Legibilidade antes de transparência.
2. Coerência visual antes de personalizações isoladas.
3. Configuração do usuário nunca deve ser sobrescrita silenciosamente.
4. Tokens centralizados e geração reproduzível.
5. Compatibilidade declarada somente após verificação.

## Estrutura
Definida no ADR 0003 (`docs/decisions/0003-repository-layout.md`):

- `themes/`: um tema por pasta (`themes/<tema>/tokens.toml`), com os tokens e os metadados do sistema visual.
- `src/`: fontes escritas à mão dos componentes KDE (templates, SVGs, metadados).
- `generator/`: biblioteca e CLI de geração, incluindo os validadores.
- `build/`: artefatos gerados, por tema e modo. Não versionado.
- `scripts/`: diagnóstico, backup, instalação, modo e restauração.
- `editor/`: aplicativo editor dos temas.
- `vitral/`: Vitral, o gerenciador de arquivos do Matiz, em C++ com KDE Frameworks (ADR 0014).
- `i18n/`: traduções dos textos (`en.po`, `es.po`, `it.po`, `de.po`; ADR 0019).
- `tests/`: testes automatizados.
- `docs/`: arquitetura, design, componentes, editor, instalação, desenvolvimento e suporte.

Existem hoje `themes/`, `src/`, `vendor/`, `generator/`, `scripts/`, `editor/`, `vitral/`, `i18n/`, `tests/` e `docs/`; `build/` é criado por `make build`.

## Estado de implementação
Consulte `CHANGELOG.md` e `docs/implementation-status.md`. O esquema de cores e o tema do Plasma foram testados no Plasma real (`docs/compatibility.md`). Não presuma que recursos descritos nas especificações já estejam implementados.

## Desenvolvimento
Leia `AGENTS.md`, `DEFINITION_OF_DONE.md` e `docs/development.md` antes de contribuir.

```sh
make check      # lint, formatação, tipos, testes, validação dos tokens e das traduções
make build      # gera build/<tema>/glass/ e build/<tema>/solid/ (não instala nada)
make contrast   # tabela de contraste por modo
make doctor     # diagnóstico do ambiente para o instalador (só leitura)
```

Instalação: `docs/installation.md`.

Requer Python 3.11 ou superior, sem dependências externas para o núcleo. Ruff, mypy e pytest são usados nas verificações.

## Segurança
A fase de desenvolvimento não deve instalar dependências, aplicar temas ou modificar configurações pessoais sem autorização. O instalador mostra o plano, pede confirmação, cria backup verificável e permite desinstalar e restaurar (`docs/installation.md`).
