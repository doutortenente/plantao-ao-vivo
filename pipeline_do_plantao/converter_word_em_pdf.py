"""Converte Word em PDF com o LibreOffice."""
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

SEGUNDOS_PARA_DESISTIR = 120


class FaltaLibreOffice(RuntimeError):
    def __init__(self) -> None:
        super().__init__("falta o LibreOffice (comando soffice), que faz o PDF e mede a ficha-cola; instale-o e repita o comando")


def converter(docx: Path, pasta: Path) -> Path:
    # perfil próprio: com o perfil do usuário, duas conversões ao mesmo tempo se bloqueiam
    with TemporaryDirectory() as perfil:
        try:
            subprocess.run(
                ["soffice", f"-env:UserInstallation={Path(perfil).as_uri()}", "--headless",
                 "--convert-to", "pdf", "--outdir", str(pasta), str(docx)],
                check=True, capture_output=True, timeout=SEGUNDOS_PARA_DESISTIR)
        except FileNotFoundError as falta:
            raise FaltaLibreOffice from falta
    return pasta / f"{docx.stem}.pdf"
