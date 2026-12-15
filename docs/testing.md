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

## Comandos
Implementados no `Makefile` (ver `development.md`): `make test`, `make lint`, `make format-check`, `make typecheck`, `make validate` e `make check`. `lint` e `format-check` também rodam ShellCheck e shfmt em `scripts/gbg-install`. Testes de ambiente usarão o marcador `environment`; ainda não existe nenhum.

## Instalador
Os testes do instalador (`tests/test_installer.py`, `tests/test_install_units.py`) rodam sobre um HOME temporário. As ferramentas do KDE são substituídas por `tests/fakes.py`, que lê e grava arquivos INI reais e reproduz o comportamento observável das ferramentas reais (recusar nomes indisponíveis, ignorar nomes já aplicados). O comportamento dentro de uma sessão Plasma real só é verificado com autorização e fica registrado em `compatibility.md`.

Os comandos `layout` têm testes próprios (`tests/test_layout_installer.py`). O plasmashell simulado guarda os painéis em memória e os grava ao parar, como o real, então uma restauração feita com o shell rodando falha no teste.

## Script de layout
`tests/test_layout_script.py` executa o script de layout gerado no motor JavaScript do Qt (`qml6 -platform offscreen`), contra uma simulação da API de scripts do Plasma 6. Os testes verificam painéis, widgets, configuração, idempotência, a recusa com widgets bloqueados e os efeitos dos tokens. Sem o `qml6`, esses testes são pulados, com o motivo indicado. A simulação não prova que o Plasma aceita cada chave de configuração; isso é verificado no desktop.
