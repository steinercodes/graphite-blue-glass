# ADR 0002 — Desenvolvimento sem alterar o desktop ativo

- Status: Aceito
- Contexto: a implementação deve ser revisável e não pode comprometer a configuração de trabalho do usuário.
- Decisão: durante a fase de desenvolvimento, não instalar dependências, aplicar temas, modificar `~/.config`/`~/.local/share`, nem reiniciar Plasma/KWin.
- Consequências: validação visual real será uma etapa separada e explicitamente autorizada; testes de geração e validação devem usar diretórios temporários.
- Atualização de 2026-12-16: a pedido do usuário, o editor passou a gravar a sobreposição no perfil (`~/.config/graphite-blue-glass/overrides.toml`) e a aplicar o tema pela página Aplicar, sempre pelo instalador e com confirmação (docs/editor.md). A regra continua valendo para quem desenvolve: testes e verificações usam HOME temporário, e nada é aplicado sem autorização.
