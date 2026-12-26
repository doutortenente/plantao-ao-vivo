"""Cruzamentos de segurança da prescrição: cada achado vira um aviso "ALERTA: …", e o texto não muda.

1. Alergia contra prescrição, pela classe da droga; penicilina tem reação cruzada com cefalosporina e carbapenêmico.
2. Sem profilaxia de TEV nem anticoagulação, e o plano não diz por quê.
3. Duplicidade: dois IBP, dois anticoagulantes, ou a mesma droga em dois itens da ficha.
4. Droga que o plano anterior mandou suspender e continua prescrita.

Item suspenso não conta como prescrito. Item ACM ("a critério médico") é a princípio suspenso: só conta para alergia,
porque pode ser dado. Droga fora de DROGAS não é checada.
"""

import re
from collections import Counter
from collections.abc import Iterable, Iterator
from typing import NamedTuple

from plantao.clinica.bombas_de_infusao import achar
from plantao.clinica.protetores_gastricos import ANTI_H2, IBP
from plantao.clinica.rotulos_da_prescricao import ACM, ESCRITO_ACM, SUSPENSOS, rotulo_padrao
from plantao.contrato_do_plantao import Leito
from plantao.texto_sem_acento import sem_acento

# ── vocabulário ──────────────────────────────────────────────────────────────

# genérico: (classe, marcas, abreviações e grafias)
DROGAS: dict[str, tuple[str, list[str]]] = {
    "dipirona": ("dipirona", ["novalgina", "metamizol", "anador", "lisador", "buscopan composto"]),
    "paracetamol": ("paracetamol", ["tylenol", "acetaminofeno"]),
    # penicilinas
    "penicilina": ("penicilina", ["benzetacil", "penicilina cristalina", "benzilpenicilina", "penicilina g", "pnc"]),
    "amoxicilina": ("penicilina", ["clavulin", "amoxil", "amox/clav", "amoxi/clav", "amoxicilina-clavulanato"]),
    "ampicilina": ("penicilina", ["unasyn", "ampi-sulbactam", "ampi/sulbactam", "ampicilina-sulbactam"]),
    "oxacilina": ("penicilina", []),
    "piperacilina": (
        "penicilina",
        ["tazocin", "piperacilina-tazobactam", "pip-tazo", "pip/tazo", "piptazo", "pipetazo"],
    ),
    # cefalosporinas
    "cefalotina": ("cefalosporina", ["keflin"]),
    "cefazolina": ("cefalosporina", ["kefazol"]),
    "cefalexina": ("cefalosporina", ["keflex"]),
    "cefuroxima": ("cefalosporina", ["zinacef"]),
    "ceftriaxona": ("cefalosporina", ["rocefin", "triaxin", "ceftriaxone"]),
    "cefotaxima": ("cefalosporina", ["claforan"]),
    "ceftazidima": ("cefalosporina", ["fortaz"]),
    "cefepima": ("cefalosporina", ["maxcef", "cefepime"]),
    "ceftarolina": ("cefalosporina", ["zinforo"]),
    "ceftazidima-avibactam": ("cefalosporina", ["torgena"]),
    # carbapenêmicos
    "meropenem": ("carbapenemico", ["meronem", "mero"]),
    "imipenem": ("carbapenemico", ["tienam"]),
    "ertapenem": ("carbapenemico", ["invanz"]),
    # outros ATB
    "sulfametoxazol": (
        "sulfonamida",
        ["bactrim", "trimetoprima", "smx-tmp", "smx/tmp", "smx+tmp", "smz-tmp", "smt-tmp"],
    ),
    "ciprofloxacino": ("quinolona", ["cipro"]),
    "levofloxacino": ("quinolona", ["levaquin", "tavanic"]),
    "moxifloxacino": ("quinolona", ["avalox"]),
    "azitromicina": ("macrolideo", ["zitromax"]),
    "claritromicina": ("macrolideo", ["klaricid"]),
    "vancomicina": ("glicopeptideo", ["vancocina"]),
    "metronidazol": ("nitroimidazol", ["flagyl"]),
    "clindamicina": ("lincosamida", ["dalacin"]),
    "teicoplanina": ("glicopeptideo", ["targocid"]),
    "gentamicina": ("aminoglicosideo", []),
    "amicacina": ("aminoglicosideo", []),
    "polimixina": ("polimixina", ["polimixina b"]),
    "linezolida": ("oxazolidinona", ["zyvox"]),
    # AINEs
    "cetoprofeno": ("aine", ["profenid"]),
    "ibuprofeno": ("aine", ["alivium"]),
    "diclofenaco": ("aine", ["voltaren", "cataflam"]),
    "tenoxicam": ("aine", ["tilatil"]),
    "cetorolaco": ("aine", ["toragesic", "ketorolaco"]),
    "parecoxibe": ("aine", ["bextra"]),
    "nimesulida": ("aine", []),
    "acido acetilsalicilico": ("aine", ["aas", "aspirina"]),
    # opioides
    "morfina": ("opioide", ["dimorf"]),
    "fentanil": ("opioide", ["fentanila", "fentanest"]),
    "tramadol": ("opioide", ["tramal"]),
    "metadona": ("opioide", ["mytedom"]),
    "oxicodona": ("opioide", ["oxycontin"]),
    "codeina": ("opioide", []),
    "meperidina": ("opioide", ["dolantina"]),
    "nalbufina": ("opioide", ["nubain"]),
    "remifentanil": ("opioide", ["ultiva"]),
    "sufentanil": ("opioide", ["sufenta"]),
    # protetores gástricos e anticoagulantes (duplicidade e TEV)
    **{generico: ("ibp", marcas) for generico, marcas in IBP.items()},
    **{generico: ("anti-h2", marcas) for generico, marcas in ANTI_H2.items()},
    "enoxaparina": ("anticoagulante", ["clexane", "enoxa", "hbpm"]),
    "heparina": ("anticoagulante", ["hnf", "liquemine"]),
    "fondaparinux": ("anticoagulante", ["arixtra"]),
    "dalteparina": ("anticoagulante", ["fragmin"]),
    "rivaroxabana": ("anticoagulante", ["xarelto"]),
    "apixabana": ("anticoagulante", ["eliquis"]),
    "dabigatrana": ("anticoagulante", ["pradaxa"]),
    "varfarina": ("anticoagulante", ["marevan"]),
}

