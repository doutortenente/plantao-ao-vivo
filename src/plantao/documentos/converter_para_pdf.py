"""Word para PDF com o LibreOffice."""

import os
import shutil
import signal
import subprocess
import tempfile
from pathlib import Path


class ConversaoFalhou(RuntimeError):
    """O LibreOffice não existe, passou do limite de tempo ou deixou de gerar algum PDF."""


def converter_para_pdf(arquivos: list[Path], pasta: Path, limite_s: int = 180) -> list[Path]:
    """Converte todos num processo só e devolve os PDFs, em `pasta`, na ordem dos arquivos.

    O perfil temporário deixa duas conversões rodarem ao mesmo tempo. Os PDFs nascem numa pasta à parte: um PDF antigo
    em `pasta` nunca passa por novo.
    """
    if not arquivos:
        return []
    nomes = [f"{arquivo.stem}.pdf" for arquivo in arquivos]
    if len(set(nomes)) < len(nomes):
        raise ConversaoFalhou("dois arquivos dariam PDF com o mesmo nome: " + ", ".join(map(str, arquivos)))
    with tempfile.TemporaryDirectory(prefix="plantao-pdf-", ignore_cleanup_errors=True) as temporaria:
        perfil, saida = Path(temporaria, "perfil"), Path(temporaria, "saida")
        comando = [_libreoffice(), f"-env:UserInstallation={perfil.as_uri()}", "--headless", "--convert-to", "pdf"]
        comando += ["--outdir", str(saida), *(str(arquivo.resolve()) for arquivo in arquivos)]
        relato = _rodar(comando, limite_s)
        faltam = [arquivo.name for arquivo, nome in zip(arquivos, nomes, strict=True) if not (saida / nome).is_file()]
        if faltam:
            raise ConversaoFalhou(f"o LibreOffice não gerou o PDF de {', '.join(faltam)}: {relato or 'sem mensagem'}")
        pasta.mkdir(parents=True, exist_ok=True)
        return [Path(shutil.move(saida / nome, pasta / nome)) for nome in nomes]


def _libreoffice() -> str:
    programa = shutil.which("soffice") or shutil.which("libreoffice")
    if not programa:
        raise ConversaoFalhou("LibreOffice não encontrado (soffice): instale o libreoffice-writer")
    return programa


def _rodar(comando: list[str], limite_s: int) -> str:
    """Roda até o fim e devolve o que saiu na tela; no limite de tempo, para também os filhos do soffice."""
    with subprocess.Popen(
        comando, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace", start_new_session=True
    ) as processo:
        try:
            relato, _ = processo.communicate(timeout=limite_s)
        except BaseException as interrupcao:
            os.killpg(processo.pid, signal.SIGKILL)
            if isinstance(interrupcao, subprocess.TimeoutExpired):
                raise ConversaoFalhou(f"o LibreOffice passou de {limite_s} s e foi parado") from None
            raise
    return relato.strip()
