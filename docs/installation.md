# Instalação e ciclo de vida

> Implementado em `scripts/gbg_install/` (atalho: `scripts/gbg-install`). Testado com um HOME temporário e um KDE simulado (`tests/test_installer.py`). A primeira instalação real foi feita em 2026-12-15 (`compatibility.md`); `mode`, `restore` e `uninstall` ainda não foram usados no desktop. Decisões de projeto: ADR 0007.

## Uso
Gere os artefatos e confira o ambiente antes de instalar:

```sh
make build
scripts/gbg-install doctor            # diagnóstico, só leitura
scripts/gbg-install install --dry-run # mostra o plano, não altera nada
scripts/gbg-install install           # mostra o plano e pede confirmação
```

| Operação | O que faz |
|---|---|
| `doctor` | Diagnóstico somente leitura: desktop, sessão, versão do Plasma, ferramentas, build, links simbólicos nas configurações, registro da instalação, backups e blur do KWin. Sai com 1 se algo impede a instalação |
| `status` | O que está instalado, o que está aplicado agora e quantos backups existem |
| `backup [--list]` | Backup das configurações de aparência e layout, ou a lista dos backups |
| `install [--mode glass\|solid] [--component ID]...` | Instala ou atualiza os arquivos e aplica na sessão. Padrão: modo Glass, todos os componentes |
| `mode glass\|solid` | Troca de modo: reaplica os nomes do outro modo e o perfil do Konsole correspondente |
| `restore [ID]` | Restaura um backup (padrão: o mais recente) |
| `uninstall` | Volta ao que estava aplicado antes da instalação e remove os arquivos instalados |

`install`, `mode`, `restore` e `uninstall` aceitam `--dry-run` (mostra o plano e para) e `--yes` (não pergunta). Fora de um terminal, sem `--yes`, a operação é recusada. Códigos de saída: 0 sucesso ou simulação; 1 recusado, cancelado ou falhou; 2 uso incorreto.

## Componentes
| Id | Arquivos em `$XDG_DATA_HOME` | Aplicação na sessão |
|---|---|---|
| `color-scheme` | `color-schemes/GraphiteBlue{Glass,Solid}.colors` | `plasma-apply-colorscheme` |
| `plasma-theme` | `plasma/desktoptheme/GraphiteBlue{Glass,Solid}/` | `plasma-apply-desktoptheme` |
| `konsole` | `konsole/GraphiteBlue{Glass,Solid}.colorscheme` e `konsole/GraphiteBlue.profile` | `DefaultProfile` em `konsolerc`, via `kwriteconfig6`; vale para janelas novas |

Os dois modos são instalados juntos, então trocar de modo não copia temas inteiros. O perfil do Konsole tem o mesmo nome nos dois modos e recebe o conteúdo do modo ativo. Componentes podem ser acrescentados com `install --component`. Para retirar um, use `uninstall` e instale de novo.

## Garantias
- **Plano antes de agir.** Toda operação que altera algo monta o plano inteiro, recusa conflitos antes de qualquer escrita, mostra o plano e pede confirmação.
- **Backup verificável.** A primeira instalação copia as configurações de aparência e layout (`kdeglobals`, `plasmarc`, `plasmashellrc`, `plasma-org.kde.plasma.desktop-appletsrc`, `kwinrc`, `kwinrulesrc`, `kglobalshortcutsrc`, `kcminputrc`, `ksplashrc`, `kscreenlockerrc`, `breezerc`, `konsolerc`, `dolphinrc`). Ficam em `$XDG_STATE_HOME/graphite-blue-glass/backups/<id>/`, com sha256, permissões e a ausência dos arquivos que não existiam. O backup é montado numa pasta temporária e só recebe o nome final completo; um backup corrompido é recusado inteiro.
- **Nada alheio é sobrescrito sem consentimento.** Um arquivo que já existe e não foi instalado pelo projeto exige `--replace-existing`; o original vai para o backup e volta no `uninstall`. Um arquivo instalado e depois editado exige `--force`, e a versão editada vai para o backup.
- **Propriedade por hash.** O registro (`installed.json`) guarda o sha256 de cada arquivo instalado. A remoção só apaga arquivos idênticos ao instalado; os editados são mantidos e informados. Só são apagadas as pastas que o instalador criou, e só se estiverem vazias.
- **À prova de interrupção.** Gravação atômica, trava contra execuções simultâneas e um diário: se a instalação parar no meio, a próxima execução reconhece o que já foi gravado e conclui.
- **Caminhos seguros.** Recusa `..`, caminhos absolutos em registros e backups, e links simbólicos. Arquivos de configuração que são links (por exemplo, dotfiles) bloqueiam a operação antes de qualquer alteração.
- **Sem sudo.** Tudo fica nas pastas XDG do usuário.

## Desinstalar e restaurar
- `uninstall` é cirúrgico. Reaplica o esquema de cores e o tema do Plasma que estavam ativos antes da instalação, devolve o perfil anterior do Konsole (ou apaga a chave, se não havia) e remove os arquivos instalados. Outras mudanças feitas depois em `kdeglobals` ou `konsolerc` são preservadas. Se a reaplicação falhar, nenhum arquivo é removido.
- `restore` devolve arquivos inteiros. Antes, guarda o estado atual num novo backup, então todo restore pode ser desfeito. Também reaplica o esquema de cores e o tema do Plasma registrados no backup. Painéis, atalhos e efeitos do KWin podem exigir sair e entrar na sessão.
- O instalador nunca apaga backups.

## Limitações conhecidas
- Se um tema Graphite Blue já estiver aplicado sem ter sido instalado pelo instalador (cópia manual), a instalação é recusada, porque o estado anterior não pode ser registrado. Volte ao tema anterior e remova as cópias antes.
- As ferramentas `plasma-apply-*` ignoram um nome já aplicado. Para recarregar um tema regenerado (por exemplo, com outro nível Glass), o instalador aplica o do outro modo e volta. Se o Plasma ainda mostrar a versão antiga por cache, isso precisa ser verificado no desktop real.
- O build não é comparado com os tokens: o instalador confere a integridade de `build/` pelo manifesto, mas não se ele está atualizado. Rode `make build` depois de mudar tokens.
- Não há rollback perfeito para configurações que o KDE ou os aplicativos reescrevem por conta própria.

## Dependências
Obrigatórias: Python 3.11 ou superior, `kreadconfig6`, `kwriteconfig6`, `plasma-apply-colorscheme` e `plasma-apply-desktoptheme`. Opcional: `qdbus6`, usado pelo `doctor` para consultar o blur. Kvantum continua aprovado como dependência potencial, mas não é usado.
