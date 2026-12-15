# vendor/

Arquivos de terceiros distribuídos com o tema, sem alteração. O gerador copia cada um para `build/<modo>/` e confere o sha256 registrado em `src/components.toml` (`[[asset]]`). Para atualizar um arquivo, troque-o aqui, registre a origem abaixo e atualize o sha256.

## Fontes (`fonts/`)
Licença: SIL Open Font License 1.1, que permite redistribuir com o texto da licença (`*-OFL.txt`, copiados junto). Baixadas em 2026-12-15 das releases oficiais no GitHub, que não publicam checksums; os valores abaixo foram calculados no download.

| Família | Versão | Origem | sha256 do arquivo baixado |
|---|---|---|---|
| Inter Variable | 4.1 | `https://github.com/rsms/inter/releases/download/v4.1/Inter-4.1.zip` | `9883fdd4a49d4fb66bd8177ba6625ef9a64aa45899767dde3d36aa425756b11e` |
| JetBrains Mono | 2.304 | `https://github.com/JetBrains/JetBrainsMono/releases/download/v2.304/JetBrainsMono-2.304.zip` | `6f6376c6ed2960ea8a963cd7387ec9d76e3f629125bc33d1fdcd7eb7012f7bbf` |

Arquivos extraídos:

| Arquivo | Origem no zip |
|---|---|
| `InterVariable.ttf`, `InterVariable-Italic.ttf` | mesmos nomes |
| `Inter-OFL.txt` | `LICENSE.txt` |
| `JetBrainsMono-Variable.ttf`, `JetBrainsMono-Variable-Italic.ttf` | `fonts/variable/JetBrainsMono[wght].ttf` e `JetBrainsMono-Italic[wght].ttf` |
| `JetBrainsMono-OFL.txt` | `OFL.txt` |

São fontes variáveis: um arquivo cobre todos os pesos (Thin a Black). O `fc-scan` as identifica como "Inter Variable" e "JetBrains Mono".