# como a alergia vem escrita (sem acento, minúscula) e as classes que ela cobre
CLASSES_DA_ALERGIA_ESCRITA = (
    (re.compile(r"dipirona|novalgina|metamizol"), {"dipirona"}),
    (re.compile(r"penicilin"), {"penicilina"}),
    (re.compile(r"beta[\s-]*lactam"), {"penicilina", "cefalosporina", "carbapenemico"}),
    (re.compile(r"cefalospor"), {"cefalosporina"}),
    (re.compile(r"carbapen"), {"carbapenemico"}),
    (re.compile(r"\bsulfas?\b|sulfonamid"), {"sulfonamida"}),  # "sulfato" (ferroso, de magnésio) não é sulfa
    (re.compile(r"\baines?\b|\bainhs?\b|anti[\s-]*inflamat"), {"aine"}),
    (re.compile(r"quinolon"), {"quinolona"}),
    (re.compile(r"opioide|opiaceo"), {"opioide"}),
    (re.compile(r"macrolid"), {"macrolideo"}),
    (re.compile(r"aminoglicos"), {"aminoglicosideo"}),
)
REACAO_CRUZADA = {"penicilina": {"cefalosporina", "carbapenemico"}}
CLASSES_SEM_DUPLICIDADE = {"ibp": "IBP", "anticoagulante": "anticoagulante"}

# ── padrões de texto (sempre sem acento e em minúscula) ───────────

