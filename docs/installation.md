# Instalação e ciclo de vida

> Especificação futura. Não executar até que o instalador seja implementado e validado.

## Requisitos
- Detectar sessão Plasma, versão, Wayland/X11 e ferramentas disponíveis.
- Distinguir dependências obrigatórias de opcionais.
- Apresentar resumo do que será alterado antes de prosseguir.
- Criar backup verificável antes de modificar arquivos.
- Permitir instalação por componente e escolha Glass/Solid.
- Não usar sudo por padrão; justificar qualquer exceção.
- Não sobrescrever configurações existentes sem consentimento explícito.
- Ser o único caminho para aplicar o tema. O editor (`editor.md`) delega a aplicação ao instalador.

## Operações previstas
- `doctor`: diagnóstico somente leitura.
- `backup`: cópia dos arquivos que serão alterados, com manifesto.
- `install`: instalação interativa e reversível.
- `mode glass|solid`: alternar modo e informar componentes que exigem reinício de aplicação.
- `restore`: restaurar backup selecionado.
- `uninstall`: remover apenas arquivos instalados pelo projeto, preservando dados preexistentes.

## Segurança
Validar caminhos canônicos, evitar traversal, usar escrita atômica quando possível e manter manifesto de propriedade dos arquivos. Não apagar diretórios inteiros de temas do usuário. Não prometer rollback perfeito para configurações que o KDE ou aplicativos reescrevam de forma independente.

## Dependências
Kvantum é uma dependência potencial aprovada para a fase de aplicação, mas não deve ser instalada durante o desenvolvimento dos artefatos. Confirmar disponibilidade e compatibilidade no momento da instalação.
