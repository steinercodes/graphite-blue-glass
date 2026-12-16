# ADR 0004 — Tecnologia do aplicativo editor

- Status: Aceito (2026-12-15). A dependência `pyside6` foi aprovada. O usuário a instalou em 2026-12-15 (`pyside6` 6.12.1, mesma versão da Qt do sistema).
- Contexto: o projeto terá um aplicativo para editar os tokens do tema (cores, opacidades, blur, raios, tipografia, espaçamentos) com prévia Glass e Solid. Ele deve parecer nativo no Plasma e reutilizar a biblioteca Python de `generator/` (ADR 0003). Estado verificado em 2026-12-15: Kirigami (KF 6.33.0) e seus módulos QML estão instalados; PySide6 e PyQt6 não estão.
- Opções:
  1. **PySide6 + QML/Kirigami.** Interface nativa do KDE, mesma linguagem do gerador, binding oficial da Qt. Exige o pacote `pyside6`, que precisa corresponder à Qt do sistema (6.12.1).
  2. **C++ + Qt 6 + Kirigami (CMake/ECM).** O caminho mais tradicional no KDE, mas exige cabeçalhos de desenvolvimento e duplicaria em C++ a validação já escrita em Python, ou exigiria uma ponte entre as linguagens.
  3. **Python + Tkinter.** Nenhuma dependência nova, mas aparência incompatível com o objetivo visual e sem integração com o Plasma.
- Recomendação: opção 1. O núcleo (tokens, validação, geração) continua usando só a biblioteca padrão, então a CLI e os testes funcionam sem PySide6; apenas `editor/` depende dele.
- Consequências, se aceita: `pyside6` passa a ser dependência opcional, restrita ao editor. A instalação continua proibida durante a fase de desenvolvimento (ADR 0002) e precisa de autorização explícita. Os testes da lógica do editor não podem depender de PySide6; os testes de interface são classificados como testes de ambiente.
- Atualização de 2026-12-16: o `matiz build` também passou a usar o PySide6, para desenhar os PNG do papel de parede e do fundo do login com o QtSvg (ADR 0015 e 0016). Ele roda num processo à parte (`matiz.svgraster`): `matiz validate`, os templates e os testes da lógica continuam só com a biblioteca padrão (os testes trocam o desenho por um falso), e sem o PySide6 o build para com a mensagem "falta o PySide6". Grupo `build` no `pyproject.toml`.