# "Nega outras", "Não há alergias", "Sem alergias conhecidas"; "Não tolera X" é alergia
ALERGIA_NEGADA = re.compile(
    r"^\s*(nega\b|nenhum|nkda|desconhec|nao\s+(ha|tem|possui|refere|sabe|conhec|informad)|"
    r"sem\s+(alergi|historico|antecedente|registro|relato|outras?)\b|sem\s*$)"
)
SEPARADOR_DE_ALERGIAS = re.compile(r"[;,/.()]|\s[-–—]\s|\s+e\s+")

PROFILAXIA_MECANICA = re.compile(r"compressao pneumatica|\bcpi\b|meias? (elasticas?|de compressao)")
MOTIVO_SEM_PROFILAXIA = re.compile(
    r"(?<!sem )contra-?indica|plaquetopeni|sangramento ativo|sangrando|"
    r"anticoagula\w* plena|nao indicad|deambulando|baixo risco|risco baixo|suspens"
)
SELO_DE_CATETER = re.compile(r"selo|lock|cateter|heparinizad|flush|permeabil")

# ordem de suspender; "suspensão oral" e "Bactrim suspensão 20 ml" são forma farmacêutica
SUSPENSAO = re.compile(r"\bsuspens[oa]s?\b|\bsuspend\w*|\bsuspensao\s+d[oae]s?\b")
COMECA_SUSPENSO = re.compile(r"^\W*suspens[oa]")
LISTA_DE_SUSPENSOS = re.compile(r"^[\W\d]*suspens\w*\s*:")  # "- Suspensos: azitromicina, claritromicina"
PARTICIPIO_SUSPENSO = re.compile(r"suspens[oa]s\b")
# colado antes do verbo: "não suspender", "avaliar suspensão"
NAO_MANDA_SUSPENDER = re.compile(
    r"\b(nao|avaliar|avalio|considerar|considero|programar|programo|discutir|possivel)\s+(?:\w+\s+)?(?:a\s+|de\s+)?$"
)
CONDICAO_NO_COMECO = re.compile(r"^[\W\d]*(se|caso)\b")  # "Se sangrar, suspender"
CONDICAO_DEPOIS = re.compile(r"\b(se|caso)\b|\bantes d[aoe]s?\b")  # "suspender 12 h antes da traqueostomia"
CONDICAO_DO_ITEM = re.compile(r"\b(se|sn|s/n|caso|quando|refratari\w*|apos|em vez|no lugar|falha)\b")
SEPARADOR_DE_ORACOES = re.compile(r"[;,.·]|\s+e\s+|\s+mas\s+")  # " · " separa itens na ficha
# o que pode sobrar na oração que só continua uma lista de drogas: dose, via, dia, horário
DOSE_VIA_E_LIGACAO = re.compile(
    r"\([^)]*\)|\d+[.,]?\d*|\b(mg|g|mcg|ui|ml|ev|vo|sc|im|sne|sng|h|dia|de|do|da|a|o|os|as|"
    r"tambem|ambos|ambas)\b|[\W_]"
)


class ItemPrescrito(NamedTuple):
    rotulo: str
    texto: str


# ── drogas no texto ──────────────────────────────────────────────────────────


def _padroes_das_drogas() -> list[tuple[re.Pattern[str], str]]:
    """(palavra inteira, genérico) de cada nome, do mais comprido para o mais curto."""
    nomes = [(sem_acento(nome), generico) for generico, (_, marcas) in DROGAS.items() for nome in [generico, *marcas]]
    nomes.sort(key=lambda par: -len(par[0]))
    return [(re.compile(rf"(?<![a-z]){re.escape(nome)}(?![a-z])"), generico) for nome, generico in nomes]


PADROES_DAS_DROGAS = _padroes_das_drogas()


def _citacoes(texto_limpo: str) -> Iterator[tuple[re.Match[str], str]]:
    for padrao, generico in PADROES_DAS_DROGAS:
        for citacao in padrao.finditer(texto_limpo):
            yield citacao, generico


