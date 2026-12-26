"""Evolução anterior (.docx, .txt ou .md): o que o plantão copia dela, por leito.

O leito começa na linha "LEITO 99 ..." ou "02 - NOME" (formato da admissão); as seções, nos títulos de
docs/texto-clinico.md e em "Exame Físico Geral" (admissão), com ou sem "#" na frente. Leito sem exame físico ou sem
plano reconhecido, ou com peso ou altura escritos de outro jeito, vira aviso, para ler na mão.
"""

import re
import unicodedata
from pathlib import Path
from typing import Literal

from docx import Document
from pydantic import BaseModel, Field

from plantao.numeros_e_datas import ler_numero

EXTENSOES_DA_EVOLUCAO = (".docx", ".txt", ".md")

Secao = Literal["exame_fisico", "plano_anterior", "laboratorio_anterior"]
TITULOS: dict[str, Secao] = {
    "exame fisico": "exame_fisico",
    "exame fisico geral": "exame_fisico",
    "plano terapeutico": "plano_anterior",
    "plano terapeutico e condutas": "plano_anterior",
    "laboratorio": "laboratorio_anterior",
}
TAMANHO_MAXIMO_DO_TITULO = 60

CABECALHO_DO_LEITO = re.compile(r"^\s*(?:LEITO\s+(\d{1,3})\b|(\d{2,3})\s+[-–—]\s+[A-ZÀ-Ú])")
# O que pode vir entre o número do leito e o nome: pontuação, rótulo, idade, sexo, unidade, dia de UTI, data e turno.
# O "?" não entra: no lugar do nome quer dizer ilegível, e o que vem depois dele não é o nome.
ANTES_DO_NOME = re.compile(
    r"""(?:
    [^\w?]
  | (?:nome(?:\s+do\s+paciente)?|paciente|idade|sexo|unidade)\s*:
  | \w*\d\w*(?:\s*(?:anos?|meses|m[eê]s|dias?|[amf])\b(?!\.))?
  | (?:uti|anos?|meses|masculino|feminino|plant[aã]o|diurno|noturno)\b
  | d\s?\?
  | [mf]\b(?=\s*(?:[–—,;|·/()]|-\s|$))
)*""",
    re.IGNORECASE | re.VERBOSE,
)
# Onde o nome acaba: travessão, pontuação, iniciais entre parênteses, idade, "D2 UTI" ou data.
FIM_DO_NOME = re.compile(r"\s*[–—]|\s+-|\s*[,;:|·/()]|\s*\b(?:\w*\d|D\?|UTI\b)")

# Linha do bloco de sinais vitais; em evolução antiga o kg vem seguido de "(fonte, data)", que se larga.
PESO_E_ALTURA = re.compile(
    r"(?:^|\|\s*)Peso:\s*(\d+(?:,\d+)?)\s*kg(?:\s*\([^)]*\))?(?:\s*\|\s*Altura:\s*(\d+(?:,\d+)?)\s*cm)?"
)
# Peso escrito de outro jeito ("Peso aprox.: 55kg"): não se adivinha, vira aviso. Peso predito, ideal e perda ou ganho
# "de peso" não são o peso do paciente.
PESO_DE_OUTRO_JEITO = re.compile(
    r"(?<!de )\bpeso\b(?!\s+(?:predito|ideal))[^|\d]{0,20}\d+(?:[.,]\d+)?\s*kg\b", re.IGNORECASE
)
# Altura que PESO_E_ALTURA não leu ("Altura: 1,45 m"). Só a que pode ser de um adulto: "TOT, altura 22 cm" não é.
ALTURA_DE_OUTRO_JEITO = re.compile(r"\baltura\b[^|\d]{0,20}(?:1[.,]\d{1,2}|2[.,][0-2]\d?|[12]\d{2})\b", re.IGNORECASE)
CLEARANCE_CALCULADO = "CLCR (Cockcroft-Gault):"  # é conta do gerador, não resultado de exame


class EvolucaoAnteriorDoLeito(BaseModel):
    nome: str = ""  # vazio quando o cabeçalho não diz
    exame_fisico: list[str] = Field(default_factory=list)
    plano_anterior: list[str] = Field(default_factory=list)
    laboratorio_anterior: list[str] = Field(default_factory=list)
    peso_kg: int | float | None = None
    altura_cm: int | float | None = None


class CodificacaoDesconhecida(ValueError):
    """O texto não está em UTF-8 nem na codificação do Windows."""

    def __init__(self, arquivo: Path) -> None:
        super().__init__(f"{arquivo.name} não está em UTF-8")
        self.arquivo = arquivo


