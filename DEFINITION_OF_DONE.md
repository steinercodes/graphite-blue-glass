# Definition of Done (DoD)

Uma tarefa só pode ser considerada concluída quando todos os critérios aplicáveis abaixo forem atendidos.

## Implementação
- [ ] O comportamento solicitado está implementado e alinhado às especificações.
- [ ] A alteração tem escopo limitado e não inclui arquivos não relacionados.
- [ ] Não há lógica duplicada evitável nem abstrações desnecessárias.
- [ ] Erros e situações inválidas são tratados explicitamente.
- [ ] Glass e Solid preservam a mesma identidade, geometria e hierarquia visual, salvo diferenças documentadas de material/transparência.

## Testes e validação
- [ ] Testes unitários foram adicionados/atualizados quando existe lógica testável.
- [ ] Testes de integração foram adicionados quando há interação entre componentes.
- [ ] Validadores de XML/SVG e referências foram executados para assets alterados.
- [ ] Lint, type checking e ShellCheck foram executados quando aplicáveis e disponíveis.
- [ ] Nenhum teste é declarado aprovado sem execução.
- [ ] Limitações de ambiente que impediram testes estão registradas.

## Segurança e reversibilidade
- [ ] Nenhuma alteração foi feita fora do repositório sem autorização.
- [ ] Operações potencialmente destrutivas exigem confirmação e têm salvaguardas.
- [ ] Instalação/remoção preserva arquivos preexistentes e oferece backup/restore.
- [ ] Caminhos são validados e não permitem escrita arbitrária fora dos destinos esperados.
- [ ] Nenhuma dependência ou comando privilegiado foi introduzido sem justificativa.

## Documentação
- [ ] README e documentação específica refletem o comportamento atual.
- [ ] Dependências, versões verificadas e limitações estão explícitas.
- [ ] Novos comandos e opções têm exemplos.
- [ ] Decisões arquiteturais relevantes foram registradas.

## Revisão final
- [ ] `git diff --check` foi executado.
- [ ] O diff foi revisado integralmente.
- [ ] Não há credenciais, dados pessoais, arquivos temporários ou artefatos acidentais.
- [ ] O resumo final lista arquivos alterados, testes executados e resultados reais.

## Exceções
Se algum critério não for aplicável, explique por quê. Se não puder ser cumprido por limitação do ambiente, marque como pendente — nunca como aprovado.
