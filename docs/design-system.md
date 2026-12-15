# Design System — Graphite Blue Glass

Identidade visual chamada "Graphite Blue / Nocturne" no rascunho original.

## Direção visual
Tema escuro premium, minimalista e contido. O wallpaper cinematográfico deve continuar sendo o foco. Evitar neon, saturação excessiva, excesso de widgets e semelhança visual explícita com temas existentes.

## Referências visuais
Recebidas em 2026-12-15 como exemplos de estilo, não como modelos a copiar. As imagens não são versionadas. Características adotadas:
- Fundos muito escuros e frios, com contraste suave entre janela, barra lateral e área de conteúdo.
- Barra de título integrada à barra de ferramentas, sem faixa separada de outra cor.
- Botões de janela circulares e pequenos, em tons suaves (fechar, minimizar, maximizar).
- Acento usado em texto, ícones e marcadores, não em grandes áreas.
- Item selecionado na barra lateral com preenchimento discreto e arredondado.
- Cantos arredondados, bordas finas ou ausentes, sombras amplas e suaves.
- Painel flutuante e compacto.
- No modo Glass, a translucidez deixa o wallpaper perceptível nas superfícies periféricas, mas o texto continua legível (regra de contraste sobre o fundo mais desfavorável).

Diferença deliberada em relação às referências: os acentos seguem a paleta contida deste projeto (Mineral Blue e lavanda rara), em vez de ciano ou rosa saturados.

## Paleta inicial (provisória)
| Token | Valor inicial | Uso |
|---|---|---|
| Obsidian | `#151820` | Fundo mais profundo |
| Graphite | `#202631` | Superfícies principais |
| Slate | `#303B4B` | Superfícies elevadas |
| Mineral Blue | `#788DA8` | Acento primário |
| Mist Lavender | `#A3A0BB` | Acento secundário raro |
| Soft Silver | `#D5D9E1` | Texto claro |

Os valores são ponto de partida, não valores finais. A fonte canônica é `palette/tokens.toml`; as tabelas desta página são referência e precisam acompanhar o arquivo.

### Medições de contraste (paleta provisória, 2026-12-15)
Razão de contraste WCAG 2.x, calculada a partir da luminância relativa dos valores hexadecimais acima. Mínimos: 4,5:1 para texto normal (AA) e 3:1 para texto grande.

| Texto | Fundo | Razão | Resultado |
|---|---|---|---|
| Soft Silver | Obsidian | 12,54:1 | AA |
| Soft Silver | Graphite | 10,73:1 | AA |
| Soft Silver | Slate | 8,01:1 | AA |
| Mineral Blue | Obsidian | 5,22:1 | AA |
| Mineral Blue | Graphite | 4,46:1 | apenas texto grande |
| Mineral Blue | Slate | 3,33:1 | apenas texto grande |
| Mist Lavender | Obsidian | 7,02:1 | AA |
| Mist Lavender | Graphite | 6,00:1 | AA |
| Mist Lavender | Slate | 4,48:1 | apenas texto grande |
| Soft Silver | Mineral Blue | 2,40:1 | falha |
| Obsidian | Mineral Blue | 5,22:1 | AA |

### Variantes derivadas (provisórias)
Para corrigir as falhas acima sem mudar a identidade, as variantes mantêm o matiz (214°) e a saturação de Mineral Blue e mudam só a luminosidade.

| Token | Valor | Uso | Contraste medido |
|---|---|---|---|
| Mineral Blue Light | `#97A7BC` | Texto de acento e links sobre qualquer superfície | 7,24:1 Obsidian; 6,20:1 Graphite; 4,63:1 Slate |
| Mineral Blue Deep | `#4D5F77` | Fundo de seleção em listas e campos | 4,61:1 com texto Soft Silver |

Regras:
- Texto de acento usa Mineral Blue Light. Mineral Blue fica para preenchimentos, bordas e indicadores.
- Texto sobre fundo Mineral Blue usa Obsidian (5,22:1), nunca Soft Silver.
- Seleções usam Mineral Blue Deep com Soft Silver. Contra Graphite, Mineral Blue Deep mede só 2,33:1, então o item selecionado precisa de um segundo indicador (borda ou marcador em Mineral Blue, 4,46:1 contra Graphite), coerente com a regra de não depender apenas da cor.
- Transparência (Glass) altera o fundo efetivo. Estas medições valem para superfícies opacas; os validadores devem medir também a composição sobre o fundo mais desfavorável.

## Regras de uso
- Mineral Blue é o acento principal para seleção, foco e ações primárias.
- Mist Lavender deve ser raro e não competir com o acento principal.
- Não usar acentos saturados em grandes áreas.
- Estados de hover, foco, pressionado, selecionado, desabilitado e erro precisam de tokens próprios.
- Contraste de texto deve ser medido, não avaliado apenas visualmente.

### Cores auxiliares (provisórias)
Definidas em `palette/tokens.toml` para estados e terminal: Pearl `#EEF0F4` (texto intenso), Sage `#8FBFA0` (positivo, maximizar), Amber `#D9BC8C` (aviso, minimizar) e Rose `#D98C96` (erro, fechar). Todas são dessaturadas, para não competir com o acento.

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
- Dolphin: área de arquivos quase opaca; transparência concentrada em áreas periféricas, como sidebar e superfícies de toolbar, conforme suporte real.
- Evitar texto sobre wallpaper complexo sem camada de contraste suficiente.

## Solid
- Mesma composição e hierarquia do Glass, com superfícies opacas.
- Não deve parecer um tema independente ou uma paleta alternativa.

## Tipografia e espaçamento
Definir tokens para família tipográfica, tamanhos, pesos, alturas de linha, raios, bordas, espaçamentos e dimensões de controles. Não espalhar números arbitrários nos templates.

## Acessibilidade
- Verificar contraste de texto normal e grande.
- Não depender apenas da cor para comunicar estado.
- Garantir foco visível e estados selecionados legíveis.
- Verificar escalas e densidade em diferentes resoluções.
