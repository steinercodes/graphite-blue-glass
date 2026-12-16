# Design System — Obsidiana

Identidade visual chamada "Graphite Blue / Nocturne" no rascunho original e "Graphite Blue" até o ADR 0018, que a renomeou para Obsidiana: o destaque deixou de ser azul. O Brasa (`themes/brasa/`) herda tudo daqui e troca o destaque por âmbar (`#FFB454`), com a seleção e o foco acompanhando.

## Direção visual
Tema escuro premium com identidade forte: grafites quase pretos com um fio de azul, bordas finas, cantos de 12 px e acentos saturados usados em pontos pequenos (indicadores, anéis, ícones, progresso), nunca em grandes áreas. O wallpaper continua sendo o foco. Direção definida pela referência de 2026-12-15 (ADR 0009); ela substitui a paleta contida "Mineral Blue" do rascunho original.

## Referências visuais
Recebidas em 2026-12-15. As imagens não são versionadas.

**Referência 1** (estilo geral): fundos escuros e frios, barra de título integrada, item selecionado com preenchimento discreto, painel flutuante e compacto.

**Referência 2** (aprovada como alvo, "nesse nível de detalhe"): uma área de trabalho completa em 2557x904. Medidas tiradas dos pixels da imagem:

| Elemento | Medida |
|---|---|
| Barra superior | 36 px, fundo `#11121A`, borda inferior de 1 px; menus Aplicativos, Locais, Sistema; seletor de áreas de trabalho em pílula (26 px, raio 6, item ativo `#36373E` com ponto violeta); data em texto secundário e hora em negrito |
| Janelas | raio 12, borda de 1 px; barra de título de 40 px com o ícone do app num quadrado tingido; barra de ferramentas de 44 px; barra de status de 36 px |
| Gerenciador de arquivos | barra lateral `#181A24` com rótulo de seção, ícones coloridos por tipo e contagens à direita; item ativo `#383A42`, raio 6; área de conteúdo `#141621`; painel de detalhes com cartão `#23252F`; campo de busca `#272932` com borda `#373942`, 28 px |
| Widgets | 257 px de largura, raio 12, borda de 1 px `#292B33`, fundo `#141720`, 15 px entre eles; título com ícone e um rótulo apagado à direita |
| Sistema | três anéis (CPU, memória, disco) com o valor no centro e o rótulo embaixo |
| Rede | nome da rede, download e upload em fonte monoespaçada, gráfico de linha violeta |
| Clima | ícone num círculo, temperatura grande, condição, cidade e previsão de três dias |
| Relógio | hora grande e fina, data por extenso e uma linha de progresso violeta |
| Player | cartão de 290 px, capa, título, artista, favorito rosa, barra de progresso e cinco controles, com o play num círculo |
| Dock | 65 px de altura, raio 12, borda de 1 px; cartões de 40 px com raio 8, fundo tingido pelo matiz do app e borda superior mais clara; separadores; ponto sob apps abertos e traço violeta sob o ativo |
| Ícones da área de trabalho | traço fino, coloridos por tipo, com rótulo embaixo |

Os matizes de destaque da referência coincidem com os da paleta Dracula (licença MIT). Eles são usados aqui como valores de cor sobre fundos próprios; o nome e os demais elementos da Dracula não são usados.

## Paleta
| Token | Valor | Uso |
|---|---|---|
| `ink` | `#0F1119` | Terminal, o fundo mais profundo |
| `obsidian` | `#11121A` | Barra superior e dock |
| `night` | `#141621` | Área de conteúdo |
| `graphite` | `#181A24` | Janela, barra lateral, barra de status |
| `carbon` | `#1B1D28` | Barra de título e de ferramentas, dicas |
| `slate` | `#23252F` | Cartões elevados |
| `steel` | `#272932` | Campos e botões |
| `iron` | `#383A42` | Item ativo |
| `seam` / `ridge` | `#282A33` / `#33353D` | Bordas discretas / de contorno |
| `muted` | `#9EA6CB` | Rótulos, contagens, legendas |
| `haze` | `#C3C8E0` | Texto secundário |
| `pearl` | `#F2F3F3` | Texto principal |
| `violet` | `#BD93F9` | Acento: foco, progresso, item ativo, logo |
| `cyan` | `#8BE9FD` | Pastas, arquivos, rede, links |
| `blue` | `#86A6FF` | Azul do terminal |
| `green` | `#50FA7B` | Positivo, bateria, música, prompt |
| `orange` | `#FFB86C` | Aviso, documentos de texto |
| `pink` | `#FF79C6` | Favorito, link visitado |
| `yellow` | `#F1FA8C` | Sol, amarelo do terminal |
| `red` | `#FF6E6E` | Erro, fechar |

A fonte canônica é `themes/obsidiana/tokens.toml`; esta tabela precisa acompanhar o arquivo.

Diferenças deliberadas em relação à referência, para cumprir as regras de contraste (inclusive em Glass sobre o pior wallpaper):
- `muted` é `#9EA6CB`, e não `#7880A4`: o valor da referência mede 4,47:1 sobre a janela, abaixo do AA.
- `red` é `#FF6E6E`, e não `#FF5555`, para o texto de erro passar no Glass.
- A seleção do Qt (`color.selection.background`) é `iron` com 15% de violeta. A referência usa cinza puro, mas o Breeze pinta caixas de seleção e barras de progresso com a cor de seleção, e elas ficariam sem acento.