def linhas_do_arquivo(caminho: Path) -> list[str]:
    if caminho.suffix.lower() == ".docx":
        return [paragrafo.text for paragrafo in Document(str(caminho)).paragraphs]
    try:
        return caminho.read_text(encoding="utf-8-sig").splitlines()  # -sig tira o BOM do Bloco de Notas
    except UnicodeDecodeError:  # salvo no Windows como "ANSI"
        try:
            return caminho.read_text(encoding="cp1252").splitlines()
        except UnicodeDecodeError:
            raise CodificacaoDesconhecida(caminho) from None


def ler_evolucao_anterior(linhas: list[str]) -> tuple[dict[str, EvolucaoAnteriorDoLeito], list[str]]:
    """Leitos ("02": evolução) e avisos do que não foi reconhecido. As linhas das seções são cópia literal."""
    leitos: dict[str, EvolucaoAnteriorDoLeito] = {}
    a_copiar: list[tuple[str, str]] = []  # (número do leito, "peso" ou "altura")
    numero = ""
    leito: EvolucaoAnteriorDoLeito | None = None
    secao: Secao | None = None
    for linha in linhas:
        if cabecalho := CABECALHO_DO_LEITO.match(linha):
            numero = (cabecalho[1] or cabecalho[2]).zfill(2)
            leito = leitos[numero] = EvolucaoAnteriorDoLeito(nome=_nome_do_paciente(linha, cabecalho))
            secao = None
        elif leito is None:
            continue
        elif not secao and (medidas := PESO_E_ALTURA.search(linha.strip())):
            _anotar_peso_e_altura(leito, medidas)
            if not medidas[2] and ALTURA_DE_OUTRO_JEITO.search(linha):
                a_copiar.append((numero, "altura"))
        elif not secao and PESO_DE_OUTRO_JEITO.search(linha):
            a_copiar.append((numero, "peso"))
        elif not secao and ALTURA_DE_OUTRO_JEITO.search(linha):
            a_copiar.append((numero, "altura"))
        elif titulo := _titulo(linha):
            secao = TITULOS.get(_sem_acento(titulo))
        elif secao and linha.strip() and not _e_clearance(secao, linha):
            getattr(leito, secao).append(linha.strip())
    return leitos, _avisos(leitos, a_copiar)


def _nome_do_paciente(linha: str, cabecalho: re.Match[str]) -> str:
    fim_do_numero = cabecalho.end(cabecalho.lastindex or 0)
    antes = ANTES_DO_NOME.match(linha, fim_do_numero)
    resto = linha[antes.end() if antes else fim_do_numero :]
    nome = FIM_DO_NOME.split(resto, maxsplit=1)[0].strip()
    return nome if any(letra.isalpha() for letra in nome) else ""


def _anotar_peso_e_altura(leito: EvolucaoAnteriorDoLeito, medidas: re.Match[str]) -> None:
    leito.peso_kg = _medida(medidas[1])
    if medidas[2]:
        leito.altura_cm = _medida(medidas[2])


def _medida(texto: str) -> int | float | None:
    numero = ler_numero(texto)
    if numero is None:
        return None
    return int(numero) if numero == int(numero) else float(numero)


def _titulo(linha: str) -> str | None:
    """Título de seção ("Exame físico:", "#Evolução:"), sem "#" nem ":". O que não está em TITULOS fecha a seção."""
    texto = linha.strip().lstrip("#").strip()
    e_titulo = texto.endswith(":") and len(texto) <= TAMANHO_MAXIMO_DO_TITULO and texto[0].isalpha()
    return texto[:-1] if e_titulo else None


def _e_clearance(secao: Secao, linha: str) -> bool:
    return secao == "laboratorio_anterior" and linha.strip().startswith(CLEARANCE_CALCULADO)


def _sem_acento(texto: str) -> str:
    decomposto = unicodedata.normalize("NFD", texto.strip().lower())
    return "".join(letra for letra in decomposto if unicodedata.category(letra) != "Mn")


def _avisos(leitos: dict[str, EvolucaoAnteriorDoLeito], a_copiar: list[tuple[str, str]]) -> list[str]:
    if not leitos:
        return ["nenhum leito reconhecido na evolução anterior (cabeçalho 'LEITO XX' ou 'XX - NOME')"]
    avisos = []
    for numero, leito in leitos.items():
        if not leito.exame_fisico:
            avisos.append(f"L{numero}: exame físico da evolução anterior não reconhecido — copiar na mão")
        if not leito.plano_anterior:
            avisos.append(f"L{numero}: plano da evolução anterior não reconhecido — o alerta de suspensos não roda")
        avisos += [
            f"leito {numero}: linha de {medida} não reconhecida: copiar na mão"
            for medida in ("peso", "altura")
            if (numero, medida) in a_copiar
        ]
    return avisos
