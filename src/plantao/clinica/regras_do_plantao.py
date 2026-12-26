"""Regras que cruzam campos do plantão: o que barra a geração (erro) e o que vai para o Conferir (aviso).

- conferir_regras_do_plantao(plantao): recebe o Plantao, cru ou preparado; devolve os Achado, leito a leito.
- validar_plantao(dados): recebe o dict do JSON; devolve (erros, avisos) prontos para imprimir ("leito 04: ..."), com
  os do contrato e os da contagem dos dias. Fora do contrato, só saem os erros do contrato: as regras supõem os tipos
  certos.

Tipo, campo obrigatório e faixa de número são do contrato (contrato_do_plantao.py).
"""

import re
from collections import Counter
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from typing import Any, Literal

from plantao.clinica.balanco_hidrico import classificar_item
from plantao.clinica.bombas_de_infusao import GRUPOS, TABELA, DrogaEmBomba, achar, drogas_mencionadas
from plantao.clinica.calcular_leito import preparar_plantao
from plantao.clinica.celulas_da_folha import celulas_da_serie, ler_ml
from plantao.clinica.linhas_do_laboratorio import itens_da_gaso, limpar_linha, resto_do_gasometro
from plantao.clinica.protetores_gastricos import IBP_OU_ANTI_H2
from plantao.clinica.rotulos_da_prescricao import (
    ACM,
    ESCRITO_ACM,
    PROFILAXIA,
    ROTULOS_FORA_DOS_SISTEMAS,
    rotulo_padrao,
)
from plantao.contrato_do_plantao import Ficha, InfusaoContinua, ItemDeBalanco, Leito, Plantao, erros_do_contrato
from plantao.numeros_e_datas import escrever_numero, ler_numero

PENDENCIAS_DA_FICHA = range(3, 8)
MAXIMO_DE_ALERTAS = 3

CAMPOS_FORA_DO_BLOCO = {"avisos", "alertas"}  # rodapé e chat: aqui "(revisar)" não faz mal
CAMPOS_SEM_INTERROGACAO = (
    "alergia", "hd", "dispositivos", "dia_uti", "laboratorio", "terapias", "exame_fisico", "evolucao", "impressao",
    "conduta", "ficha", "sup_o2", "dieta", "outros_balanco", "evacuacao",
)  # fmt: skip
CAMPOS_SEM_BARRA = ("dieta", "sup_o2", "outros_balanco")  # texto livre não vira célula da grade da ficha

INTERROGACAO = re.compile(r"(?<![\w])\?(?![\w])|\d\?|\?\d|\bD\?")  # sozinha, colada a número, ou "D?"
SETA_OU_IGUAL = re.compile(r"[↑↓→]|(?<![<>=!])=(?![=>])")
ITEM_DO_PLANO = re.compile(r"\d+\.")
LINHA_DA_GASO = re.compile(r"\s*gaso(metria)?\b", re.I)
GASO_COM_A_COLETA = re.compile(  # o ilegível vai com "?": "(05/12 ?)", "(?/12 00:34)" ou só "(?)"
    r"\s*gaso(metria)?\b[^:(]*\("
    r"(?=[^)]*(?:[\d?]{1,2}/[\d?]{1,2}|(?<![\d:/])\?(?![\d:/])))"  # data
    r"(?=[^)]*(?:[\d?]{1,2}:[\d?]{2}|(?<![\d:/])\?(?![\d:/])))"  # hora
    r"[^)]*\)\s*:",
    re.I,
)

DIETA_PELA_SONDA = re.compile(r"\b(SNE|SNG|SOG|GTT|GTM|TNE|enteral|sonda)\b", re.I)
AGUA = re.compile(r"\b[áa]gua\b", re.I)
TEV_OU_LAMG = re.compile(
    r"enoxa|\bhbpm\b|clexane|heparina|\bhnf\b|fondaparinux|arixtra|dalteparina|fragmin|compress[ãa]o pneum|"
    r"\bcpi\b|meia|pantopra|omepra|lansopra|sucralfato|\bibp\b|"
    r"\btev\b|\blamg\b",
    re.I,
)
SO_SE_PRECISAR = re.compile(r"\bACM\b|\bSOS\b|sem uso|se necess|a crit[ée]rio", re.I)  # a bomba não está rodando