def _sem_repetir(genericos: Iterable[str]) -> list[str]:
    return list(dict.fromkeys(genericos))


def _classe(generico: str) -> str:
    return DROGAS[generico][0]


def drogas_em(texto: str) -> list[str]:
    """Genéricos citados no texto, por genérico, marca ou abreviação (palavra inteira)."""
    return _sem_repetir(generico for _, generico in _citacoes(sem_acento(texto)))


def droga_antes(texto: str, posicao: int, alcance: int = 60) -> str | None:
    """Genérico citado mais perto antes da posição, na mesma oração e a até `alcance` caracteres.

    "Ceftriaxona (D5) + Metronidazol (D3)" não atribui o D3 à ceftriaxona.
    """
    limpo = sem_acento(texto)
    inicio = _inicio_da_oracao(limpo, posicao)
    citadas = [(citacao.end() + inicio, generico) for citacao, generico in _citacoes(limpo[inicio:posicao])]
    perto = [(fim, generico) for fim, generico in citadas if posicao - fim <= alcance]
    return max(perto)[1] if perto else None


def _inicio_da_oracao(limpo: str, posicao: int) -> int:
    """Logo depois do último ";", "+", "·" ou ", " fora de parênteses antes da posição."""
    parenteses = 0
    for i in range(posicao - 1, -1, -1):
        letra = limpo[i]
        if letra == ")":
            parenteses += 1
        elif letra == "(":
            parenteses = max(parenteses - 1, 0)
        elif parenteses == 0 and (letra in ";+·" or limpo[i : i + 2] == ", "):
            return i + 1
    return 0


# ── suspensão ────────────────────────────────────────────────────────────────


def _oracoes(limpo: str) -> list[str]:
    return [oracao for oracao in SEPARADOR_DE_ORACOES.split(limpo) if oracao.strip()]


def suspenso(texto: str) -> bool:
    """O texto manda suspender? A forma farmacêutica "suspensão oral" não conta."""
    return bool(SUSPENSAO.search(sem_acento(texto)))


def prescritas_em(texto: str) -> list[str]:
    """Drogas do texto, menos as das orações que as dão por suspensas ("suspensa se…" continua valendo)."""
    limpo = sem_acento(texto)
    if COMECA_SUSPENSO.match(limpo):
        return []
    suspensas: set[str] = set()
    for oracao in _oracoes(limpo):
        ordem = SUSPENSAO.search(oracao)
        if ordem and not CONDICAO_DEPOIS.search(oracao[ordem.end() :]):
            suspensas.update(drogas_em(oracao))
    return [generico for generico in drogas_em(limpo) if generico not in suspensas]


def suspensos_no_plano(linhas: list[str]) -> set[str]:
    """Drogas que o plano mandou suspender, lidas por oração.

    "suspendo X e mantenho Y" só suspende X; "não suspender X", "se sangrar, suspender X" e "avaliar suspensão" não
    contam.
    """
    suspensas: set[str] = set()
    for linha in linhas:
        limpa = sem_acento(linha)
        if LISTA_DE_SUSPENSOS.match(limpa):
            suspensas.update(drogas_em(limpa))
            continue
        for frase in re.split(r"[;.]", limpa):
            if not CONDICAO_NO_COMECO.search(frase):
                suspensas |= _suspensas_na_frase(_oracoes(frase))
    return suspensas


def _suspensas_na_frase(oracoes: list[str]) -> set[str]:
    suspensas: set[str] = set()
    for i, oracao in enumerate(oracoes):
        ordem = _ordem_de_suspender(oracao)
        if not ordem:
            continue
        suspensas.update(drogas_em(oracao))
        suspensas |= _continuacao_da_lista(oracoes[i + 1 :])  # "suspendo X, Y e Z"
        if PARTICIPIO_SUSPENSO.match(oracao, ordem.start()):  # "X e Y suspensos"
            suspensas |= _continuacao_da_lista(oracoes[:i][::-1])
    return suspensas


