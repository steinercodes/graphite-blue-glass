"""SVG -> PNG pelo QtSvg, o mesmo desenhista do Plasma, no momento do build.

O papel de parede é um SVG com dezenas de desfoques: desenhá-lo leva 1,5 s a 2560x1080 e 6 s a
5120x2160. O Plasma e o SDDM fariam isso a cada login; com o PNG pronto, abrir a imagem leva
cerca de 20 ms (ADR 0015).

`render_pngs` roda este módulo como processo à parte (`python -m matiz.svgraster`), um por tamanho
e em paralelo: o gerador continua sem depender do PySide6, e cada desenho tem a própria
aplicação Qt, sem tela. Um aviso `qt.svg` (o QtSvg ignorando um filtro por falta de memória, por
exemplo) reprova o build; as regras de log do Qt são fixadas para que nenhuma configuração do
usuário esconda esses avisos. O QtSvg ignora em silêncio o que não conhece (como feTurbulence):
isso não é detectado aqui.
"""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from matiz.errors import Issue, ValidationError
from matiz.i18n import _

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
GENERATOR_DIR = Path(__file__).resolve().parents[1]
TIMEOUT = 300
# Avisos e erros do QtSvg e da leitura/gravação de imagens, ligados mesmo que o usuário os desligue.
LOGGING_RULES = ";".join(f"{c}*.{lv}=true" for c in ("qt.svg", "qt.gui.imageio") for lv in ("warning", "critical"))


def png_size(data: bytes) -> tuple[int, int] | None:
    """Largura e altura do cabeçalho IHDR, ou None se não for um PNG."""
    if not data.startswith(PNG_SIGNATURE) or data[12:16] != b"IHDR":
        return None
    return int.from_bytes(data[16:20], "big"), int.from_bytes(data[20:24], "big")


def render_pngs(svg: str, sizes: list[tuple[int, int]], where: str) -> dict[tuple[int, int], bytes]:
    """Desenha `svg` em cada tamanho; erros do Qt ou do PySide6 viram ValidationError com `where`."""
    path = os.pathsep.join(filter(None, [str(GENERATOR_DIR), os.environ.get("PYTHONPATH", "")]))
    env = {
        **os.environ,
        "PYTHONPATH": path,
        "QT_QPA_PLATFORM": "offscreen",
        "QT_FORCE_STDERR_LOGGING": "1",
        # Vence o qtlogging.ini e um QT_LOGGING_RULES do usuário que desligassem os avisos.
        "QT_LOGGING_RULES": LOGGING_RULES,
        "PYTHONDONTWRITEBYTECODE": "1",
    }
    issues: list[Issue] = []
    result: dict[tuple[int, int], bytes] = {}
    with tempfile.TemporaryDirectory(prefix="matiz-raster-") as tmp:
        source = Path(tmp, "source.svg")
        source.write_text(svg, encoding="utf-8")
        jobs: list[tuple[tuple[int, int], Path, subprocess.Popen[str]]] = []
        deadline = time.monotonic() + TIMEOUT
        try:
            for width, height in sizes:
                target = Path(tmp, f"{width}x{height}.png")
                dims = [str(width), str(height)]
                args = [sys.executable, "-P", "-m", "matiz.svgraster", str(source), str(target), *dims]
                process = subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=env)
                jobs.append(((width, height), target, process))
            for size, target, process in jobs:
                try:
                    out, err = process.communicate(timeout=max(0.0, deadline - time.monotonic()))
                except subprocess.TimeoutExpired:
                    issues.append(
                        Issue(
                            where,
                            _("{size}: o desenho passou de {seconds} s").format(
                                size=f"{size[0]}x{size[1]}", seconds=TIMEOUT
                            ),
                        )
                    )
                    continue
                messages = (out + err).strip()
                if process.returncode != 0:
                    issues.append(
                        Issue(
                            where,
                            _("{size}: falhou ({code}): {messages}").format(
                                size=f"{size[0]}x{size[1]}", code=process.returncode, messages=messages
                            ),
                        )
                    )
                elif "qt.svg" in messages or "imageio" in messages:
                    issues.append(
                        Issue(
                            where,
                            _("{size}: o QtSvg avisou: {messages}").format(
                                size=f"{size[0]}x{size[1]}", messages=messages
                            ),
                        )
                    )
                else:
                    result[size] = target.read_bytes()
        finally:
            # Ctrl+C, prazo vencido ou erro: nenhum desenho fica rodando depois (nem sem a pasta dele).
            for _size, _target, process in jobs:
                if process.poll() is None:
                    process.kill()
                    process.communicate()
    if issues:
        raise ValidationError(issues)
    return result


def _main(argv: list[str]) -> int:
    source, target, width, height = argv[0], argv[1], int(argv[2]), int(argv[3])
    try:
        from PySide6.QtCore import Qt
        from PySide6.QtGui import QGuiApplication, QImage, QImageWriter, QPainter
        from PySide6.QtSvg import QSvgRenderer
    except ImportError as exc:
        print(_("falta o PySide6 (pacote pyside6) para desenhar o SVG: {error}").format(error=exc), file=sys.stderr)
        return 2
    app = QGuiApplication([sys.argv[0]])
    renderer = QSvgRenderer(source)
    if not renderer.isValid():
        print(_("{source}: SVG inválido para o QtSvg").format(source=source), file=sys.stderr)
        return 1
    image = QImage(width, height, QImage.Format.Format_RGB32)
    image.fill(Qt.GlobalColor.black)
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    renderer.render(painter)
    painter.end()
    writer = QImageWriter(target, b"png")
    if not writer.write(image):
        print(f"{target}: {writer.errorString()}", file=sys.stderr)
        return 1
    del app
    return 0


if __name__ == "__main__":
    sys.exit(_main(sys.argv[1:]))