NUMERO = re.compile(r"\d+(?:[.,]\d+)*")
HORA_OU_DATA_DA_COLETA = re.compile(r"\(\s*\d{1,2}\s*h\s*\)|\(\d{1,2}/\d{1,2}[^)]*\)")  # "(13 h)", "(26/11)"
GENERICO_ENTRE_PARENTESES = re.compile(r"\(([A-Za-zÀ-ú][A-Za-zÀ-ú +-]+)\)")
NOME_DA_DROGA = re.compile(r"\s*\**([A-Za-zÀ-ú][A-Za-zÀ-ú-]+)")


@dataclass(frozen=True)
class Achado:
    nivel: Literal["erro", "aviso"]
    leito: str | None
    texto: str

    def __str__(self) -> str:
        return f"leito {self.leito}: {self.texto}" if self.leito else self.texto


def validar_plantao(dados: dict[str, Any]) -> tuple[list[str], list[str]]:
    if erros := erros_do_contrato(dados):
        return erros, []
    plantao, avisos_dos_dias = preparar_plantao(Plantao.model_validate(dados))
    achados = conferir_regras_do_plantao(plantao)
    return (
        [str(achado) for achado in achados if achado.nivel == "erro"],
        [str(Achado("aviso", aviso.leito, aviso.texto)) for aviso in avisos_dos_dias]
        + [str(achado) for achado in achados if achado.nivel == "aviso"],
    )


def conferir_regras_do_plantao(plantao: Plantao) -> list[Achado]:
    preparado, _ = preparar_plantao(plantao)  # sem isso, o dia de UTI que sai da admissão pareceria faltar
    achados = []
    vistos = set()
    for leito in preparado.leitos:
        if leito.leito in vistos:
            achados.append(Achado("erro", leito.leito, "leito repetido no JSON"))
        vistos.add(leito.leito)
        achados += [Achado("erro", leito.leito, texto) for texto in _erros_do_leito(leito)]
        achados += [Achado("aviso", leito.leito, texto) for texto in _avisos_do_leito(leito)]
    return achados


def _erros_do_leito(leito: Leito) -> Iterator[str]:
    if not leito.dia_uti:
        yield "falta `dia_uti`"
    if _diverge(leito.alergia, leito.ficha.alergia):
        yield _texto_da_divergencia("alergia", leito.alergia, leito.ficha.alergia)
    yield from _erros_das_bombas(leito)
    yield from _bomba_repetida_a_mao(leito)
    yield from _balanco_fora_do_dicionario(leito)
    yield from _revisar_no_bloco(leito)
    yield from _gaso_sem_a_coleta(leito.laboratorio)
    yield from _gaso_com_o_resto_do_gasometro(leito.laboratorio)


def _avisos_do_leito(leito: Leito) -> Iterator[str]:
    if _diverge(leito.hd, leito.ficha.hd):
        yield _texto_da_divergencia("hd", leito.hd, leito.ficha.hd)
    if _diverge(leito.dispositivos, leito.ficha.disp):
        yield _texto_da_divergencia("dispositivos", leito.dispositivos, leito.ficha.disp)
    yield from _lab_da_ficha_sem_origem(leito)
    yield from _atb_diferente_na_ficha(leito)
    if leito.peso_kg == "?":
        yield '`peso_kg` ilegível ("?"): nada por kg foi calculado'
    yield from _volume_negativo(leito.ganhos + leito.perdas)
    yield from _item_de_balanco_repetido(leito.ganhos + leito.perdas)
    yield from _bomba_em_duplicidade(leito.infusoes_continuas)
    yield from _bomba_so_escrita_a_mao(leito)
    yield from _interrogacoes(leito)
    yield from _barras_no_texto_livre(leito)
    yield from _sonda_sem_agua(leito.ficha)
    yield from _item_no_bloco_errado(leito.ficha)
    yield from _rotulo_de_sistema_na_coluna_3(leito.ficha)
    yield from _setas_na_impressao(leito.impressao)
    yield from _plano_incompleto(leito)
    yield from _quantidades_fora_do_combinado(leito)


