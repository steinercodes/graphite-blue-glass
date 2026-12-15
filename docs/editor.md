# Aplicativo editor

> Especificação. Tecnologia: PySide6 + QML/Kirigami (ADR 0004). O núcleo, sem interface gráfica, está em `editor/gbg_editor/session.py` (estado em `implementation-status.md`); a interface ainda não existe.
>
> Diferenças do núcleo em relação a esta especificação, por ora: uma falha de contraste sempre bloqueia o salvamento (a exceção registrada ainda não existe), e só tokens já existentes podem ser editados (sem cores novas na paleta).

## Objetivo
Permitir ajustar o tema sem editar arquivos à mão, com prévia imediata e sem nunca produzir um tema ilegível ou corrompido.

## Funções
- Editar tokens: cores, raios, bordas, espaçamentos, dimensões de controles e tipografia.
- Ajustar a intensidade do Glass com um único controle (`modes.glass.level`):
  - a faixa vai de `level_min` a `level_max`, e o limite real é o menor entre `level_max` e o nível máximo legível calculado pelo gerador (`max_safe_glass_level`);
  - o padrão é discreto (0,4);
  - o editor nunca oferece um nível em que alguma regra de contraste falhe;
  - o nível controla o tema do Plasma (painel, menus, dicas, widgets) e o terminal. Aplicar um nível novo regenera os artefatos e pede ao instalador que os reaplique.
- Ajustar o layout da área de trabalho (`[layout]`, ADR 0008): posição, tamanho dos ícones, visibilidade e atalhos do dock, texto do lançador e widgets da área de trabalho. Aplicar o layout continua sendo do instalador (`layout apply`).
- Alternar a prévia entre Glass e Solid, sobre fundos escolhidos pelo usuário, inclusive wallpapers complexos.
- Mostrar o contraste de cada par texto/fundo enquanto o valor é editado, indicando o resultado (AA, apenas texto grande, falha).
- Mostrar todos os estados: hover, foco, pressionado, selecionado, desabilitado e erro.
- Desfazer e refazer sem limite durante a sessão.
- Antes de salvar, mostrar a diferença entre os tokens atuais e os editados.
- Gerar os artefatos em `build/` usando a mesma biblioteca da CLI.
- Restaurar os valores padrão do projeto, um token por vez ou todos.

## Segurança e tolerância a falhas
- O editor não aplica o tema ao desktop. A aplicação é sempre delegada ao instalador (`docs/installation.md`), que faz backup e oferece restauração.
- Os tokens passam pela validação completa antes de salvar. Um arquivo inválido nunca é gravado.
- Pares de contraste que falham bloqueiam o salvamento, a menos que o usuário confirme uma exceção explícita, registrada no arquivo de tokens.
- A gravação é atômica (arquivo temporário no mesmo diretório e depois renomeação) e preserva uma cópia da versão anterior.
- Se o arquivo de tokens estiver corrompido ou com esquema incompatível, o editor abre em modo somente leitura e explica o erro, sem tentar "consertar" o arquivo silenciosamente.
- O editor só escreve no arquivo de tokens aberto e em `build/`.

## Arquitetura
- A lógica (modelo de tokens, validação, contraste, desfazer/refazer, diff) fica na biblioteca de `generator/` ou em módulos de `editor/` que não importam a camada de interface, e é testada sem interface gráfica.
- A interface só apresenta e encaminha ações. Não contém regras de validação próprias.

## Personalizações do usuário
Decisão de 2026-12-15:
- `palette/tokens.toml` contém os padrões do projeto e o editor nunca o altera em uma instalação.
- As personalizações ficam em um arquivo de sobreposição, `$XDG_CONFIG_HOME/graphite-blue-glass/overrides.toml` (por padrão `~/.config/graphite-blue-glass/overrides.toml`), que contém só os tokens alterados.
- A geração combina padrões e sobreposição e valida o resultado completo. Uma sobreposição que torne o conjunto inválido é recusada inteira.
- Durante a fase de desenvolvimento (ADR 0002), o editor só abre arquivos indicados explicitamente e não escreve no perfil do usuário.