def _ordem_de_suspender(oracao: str) -> re.Match[str] | None:
    ordem = SUSPENSAO.search(oracao)
    if not ordem or NAO_MANDA_SUSPENDER.search(oracao[: ordem.start()]):
        return None
    return None if CONDICAO_DEPOIS.search(oracao[ordem.end() :]) else ordem


def _continuacao_da_lista(oracoes: list[str]) -> set[str]:
    """Drogas das orações vizinhas, até a primeira que diz outra coisa ("e mantenho Tazocin")."""
    genericos: set[str] = set()
    for oracao in oracoes:
        if not drogas_em(oracao) or not _so_drogas_e_dose(oracao):
            break
        genericos.update(drogas_em(oracao))
    return genericos


def _so_drogas_e_dose(oracao: str) -> bool:
    resto = oracao
    for citacao, _ in _citacoes(oracao):  # do nome mais comprido para o mais curto
        resto = resto.replace(citacao[0], " ")
    return not DOSE_VIA_E_LIGACAO.sub(" ", resto).strip()


# ── itens da prescrição ──────────────────────────────────────────────────────


def e_acm(rotulo: str, texto: str) -> bool:
    """Item "a critério médico", pelo bloco ou escrito no item: a princípio suspenso."""
    return rotulo_padrao(rotulo) == ACM or bool(ESCRITO_ACM.search(texto))


def drogas_do_item(texto: str) -> list[str]:
    """Drogas que o item prescreve: as de antes da condição ("se dor refratária à dipirona" só cita a dipirona)."""
    limpo = sem_acento(texto)
    condicao = CONDICAO_DO_ITEM.search(limpo)
    antes = limpo[: condicao.start()] if condicao else limpo
    return prescritas_em(antes if drogas_em(antes) else limpo)


def _itens_das_bombas(leito: Leito) -> list[ItemPrescrito]:
    achadas = [(infusao.droga, achar(infusao.droga)) for infusao in leito.infusoes_continuas]
    return [ItemPrescrito(droga.grupo, f"{escrita} ({droga.nome.lower()})") for escrita, droga in achadas if droga]


def _itens_da_ficha(leito: Leito) -> list[ItemPrescrito]:
    """Itens da ficha fora do bloco SUSPENSOS (e variantes)."""
    return [
        ItemPrescrito(rotulo_padrao(rotulo), item)
        for rotulo, itens in leito.ficha.infusoes + leito.ficha.sistemas
        if rotulo_padrao(rotulo) != SUSPENSOS
        for item in itens
    ]


def _prescritas_nos_textos(textos: Iterable[str]) -> list[str]:
    return _sem_repetir(generico for texto in textos for generico in prescritas_em(texto))


# ── alertas ──────────────────────────────────────────────────────────────────


def checar(leito: Leito) -> list[str]:
    """Avisos "ALERTA: …" do leito, na ordem alergia, TEV, duplicidade e suspenso ainda prescrito."""
    bombas, da_ficha = _itens_das_bombas(leito), _itens_da_ficha(leito)
    em_uso = bombas + [item for item in da_ficha if not e_acm(item.rotulo, item.texto)]
    textos_com_acm = [item.texto for item in bombas + da_ficha] + leito.terapias
    textos_em_uso = [item.texto for item in em_uso] + [
        linha for linha in leito.terapias if not ESCRITO_ACM.search(linha)
    ]
    drogas_por_item = [drogas_do_item(item.texto) for item in em_uso]
    return [
        *_alertas_de_alergia(leito.alergia or leito.ficha.alergia or "", _prescritas_nos_textos(textos_com_acm)),
        *_alertas_de_tev(textos_em_uso, leito.conduta),
        *_alertas_de_duplicidade(drogas_por_item),
        *_alertas_de_suspenso(leito.plano_anterior, _prescritas_nos_textos(textos_em_uso), drogas_por_item),
    ]