# ── o mesmo dado no leito e na ficha ─────────────────────────────────────────


def _diverge(no_leito: str | None, na_ficha: str | None) -> bool:
    return bool(no_leito and na_ficha) and _para_comparar(no_leito) != _para_comparar(na_ficha)


def _para_comparar(texto: str | None) -> str:
    return re.sub(r"[\s·,;|]+", " ", (texto or "").replace("**", "")).strip().lower()


def _texto_da_divergencia(campo: str, no_leito: str | None, na_ficha: str | None) -> str:
    return f'{campo} diverge: leito "{no_leito}" × ficha "{na_ficha}" (a ficha imprime o da ficha)'


def _lab_da_ficha_sem_origem(leito: Leito) -> Iterator[str]:
    """A ficha tem a série de 72 h e a evolução só anterior => atual: confere o valor atual de cada série."""
    no_leito = " ".join(leito.laboratorio)
    if not no_leito:
        return
    conhecidos = {valor for numero in NUMERO.findall(no_leito) for valor in _valores_equivalentes(numero)}
    faltam = [
        numero
        for linha in leito.ficha.lab
        for numero in _numeros_atuais(linha)
        if not _valores_equivalentes(numero) & conhecidos
    ]
    if faltam:
        yield f"lab da ficha com número que não está em `laboratorio`: {', '.join(dict.fromkeys(faltam))}"


def _numeros_atuais(linha: str) -> list[str]:
    """ "Hb 9,8 => 10,6 | Plaq 143 => 133 mil" dá 10,6 e 133; trecho sem série dá todos os números."""
    numeros = []
    for trecho in re.split(r"[|·]", linha.replace("**", "")):
        _, seta, atual = HORA_OU_DATA_DA_COLETA.sub(" ", trecho).rpartition("=>")  # sem seta, é o trecho inteiro
        numeros += NUMERO.findall(atual)[: 1 if seta else None]
    return numeros


def _valores_equivalentes(numero: str) -> set[float]:
    """O número e as outras escritas dele: 141.000 = 141 mil; pH 7,319 = 7,32, como a série de 72 h arredonda."""
    lido = ler_numero(numero, ponto_e_milhar=True)
    if lido is None:
        return set()
    valor = float(lido)
    if valor >= 1000:
        return {round(valor, 3), round(valor / 1000, 3)}
    return {round(valor, 3), round(valor, 2), round(valor * 1000, 3)}


def _atb_diferente_na_ficha(leito: Leito) -> Iterator[str]:
    na_ficha = _nomes_de_atb(item for rotulo, item in _itens_da_ficha(leito.ficha) if rotulo == "ATB")
    nas_terapias = _nomes_de_atb(linha for linha in leito.terapias if linha.strip().upper().startswith("ATB"))
    if not na_ficha or not nas_terapias:
        return
    so_na_ficha, so_nas_terapias = na_ficha - nas_terapias, nas_terapias - na_ficha
    if not na_ficha & nas_terapias:
        yield f"ATB da ficha ({_em_ordem(na_ficha)}) não bate com as terapias ({_em_ordem(nas_terapias)})"
    elif so_na_ficha and so_nas_terapias:  # sobra de um lado só é o genérico ou a marca do que já bateu
        yield f"ATB diferente entre ficha ({_em_ordem(so_na_ficha)}) e terapias ({_em_ordem(so_nas_terapias)})"


