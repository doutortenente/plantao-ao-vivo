"""Converte Word em PDF com o LibreOffice."""
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

SEGUNDOS_PARA_DESISTIR = 120


def converter(docx: Path, pasta: Path) -> Path:
    # perfil próprio: com o perfil do usuário, duas conversões ao mesmo tempo se bloqueiam
    with TemporaryDirectory() as perfil:
        subprocess.run(
            ["soffice", f"-env:UserInstallation={Path(perfil).as_uri()}", "--headless",
             "--convert-to", "pdf", "--outdir", str(pasta), str(docx)],
            check=True, capture_output=True, timeout=SEGUNDOS_PARA_DESISTIR)
    return pasta / f"{docx.stem}.pdf"
