"""Nome dos arquivos da entrega."""

from plantao.contrato_do_plantao import Meta
from plantao.numeros_e_datas import ler_data


def nome_do_arquivo(meta: Meta, classe: str, extensao: str) -> str:
    """DD-MM-AA-utiN-<classe>-<turno>.<extensao>, ex.: 11-10-26-uti2-ficha-cola-diurno.docx"""
    data = ler_data(meta.data)
    dia = data.strftime("%d-%m-%y") if data else meta.data.strip().replace("/", "-")  # "31/02/2026" só vira aviso
    unidade = "".join(meta.unidade.split()).lower()
    turno = "-".join(meta.turno.lower().split())
    return "-".join(parte for parte in (dia, unidade, classe, turno) if parte) + f".{extensao}"
