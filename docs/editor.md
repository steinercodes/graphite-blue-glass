# Aplicativo editor

> As Configurações do Matiz (ADR 0020, `settings.md`) trazem este editor nas páginas Aparência, Editor do tema e Aplicar no desktop; sem argumentos, o `scripts/matiz-editor` abre essa página Aparência (etapa 5); com argumentos, este editor à parte.
>
> Tecnologia: PySide6 + QML/Kirigami (ADR 0004). Implementado em `editor/matiz_editor/`: o núcleo (`session.py`), a ponte com a interface (`bridge.py`) e a interface (`qml/`). Estado e evidências em `implementation-status.md`.
>
> Diferenças em relação a esta especificação, por ora:
> - uma falha de contraste sempre bloqueia o salvamento (a exceção registrada ainda não existe);
> - só tokens já existentes podem ser editados (sem cores novas na paleta);
> - a prévia mostra os estados normal, selecionado, desabilitado, link e foco, mas ainda não hover, pressionado e erro;
> - os rótulos dos campos são os nomes dos tokens.

## Uso
```sh
scripts/matiz-editor            # a página Aparência das Configurações do Matiz
make editor                     # este editor à parte, no tema instalado
scripts/matiz-editor --theme brasa       # ou: make editor THEME=brasa
scripts/matiz-editor --theme obsidiana --overrides /outro/overrides.toml --build /outra/pasta
```

- **Tema:** o editor abre no tema instalado (`matiz-install status`) ou, sem ele, no `obsidiana`; `--theme` escolhe outro de `themes/`. A escolha no topo da barra lateral troca de tema; com alterações não salvas, a troca é recusada (ADR 0018).

- **Arquivo de sobreposição:** um por tema, por padrão `$XDG_CONFIG_HOME/matiz/themes/<tema>/overrides.toml` (`~/.config/...`), a decisão de 2026-12-15 abaixo; `--overrides` escolhe outro, que vale só para o tema aberto (a escolha de tema fica desligada). O arquivo é criado ao salvar. A restrição da fase de desenvolvimento (ADR 0002), que recusava o perfil, saiu em 2026-12-16, a pedido do usuário, para o editor aplicar o tema.
- **Gerar:** grava o tema da edição atual em `$XDG_CACHE_HOME/matiz/build/<tema>/` (ou em `--build`), como o `matiz build --theme <tema>`; o build do editor tem só o tema aberto. O `build/` do repositório fica com os padrões do projeto, para o desenvolvimento e o `make build-check`.
- **Aplicar no desktop:** página própria, descrita abaixo.
- **Layout da janela:**
  - à esquerda, as seções dos tokens, com o número de tokens alterados em cada uma, mais as páginas Glass e Contraste;
  - no centro, um controle por token, escolhido pelo esquema de validação: cor, lista de opções, inteiro com limites, número de 0 a 1, liga/desliga, lista ou texto;
  - à direita, a prévia Glass ou Solid sobre um gradiente com áreas claras (o pior caso do Glass) ou sobre uma imagem escolhida.
- **Prévia:** reflete as regras do tema. A barra, os cartões, o dock e as dicas usam a opacidade do modo, com blur. As janelas de aplicativos ficam opacas, como no Breeze (ADR 0006). O blur só aparece com o renderizador por GPU; offscreen, a prévia fica sem ele.
- **Atalhos:** Ctrl+Z desfaz, Ctrl+Shift+Z refaz e Ctrl+S salva, depois de mostrar a diferença.

## Aplicar no desktop
Pedido de 2026-12-16: aplicar e desfazer o tema pelo editor; o que precisa de permissão pede a senha e continua depois dela.

- A página lista as partes do tema, cada uma com o estado e os botões de aplicar e desfazer:
  - na sessão: o tema (Instalar/Atualizar no modo escolhido, Desinstalar), layout, fontes, decoração, Dolphin, estilo, Vitral, papel de parede, cursores e tela de abertura;
  - no sistema: o tema da tela de login (`matiz-system install`) e o gerenciador de login (`matiz-system enable` e `revert`).
