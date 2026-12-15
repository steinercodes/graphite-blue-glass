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
Implementados no `Makefile` (ver `development.md`): `make test`, `make lint`, `make format-check`, `make typecheck`, `make validate` e `make check`. Testes de ambiente usarão o marcador `environment`; ainda não existe nenhum.
