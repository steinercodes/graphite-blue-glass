# Matiz — Instruções para agentes de desenvolvimento

## Objetivo
Desenvolver e manter o Matiz, um gerenciador de temas para KDE Plasma (ADR 0017), e os seus temas (Obsidiana e o derivado Brasa, ADR 0018), com modos Glass e Solid: um aplicativo editor dos temas, instalação reversível e foco em legibilidade, estabilidade e manutenção. Identificadores já gravados nas máquinas (`org.graphiteblue.*`, pastas de registro, `fonts/GraphiteBlue`) não mudam de nome, e os ids de um tema só mudam pela troca de tema do instalador; veja os ADRs 0017 e 0018 antes de renomear algo.

## Contexto técnico conhecido
- Sistema-alvo inicial: CachyOS.
- Desktop: KDE Plasma 6.8.4, sessão Wayland.
- Qt 6.12.1; KDE Frameworks 6.33.0; GPU NVIDIA GeForce RTX 4060 Ti.
- Monitor de referência: 2560×1080, escala 1.
- Dolphin e Konsole são aplicações prioritárias.
- Kvantum (pacote `kvantum` 1.1.9) é dependência do estilo dos aplicativos, por decisão do usuário (ADR 0012). Não o instale nem o aplique por conta própria: a instalação do pacote e o `style apply` no desktop exigem autorização. Para testar, compile o plugin numa pasta temporária e carregue-o com `QT_PLUGIN_PATH` e `XDG_CONFIG_HOME` isolados (`docs/compatibility.md`).

Esses dados descrevem o ambiente de referência, não uma promessa de compatibilidade universal. Verifique versões e capacidades antes de declarar suporte.

## Estado atual do repositório
Existem os temas (`themes/<tema>/tokens.toml`), templates (`src/`), fontes de terceiros (`vendor/`), o gerador (`generator/matiz/`), o instalador (`scripts/matiz_install/`), testes (`tests/`), `pyproject.toml` e `Makefile`. `editor/matiz_editor/` tem o editor (núcleo testado sem interface gráfica, ponte e interface QML/Kirigami com PySide6). `vitral/` tem o Vitral, o gerenciador de arquivos do tema (ADR 0014), em C++ com KDE Frameworks e QML. Os testes dele criam o próprio HOME temporário; ao abri-lo para verificar, use também um HOME de teste, nunca a pasta pessoal real. O build oficial é CMake (`make vitral`, `make vitral-test`). Testes do instalador usam um HOME temporário e um KDE simulado; nunca rode o instalador de verdade sem autorização. Os textos seguem o idioma do sistema (ADR 0019): o português do código é a chave, as traduções ficam em `i18n/*.po`, e todo texto novo precisa de tradução em inglês, espanhol, italiano e alemão (`make i18n-check`, `docs/development.md`). Confira `docs/implementation-status.md` antes de supor que algo está implementado. Rode `make check` antes de concluir qualquer alteração.

## Regras obrigatórias
1. Trabalhe somente no repositório do projeto, salvo autorização explícita.
2. Durante desenvolvimento e validação, não instale pacotes, não use `sudo`, não altere `~/.config` ou `~/.local/share`, não aplique temas e não reinicie Plasma/KWin.
3. Não modifique o tema ativo, arquivos do sistema ou configurações pessoais do usuário.
4. Prefira APIs, formatos e ferramentas oficiais do KDE. Evite dependências abandonadas ou efeitos KWin compilados para versões específicas.
5. Preserve a separação entre fonte (`src/`), temas (`themes/`), gerador e validadores (`generator/`), artefatos gerados (`build/`, não versionado), editor (`editor/`) e Vitral (`vitral/`). O gerador nunca escreve em `src/` (ADR 0003).
6. Gere resultados reproduzíveis e idempotentes: executar o gerador duas vezes com a mesma entrada deve produzir os mesmos arquivos.
7. Não codifique a mesma cor ou dimensão em vários lugares. Use tokens centralizados e referências explícitas.
8. Não esconda falhas com `except Exception`, `|| true`, redirecionamentos que descartem erros ou verificações superficiais.
9. Não execute comandos destrutivos, operações fora do repositório ou alterações de permissões amplas.
10. Não afirme que um teste, instalação, compatibilidade ou validação foi concluído sem executar e registrar a evidência.
11. Se uma limitação depender da versão do Plasma, Qt, KDE Frameworks ou de um aplicativo, documente a versão verificada.
12. Faça alterações pequenas, coerentes e fáceis de revisar. Não introduza abstrações sem necessidade.

## Qualidade de código
### Python
- Compatível com a versão mínima declarada no projeto.
- PEP 8, type hints nas interfaces públicas e docstrings onde agregarem contexto.
- Funções pequenas, nomes explícitos, dependências injetáveis quando isso simplificar testes.
- Erros devem conter contexto útil; não suprimir exceções inesperadas.
- Usar `pathlib` para caminhos e evitar dependências externas quando a biblioteca padrão bastar.

### Shell
- Declarar o interpretador e usar `set -Eeuo pipefail` quando apropriado.
- Quotar variáveis, validar argumentos e caminhos, verificar dependências.
- Evitar `eval`, expansão insegura e comandos privilegiados.
- Usar ShellCheck e shfmt quando disponíveis.

### Arquivos de tema
- Validar XML/SVG e referências a assets.
- Evitar duplicação de valores; manter Glass e Solid coerentes.
- Garantir contraste e legibilidade, inclusive em estados selecionados, desabilitados e foco.
- Não assumir que transparência/blur funciona em todas as aplicações.

## Fluxo de trabalho
1. Inspecione a estrutura e os arquivos existentes antes de editar.
2. Leia as especificações relevantes em `docs/`.
3. Apresente um plano curto para alterações de maior impacto.
4. Implemente a menor mudança completa.
5. Execute testes e validadores aplicáveis.
6. Revise `git diff` em busca de regressões, arquivos inesperados e segredos.
7. Atualize documentação e changelog quando a mudança afetar comportamento, compatibilidade ou uso.
8. Informe exatamente o que foi alterado, os comandos executados e resultados reais.

## Não fazer
- Não reformatar arquivos não relacionados.
- Não criar testes que apenas repetem a implementação ou sempre passam.
- Não marcar testes como ignorados para mascarar falhas.
- Não declarar suporte a versões não testadas.
- Não alterar configurações do usuário para produzir screenshots ou previews.
