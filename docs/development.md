# Desenvolvimento

## Antes de começar
1. Leia `AGENTS.md` e `DEFINITION_OF_DONE.md`.
2. Inspecione o estado atual do repositório e o branch (`git status`).
3. Confirme a versão mínima de Python e ferramentas declaradas em `pyproject.toml`. O arquivo ainda não existe, então nenhuma versão mínima está declarada.
4. Não instale pacotes nem aplique configurações durante a fase de construção dos artefatos.

## Fluxo recomendado
1. Abrir uma tarefa pequena e definir critérios de aceitação.
2. Atualizar tokens ou especificações antes de alterar arquivos derivados.
3. Implementar a mudança na fonte correta.
4. Regenerar artefatos.
5. Executar testes e validadores aplicáveis.
6. Revisar `git diff` e `git diff --check`.
7. Atualizar documentação/changelog.
8. Reportar evidências e limitações.

## Qualidade Python
Adotar Ruff para lint/formatação e pytest para testes. Type checking pode ser feito com mypy quando o projeto definir sua configuração. Evitar dependências se a biblioteca padrão atender ao caso.

## Qualidade Shell
Scripts devem validar argumentos, dependências e caminhos; citar variáveis; falhar de forma explícita; e evitar `eval`. Executar ShellCheck e shfmt quando disponíveis.

## Gerador
O gerador deve:
- Ter entradas e saídas explícitas.
- Validar tokens antes de gerar.
- Ser determinístico e idempotente.
- Não acessar rede nem configurações pessoais.
- Não escrever fora do diretório de saída informado.
- Oferecer modo de validação sem escrita, se viável.
- Produzir erros acionáveis.

## Testes
Testar lógica pura com testes unitários. Testar geração com fixtures temporárias. Testar instalação/backup/restore em diretórios temporários ou ambiente isolado, nunca na configuração ativa do usuário durante desenvolvimento.