def _nomes_de_atb(textos: Iterable[str]) -> set[str]:
    """Marca e genérico (entre parênteses) de cada ATB, em minúsculas."""
    nomes = set()
    for texto in textos:
        for genericos in GENERICO_ENTRE_PARENTESES.findall(texto):
            nomes |= {nome.strip().lower() for nome in genericos.split("+") if nome.strip()}
        for parte in re.split(r"[;·]|\s\+\s", re.sub(r"\([^)]*\)", " ", texto)):
            if droga := NOME_DA_DROGA.match(parte.replace("ATB:", "")):
                nomes.add(droga[1].lower())
    return nomes


def _em_ordem(nomes: Iterable[str]) -> str:
    return ", ".join(sorted(nomes))


# ── balanço e bombas ─────────────────────────────────────────────────────────


def _balanco_fora_do_dicionario(leito: Leito) -> Iterator[str]:
    for item in leito.ganhos + leito.perdas:
        if classificar_item(item.nome) is None:
            yield (
                f'item de balanço "{item.nome}" fora do dicionário do balanço: ficaria fora da conta e o BH sairia '
                'errado. Use um nome conhecido (ex.: "soro EV", "diurese SVD") ou acrescente o termo ao dicionário '
                "(clinica/balanco_hidrico.py)."
            )


def _volume_negativo(itens: Iterable[ItemDeBalanco]) -> Iterator[str]:
    for item in itens:
        celulas = [item.ml] if item.serie is None else celulas_da_serie(item.serie)
        if any((ler_ml(celula) or 0) < 0 for celula in celulas):
            yield f"{item.nome} com volume negativo: conferir"


def _item_de_balanco_repetido(itens: Iterable[ItemDeBalanco]) -> Iterator[str]:
    nomes: dict[str, list[str]] = {}
    for item in itens:
        nomes.setdefault(_para_comparar(item.nome), []).append(item.nome)
    for iguais in nomes.values():
        if len(iguais) > 1:
            yield f"{iguais[0]} aparece {len(iguais)} vezes no balanço: conferir"


def _erros_das_bombas(leito: Leito) -> Iterator[str]:
    for infusao in leito.infusoes_continuas:
        onde = f"`infusoes_continuas` ({infusao.droga})"
        droga = achar(infusao.droga)
        if droga is None:
            tabela = _em_ordem(droga.identificador for droga in TABELA)
            yield (
                f"{onde}: droga fora da tabela das calculadoras ({tabela}): deixe-a na linha manual da ficha e no texto"
            )
            continue
        das_ampolas = infusao.ampolas * (infusao.ml_por_ampola or droga.ml_por_ampola)
        if infusao.volume_final_ml and infusao.volume_final_ml < das_ampolas:  # 0 = droga pura
            yield (
                f"{onde}: `volume_final_ml` ({escrever_numero(infusao.volume_final_ml)} ml) menor que o das ampolas "
                f"({escrever_numero(das_ampolas)} ml)"
            )


def _bomba_em_duplicidade(infusoes: Iterable[InfusaoContinua]) -> Iterator[str]:
    vezes: Counter[str] = Counter()
    for infusao in infusoes:
        droga = achar(infusao.droga)
        if droga is None:
            continue
        if vezes[droga.nome]:
            yield (
                f"`infusoes_continuas` ({infusao.droga}): {droga.nome} duas vezes em `infusoes_continuas` "
                "(troca de diluição?): conferir"
            )
        vezes[droga.nome] += 1


def _bomba_repetida_a_mao(leito: Leito) -> Iterator[str]:
    calculadas = _drogas_calculadas(leito)
    for grupo, item, droga in _bombas_escritas_a_mao(leito.ficha):
        if droga in calculadas:
            yield (
                f"`ficha.infusoes` linha {grupo} repete {droga.nome} de `infusoes_continuas` (o motor já escreve a "
                f'droga, com a dose, nessa linha): tire o item manual "{item[:50]}"'
            )
    for linha in leito.outros_balanco:
        for droga in drogas_mencionadas(linha):
            if droga in calculadas:
                yield (
                    f"`outros_balanco` repete {droga.nome}, que já sai calculada de `infusoes_continuas`: tire a "
                    f'linha manual "{linha[:50]}"'
                )


