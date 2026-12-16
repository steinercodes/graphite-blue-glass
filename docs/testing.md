# Estratégia de testes

## Camadas
### Unitários
- Parsing e validação dos tokens.
- Cálculos de contraste e normalização de cores.
- Renderização de templates.
- Construção e validação de caminhos.
- Tratamento de argumentos e erros da CLI.
- Lógica do editor sem interface gráfica: modelo de tokens, desfazer/refazer, diff e bloqueio de salvamento inválido.

### Integração
- Geração completa em diretório temporário.
- Verificação de consistência entre Glass e Solid.
- Referências entre arquivos e assets.
- Backup/restauração em fixtures temporárias.
- Instalação simulada sem escrita no HOME real.
- Salvamento do editor: gravação atômica e recusa de arquivos inválidos ou corrompidos.

### Validação estática
- Ruff e mypy, conforme configurados.
- ShellCheck e shfmt.
- XML/SVG bem-formado.
- Referências a assets existentes.
- `git diff --check`.

## Critérios
- Testes devem validar comportamento observável.
- Não usar mocks para tudo: manter testes de integração com arquivos reais temporários.
- Não depender de rede, GPU ou sessão Plasma para testes unitários.
- Testes que exigem ambiente KDE ou interface gráfica (incluindo a interface do editor) devem ser identificados como testes de ambiente e não confundidos com testes unitários.
- Falhas e testes não executados devem ser reportados claramente.

## Widgets QML
`tests/test_plasmoids.py` confere os pacotes gerados:
- metadados e ID igual ao nome da pasta;
- estilo vindo dos tokens;
- cópias idênticas dos arquivos compartilhados;
- todo glifo usado existe;
- `qmllint --max-warnings 0` em cada pacote;
- a lógica das views, executada no `qml6 -platform offscreen` com `LC_ALL=C.UTF-8`: progresso do dia, datas, percentuais, taxas, gráfico, áreas de trabalho.

Sem `qmllint` ou `qml6`, os testes correspondentes são pulados, com o motivo indicado.

Os `main.qml` usam módulos do Plasma e são verificados à mão, sem instalar nada. O comando abaixo carrega cada widget no runtime real do Plasma, com dados e configuração isolados numa pasta temporária. Ele não cria janela visível. Os sensores, o MPRIS e o NetworkManager são lidos do barramento da sessão, sem escrita:

```sh
D=$(mktemp -d); mkdir -p "$D/data/plasma"; cp -r build/obsidiana/glass/plasma/plasmoids "$D/data/plasma/"
for w in clock player system network weather places session workspaces topclock dock launcher; do
  code=0
  XDG_DATA_HOME="$D/data" XDG_CONFIG_HOME="$D/config" XDG_CACHE_HOME="$D/cache" XDG_STATE_HOME="$D/state" \
    QT_QPA_PLATFORM=offscreen timeout 60 plasmawindowed --smoke-test "org.graphiteblue.$w" >"$D/$w.log" 2>&1 || code=$?
  echo "$w: saída $code"; grep graphiteblue "$D/$w.log"
done
```

Todos devem sair com código 0 e sem nenhuma linha com `graphiteblue`. Um erro de tipo faz o `plasmawindowed` sair com código 1; uma queda, com 134 ou 139; um travamento, com 124 (o `timeout`). Um erro de execução aparece no log com o caminho do arquivo. O código é guardado antes do `grep`: num pipe, ele seria o do `grep`, e uma queda passaria despercebida. Verificado em 2026-12-16 (Plasma 6.8.4): os dez saem com 0 e sem mensagens. Não use `dbus-run-session` aqui: o barramento privado ativa portais e o gerenciador de atividades, que ficam rodando.

## Editor
`tests/test_editor_session.py` testa o núcleo sem interface gráfica, e `tests/test_editor_app.py` testa a ponte e o aplicativo, com PySide6. Sem o PySide6, esses últimos são pulados, com o motivo indicado.
- O aplicativo é aberto offscreen em cada página com `--screenshot`.
- O teste falha se o QML emitir qualquer aviso ou se algum arquivo for gravado só por abrir.
- Offscreen, o Qt Quick usa o renderizador por software, sem efeitos de shader. Por isso o blur da prévia só é conferido à mão, numa sessão gráfica: `make editor OVERRIDES=/tmp/x.toml`.

## Comandos
Implementados no `Makefile` (ver `development.md`): `make test`, `make lint`, `make format-check`, `make typecheck`, `make validate` e `make check`. `lint` e `format-check` também rodam ShellCheck e shfmt em `scripts/matiz-install`. Testes de ambiente usarão o marcador `environment`; ainda não existe nenhum.

## Instalador
Os testes do instalador (`tests/test_installer.py`, `tests/test_install_units.py`) rodam sobre um HOME temporário. As ferramentas do KDE são substituídas por `tests/fakes.py`, que lê e grava arquivos INI reais e reproduz o comportamento observável das ferramentas reais (recusar nomes indisponíveis, ignorar nomes já aplicados). O comportamento dentro de uma sessão Plasma real só é verificado com autorização e fica registrado em `compatibility.md`.

Os comandos `layout` têm testes próprios (`tests/test_layout_installer.py`). O plasmashell simulado guarda os painéis em memória e os grava ao parar, como o real, então uma restauração feita com o shell rodando falha no teste.

## Script de layout
`tests/test_layout_script.py` executa o script de layout gerado no motor JavaScript do Qt (`qml6 -platform offscreen`), contra uma simulação da API de scripts do Plasma 6. Os testes verificam painéis, widgets, configuração, idempotência, a recusa com widgets bloqueados e os efeitos dos tokens. Sem o `qml6`, esses testes são pulados, com o motivo indicado. A simulação não prova que o Plasma aceita cada chave de configuração; isso é verificado no desktop.