## Regras de uso
- Violeta é o acento único de estado: foco, progresso, item ativo, indicador do dock.
- Os demais matizes (`color.tint.*`) identificam tipos (pasta, documento, código, música) e dados (rede, clima). Fundos tingidos misturam o matiz à superfície, nunca o usam puro.
- Não usar acentos saturados em grandes áreas.
- Estados de hover, foco, pressionado, selecionado, desabilitado e erro têm tokens próprios.
- Contraste é medido pelo validador (`make validate`), não avaliado só visualmente.

### Política de contraste em Glass
As regras `[[contrast]]` dos tokens são verificadas nos dois modos. Em Glass, cada superfície translúcida é composta sobre preto e sobre branco, e vale o pior resultado: o texto continua legível mesmo sobre um wallpaper claro.

### Nível do Glass
A intensidade é um único valor, `modes.glass.level`, de 0 (quase opaco) a 1. Cada superfície interpola entre `opacity` (nível 0) e `opacity_strong` (nível 1). `opacity_strong` é a menor opacidade em que as regras de contraste da superfície ainda passam, então toda a faixa é legível.

| Superfície | Nível 0 | Padrão (0,4) | Nível 1 |
|---|---|---|---|
| Barra de título e cabeçalho | 0,95 | 0,898 | 0,82 |
| Barra lateral | 0,96 | 0,928 | 0,88 |
| Área de conteúdo | 0,98 | 0,948 | 0,90 |
| Painel | 0,92 | 0,888 | 0,84 |
| Menus | 0,96 | 0,912 | 0,84 |
| Terminal | 0,96 | 0,924 | 0,87 |

Consequência: com a regra do pior wallpaper (branco), o Glass é sempre discreto. Uma translucidez mais visível só é possível mudando essa política.

## Glass
- Blur/translucidez apenas em superfícies onde não prejudiquem leitura.
- Dolphin: área de arquivos quase opaca; transparência concentrada em áreas periféricas, como sidebar e superfícies de toolbar, conforme suporte real. O Breeze 6.8.4 não tem esse suporte. Por isso, o estilo dos aplicativos é um tema Kvantum gerado dos tokens (ADR 0012):
  - pílulas de seleção cinza com `color.selection.background`;
  - campos e botões arredondados com `geometry.radius_*` (`frame.expansion` = 2 x raio);
  - foco com a borda de destaque, menus com `radius_large`;
  - janela e vistas com o alfa do nível de Glass e blur; no Solid, tudo opaco.

  As pastas usam o tema de ícones do tema (`Obsidiana`), tudo em traço, como na referência 2:
  - na área de arquivos, toda pasta é o mesmo contorno em ciano (`style.folder`), sem preenchimento, com 48 px (`dolphin.icon_size`);
  - na barra lateral, o símbolo do tipo em traço na cor do tipo: início ciano, área de trabalho violeta, documentos laranja, imagens rosa, músicas verdes, downloads e lixeira em `text.secondary`;
  - lixeira, recentes e discos grandes são o próprio símbolo em traço.
  - A barra lateral e a área de arquivos são separadas por uma linha de 1 px (`color.border.subtle`), que fica violeta ao arrastar.
  - A barra de status do Dolphin ocupa a largura toda (`dolphin.status_bar = "FullWidth"`), com o espaço livre em barra violeta.
- Evitar texto sobre wallpaper complexo sem camada de contraste suficiente.

## Solid
- Mesma composição e hierarquia do Glass, com superfícies opacas.
- Não deve parecer um tema independente ou uma paleta alternativa.

## Tipografia e espaçamento
Raios: 6 (item ativo, campos, seletor), 8 (cartões do dock, botões), 12 (janelas, widgets, dock, menus). Bordas de 1 px. Controles de 28 px, barra de título de 40 px. Os valores ficam em `[geometry]` e `[layout]` dos tokens; templates não usam números soltos.

Espaçamento dos widgets: múltiplos de `geometry.spacing_unit` (4 px).

| Nome no `Style.qml` | Valor | Uso |
|---|---|---|
| `gapTight` | 4 | texto e seu complemento (temperatura e condição, título e artista) |
| `gap` | 8 | ícone e rótulo, itens de uma lista, linhas da previsão |
| `gapWide` | 12 | blocos de um cartão (cabeçalho, conteúdo, controles) |
| `card_padding` | 16 | do conteúdo à borda do cartão, nos quatro lados |

`card_padding` inclui os 8 px de `frame_padding` da moldura do Plasma; o componente `Card` soma o resto. O Plasma arredonda posição e tamanho dos widgets da área de trabalho para uma grade de 16 px, contada a partir do canto da área útil da tela: a tela menos os painéis que reservam espaço, como a barra superior e o dock sempre visível (verificado no Plasma 6.8.4). Os cartões ficam a 48 px das bordas da tela, da barra superior e do dock. Por isso as alturas dos cartões são múltiplos de 16 (144, 160 e 208), os cartões ficam a 16 px uns dos outros, e o conteúdo foi ajustado para sobrar no máximo 4 px, divididos igualmente em cima e embaixo. O conteúdo nunca estica: a sobra não vai para os espaços entre os itens.

Fontes: Inter Variable na interface e JetBrains Mono no terminal e em números, distribuídas com o tema (componente `fonts`, ADR 0010). A referência não informa as fontes; a escolha é por semelhança visual.

## Acessibilidade
- Verificar contraste de texto normal e grande.
- Não depender apenas da cor para comunicar estado.
- Garantir foco visível e estados selecionados legíveis.
- Verificar escalas e densidade em diferentes resoluções.