def _bomba_so_escrita_a_mao(leito: Leito) -> Iterator[str]:
    calculadas = _drogas_calculadas(leito)
    for grupo, _, droga in _bombas_escritas_a_mao(leito.ficha):
        if droga not in calculadas:
            yield (
                f"{droga.nome} escrita à mão na linha {grupo} da ficha: em `infusoes_continuas` o motor calcula "
                "concentração e dose"
            )


def _drogas_calculadas(leito: Leito) -> set[DrogaEmBomba]:
    return {droga for infusao in leito.infusoes_continuas if (droga := achar(infusao.droga))}


def _bombas_escritas_a_mao(ficha: Ficha) -> Iterator[tuple[str, str, DrogaEmBomba]]:
    """(linha, item, droga) do que corre em DVA, SEDAÇÃO e BNM; o item "se necessário" ou ACM não conta."""
    for rotulo, item in _itens(ficha.infusoes):
        if rotulo in GRUPOS and not SO_SE_PRECISAR.search(item):
            for droga in drogas_mencionadas(item):
                yield rotulo, item, droga


# ── texto ────────────────────────────────────────────────────────────────────


def _textos(valor: object) -> Iterator[str]:
    if isinstance(valor, str):
        yield valor
    elif isinstance(valor, dict | list | tuple):
        for parte in valor.values() if isinstance(valor, dict) else valor:
            yield from _textos(parte)


def _revisar_no_bloco(leito: Leito) -> Iterator[str]:
    for campo, valor in leito.model_dump(exclude=CAMPOS_FORA_DO_BLOCO).items():
        for texto in _textos(valor):
            if "(revisar)" in texto.lower():
                yield f'"(revisar)" em `{campo}`: dúvida vai para o Conferir, nunca para o bloco'


def _gaso_sem_a_coleta(laboratorio: Iterable[str]) -> Iterator[str]:
    for linha in laboratorio:
        if LINHA_DA_GASO.match(linha) and not GASO_COM_A_COLETA.match(linha):
            yield (
                'linha Gaso sem a data e a hora da coleta no rótulo: escreva "Gaso (dd/mm hh:mm): …" com a do laudo; '
                f'sem hora no laudo, "Gaso (?): …": {linha[:60]}'
            )


def _gaso_com_o_resto_do_gasometro(laboratorio: Iterable[str]) -> Iterator[str]:
    """Olha a linha já limpa, como a evolução imprime: o que a limpeza tira não é erro."""
    for linha in map(limpar_linha, laboratorio):
        if not LINHA_DA_GASO.match(linha):
            continue
        resto = ", ".join(resto_do_gasometro(linha))
        if not itens_da_gaso(linha):
            yield (
                "linha Gaso sem nenhum dos 7 itens (pH, pCO2, pO2, HCO3, BE, SatO2 e lactato): tire "
                f"{f'{resto} e ponha os itens do laudo, ou tire a linha' if resto else 'a linha'}: {linha[:60]}"
            )
        elif resto:
            yield (
                "linha Gaso com item do gasômetro que não entra em lugar nenhum: tire "
                f"{resto} da linha (da gaso só pH, pCO2, pO2, HCO3, BE, SatO2 e lactato): {linha[:60]}"
            )


def _interrogacoes(leito: Leito) -> Iterator[str]:
    campos = leito.model_dump(include=set(CAMPOS_SEM_INTERROGACAO))
    for campo in CAMPOS_SEM_INTERROGACAO:
        for texto in _textos(campos[campo]):
            if INTERROGACAO.search(texto):
                yield f'"?" em `{campo}`: {texto[:70]}'


