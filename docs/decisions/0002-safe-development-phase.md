# ADR 0002 — Desenvolvimento sem alterar o desktop ativo

- Status: Aceito
- Contexto: a implementação deve ser revisável e não pode comprometer a configuração de trabalho do usuário.
- Decisão: durante a fase de desenvolvimento, não instalar dependências, aplicar temas, modificar `~/.config`/`~/.local/share`, nem reiniciar Plasma/KWin.
- Consequências: validação visual real será uma etapa separada e explicitamente autorizada; testes de geração e validação devem usar diretórios temporários.
