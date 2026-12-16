# ADR 0001 — Tokens como fonte única da identidade visual

- Status: Aceito (2026-12-15). Antes estava "Proposto", embora o `AGENTS.md` já tratasse os tokens centralizados como obrigatórios.
- Contexto: múltiplos componentes KDE precisam compartilhar cores, dimensões e estados.
- Decisão: manter tokens centralizados em `palette/tokens.toml`; gerar ou validar artefatos a partir deles. Desde o ADR 0018, um arquivo por tema: `themes/<tema>/tokens.toml`.
- Consequências: reduz divergência entre componentes e modos; exige validação do esquema e rastreabilidade entre tokens e arquivos gerados.
