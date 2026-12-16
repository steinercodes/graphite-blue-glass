"""Instalador do Matiz: diagnóstico, backup, instalação, modo, restauração e remoção.

Opera no ambiente do usuário (pastas XDG) a partir dos artefatos validados em
`build/`. Toda alteração é planejada, mostrada e confirmada antes de acontecer.
"""

# Respostas que confirmam o `[s/N]` dos dois scripts, nos idiomas do Matiz (ADR 0019): a dica da
# pergunta é traduzida (`[y/N]`, `[j/N]`...), então qualquer uma delas vale, em qualquer idioma.
YES_ANSWERS = frozenset({"s", "sim", "si", "sí", "sì", "y", "yes", "j", "ja"})