def _barras_no_texto_livre(leito: Leito) -> Iterator[str]:
    for campo in CAMPOS_SEM_BARRA:
        primeiro = next((texto for texto in _textos(getattr(leito, campo)) if " | " in texto), None)
        if primeiro is not None:
            yield (
                f'`{campo}` com " | ": o texto sai só na evolução, não na grade da ficha (para sair na ficha, '
                f"`ficha.infusoes`): {primeiro[:70]}"
            )


# ── prescrição da ficha ──────────────────────────────────────────────────────


def _itens(linhas: Iterable[tuple[str, list[str]]]) -> Iterator[tuple[str, str]]:
    """(RÓTULO, item) de cada item da prescrição."""
    for rotulo, itens in linhas:
        for item in itens:
            yield rotulo_padrao(rotulo), item


def _itens_da_ficha(ficha: Ficha) -> Iterator[tuple[str, str]]:
    yield from _itens(ficha.infusoes + ficha.sistemas)


def _sonda_sem_agua(ficha: Ficha) -> Iterator[str]:
    dieta = [item for rotulo, item in _itens(ficha.infusoes) if rotulo == "DIETA"]
    if any(map(DIETA_PELA_SONDA.search, dieta)) and not any(map(AGUA.search, dieta)):
        yield (
            "DIETA em TNE sem a água pela sonda na ficha (pôr volume e frequência da prescrição; sem água prescrita, "
            'escrever "sem água prescrita")'
        )


def _item_no_bloco_errado(ficha: Ficha) -> Iterator[str]:
    for escrito, itens in ficha.infusoes + ficha.sistemas:
        rotulo = rotulo_padrao(escrito)
        for item in itens:
            if ESCRITO_ACM.search(item) and rotulo != ACM:
                yield f'"{item[:50]}" é ACM (a princípio suspenso): vai no bloco ACM, não em {escrito}'
            if rotulo == PROFILAXIA and not (TEV_OU_LAMG.search(item) or IBP_OU_ANTI_H2.search(item)):
                yield f'PROFILAXIA só tem TEV e LAMG; "{item[:50]}" vai em outro sistema'


def _rotulo_de_sistema_na_coluna_3(ficha: Ficha) -> Iterator[str]:
    for escrito in ficha.lado_direito or []:
        rotulo = rotulo_padrao(escrito)
        if rotulo not in ROTULOS_FORA_DOS_SISTEMAS:
            yield (
                f"`ficha.lado_direito` com {rotulo}: o combinado na coluna 3 é SN, ACM e SUSPENSOS; os itens desse "
                f"rótulo saem lá, com o título {rotulo}"
            )


# ── impressão, plano, pendências e alertas ───────────────────────────────────


def _setas_na_impressao(impressao: Iterable[str]) -> Iterator[str]:
    for linha in impressao:
        if SETA_OU_IGUAL.search(linha):
            yield f'seta ou "=" na Impressão (escrever a tendência em palavras): {linha[:70]}'


def _plano_incompleto(leito: Leito) -> Iterator[str]:
    if not leito.conduta:
        return
    if not any("profilax" in linha.lower() for linha in leito.conduta):
        yield "plano sem a linha de Profilaxias (TEV, LAMG, cabeceira)"
    problemas = sum(bool(linha.strip()) for linha in leito.impressao)
    itens_do_plano = sum(bool(ITEM_DO_PLANO.match(linha.strip())) for linha in leito.conduta)
    if itens_do_plano < problemas:
        yield f"{problemas} problema(s) na Impressão e só {itens_do_plano} item(ns) no plano"


def _quantidades_fora_do_combinado(leito: Leito) -> Iterator[str]:
    if len(leito.ficha.vigiar) not in PENDENCIAS_DA_FICHA:
        yield f"{len(leito.ficha.vigiar)} pendência(s) na ficha (o combinado é de 3 a 7)"
    if len(leito.alertas) > MAXIMO_DE_ALERTAS:
        yield f"{len(leito.alertas)} alertas (até 3, frases curtas)"