- O editor não reimplementa o instalador: roda `scripts/matiz-install` e `scripts/matiz-system` com `--build` apontando para o tema gerado (`matiz_editor/actions.py`). O estado vem de `status --json` dos dois, só leitura e sem root.
- Toda ação segue o mesmo caminho:
  1. o editor gera o tema da sobreposição gravada (só quando ela mudou desde o último build da sessão);
  2. roda a ação com `--dry-run` e mostra o plano numa janela;
  3. só com a confirmação roda com `--yes`, e relê o estado.
- O que é do sistema roda pelo `pkexec`: o Plasma abre a janela de senha e o editor espera. Senha cancelada (código 126) não muda nada e é dito assim; sem agente de autenticação (127), o editor mostra o erro do pkexec. Depois da senha, o processo é do root e o editor não o encerra; o `matiz-system` limita as próprias etapas.
- Proteções:
  - nada é aplicado com alterações não salvas: o que vai para o desktop é o que está gravado;
  - um plano vale uma vez, e é recusado se a sobreposição mudou depois dele;
  - um trabalho por vez (gerar, ler o estado ou aplicar); a janela segue respondendo;
  - a saída completa do último comando fica na página.
- Outro tema instalado: a página diz qual é. Instalar faz a troca de tema (`install --theme <tema>`): reaplica o que estiver aplicado, passa ao tema novo os cursores e o papel de parede que ainda eram do anterior e mantém os pontos de volta. As outras partes da pasta pessoal ficam desligadas até a troca, porque o build do editor não tem o tema instalado. Como o build também não tem o nome do tema instalado, o plano o mostra pela pasta (`obsidiana`). A tela de login recebe o tema aberto (`matiz-system install --theme <tema>`).
- Mistura com a linha de comando: o `scripts/matiz-install` sem `--build` usa o `build/` do repositório, com os padrões. Quem personalizou pelo editor deve aplicar pelo editor (ou passar `--build ~/.cache/matiz/build`), ou as personalizações saem.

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
- O editor não aplica nada por conta própria: a página Aplicar chama o instalador (`docs/installation.md`), que faz backup e oferece restauração, e o `matiz-system`, pelo `pkexec`. Cada ação mostra o plano antes.
- Os tokens passam pela validação completa antes de salvar. Um arquivo inválido nunca é gravado.
- Pares de contraste que falham bloqueiam o salvamento, a menos que o usuário confirme uma exceção explícita, registrada no arquivo de tokens.
- A gravação é atômica (arquivo temporário no mesmo diretório e depois renomeação) e preserva uma cópia da versão anterior.
- Se o arquivo de tokens estiver corrompido ou com esquema incompatível, o editor abre em modo somente leitura e explica o erro, sem tentar "consertar" o arquivo silenciosamente.
- O editor só escreve no arquivo de sobreposição aberto e na pasta do build; o resto é do instalador, depois da confirmação.

## Arquitetura
- A lógica (modelo de tokens, validação, contraste, desfazer/refazer, diff) fica na biblioteca de `generator/` ou em módulos de `editor/` que não importam a camada de interface, e é testada sem interface gráfica.
- A interface só apresenta e encaminha ações. Não contém regras de validação próprias.

## Personalizações do usuário
Decisão de 2026-12-15:
- `themes/<tema>/tokens.toml` contém os padrões do projeto e o editor nunca o altera em uma instalação. Para um tema derivado, os padrões são o tema já combinado com o de que ele herda.
- As personalizações ficam em um arquivo de sobreposição por tema, `$XDG_CONFIG_HOME/matiz/themes/<tema>/overrides.toml` (por padrão `~/.config/matiz/themes/<tema>/overrides.toml`), que contém só os tokens alterados. Até o ADR 0018 havia um só, `~/.config/matiz/overrides.toml`; ele nunca foi criado na máquina de referência (o editor ainda não tinha salvado ali), então não há migração.
- A geração combina padrões e sobreposição e valida o resultado completo. Uma sobreposição que torne o conjunto inválido é recusada inteira.
- Até 2026-12-16 (fase de desenvolvimento, ADR 0002), o editor só abria arquivos indicados explicitamente e não escrevia no perfil do usuário. Com a página Aplicar, o padrão passou a ser o arquivo acima.