def _alertas_de_alergia(escrita: str, prescritas: list[str]) -> list[str]:
    alergicas = _classes_alergicas(escrita)
    cruzadas = {cruzada for classe in alergicas for cruzada in REACAO_CRUZADA.get(classe, ())}
    alertas = []
    for generico in prescritas:
        classe = _classe(generico)
        inicio = f"ALERTA: alergia a {escrita} e {generico} prescrito"
        if classe in alergicas:
            alertas.append(f"{inicio} ({classe})")
        elif classe in cruzadas:
            alertas.append(f"{inicio}: reação cruzada possível, conferir a reação prévia")
    return alertas


def _classes_alergicas(escrita: str) -> set[str]:
    """Classes que a alergia cobre; em "Nega outras; dipirona", a oração que nega sai e o resto vale."""
    partes = SEPARADOR_DE_ALERGIAS.split(sem_acento(escrita).replace("β", "beta"))
    alergia = " ; ".join(parte for parte in partes if parte.strip() and not ALERGIA_NEGADA.search(parte))
    classes = {_classe(generico) for generico in drogas_em(alergia)}
    for padrao, cobertas in CLASSES_DA_ALERGIA_ESCRITA:
        if padrao.search(alergia):
            classes |= cobertas
    return classes


def _alertas_de_tev(textos: list[str], conduta: list[str]) -> list[str]:
    protegido = any(_e_profilaxia_de_tev(texto) for texto in textos)
    if protegido or any(_justifica_falta_de_tev(linha) for linha in conduta):
        return []
    return ["ALERTA: sem profilaxia de TEV nem anticoagulação prescrita, e o plano não diz por quê"]


def _tem_anticoagulante(genericos: list[str]) -> bool:
    return any(_classe(generico) == "anticoagulante" for generico in genericos)


def _e_profilaxia_de_tev(texto: str) -> bool:
    limpo = sem_acento(texto)
    prescritas = prescritas_em(texto)
    if SELO_DE_CATETER.search(limpo):
        prescritas = [generico for generico in prescritas if generico != "heparina"]
    return _tem_anticoagulante(prescritas) or bool(PROFILAXIA_MECANICA.search(limpo))


def _justifica_falta_de_tev(linha: str) -> bool:
    """O motivo só vale na oração que fala de TEV e não prescreve ("TEV: Enoxaparina 40 mg, baixo risco" não vale)."""
    return any(
        re.search(r"\btev\b", oracao)
        and MOTIVO_SEM_PROFILAXIA.search(oracao)
        and not _tem_anticoagulante(drogas_em(oracao))
        for oracao in re.split(r"[;.]", sem_acento(linha))
    )


def _alertas_de_duplicidade(drogas_por_item: list[list[str]]) -> list[str]:
    """Só na prescrição da ficha e nas bombas, onde cada droga aparece uma vez."""
    vezes = Counter(generico for genericos in drogas_por_item for generico in genericos)
    alertas = [f"ALERTA: {generico} aparece em {n} itens da prescrição" for generico, n in vezes.items() if n > 1]
    for classe, nome in CLASSES_SEM_DUPLICIDADE.items():
        da_classe = [generico for generico in vezes if _classe(generico) == classe]
        if len(da_classe) > 1:
            alertas.append(f"ALERTA: dois {nome} prescritos ({', '.join(da_classe)})")
    return alertas


def _alertas_de_suspenso(
    plano_anterior: list[str], prescritas: list[str], drogas_por_item: list[list[str]]
) -> list[str]:
    na_ficha = {generico for genericos in drogas_por_item for generico in genericos}
    ainda_prescritas = suspensos_no_plano(plano_anterior) & na_ficha
    return [
        f"ALERTA: o plano anterior mandou suspender {generico} e ele continua na prescrição"
        for generico in prescritas
        if generico in ainda_prescritas
    ]
