# -*- coding: utf-8 -*-
"""
drogas.py — a lista de drogas: genérico, outros nomes, grupo de alergia e a fonte de cada linha.

Só dado. As checagens (checagens.py) e as bombas (bic.py) leem os nomes daqui; droga fora da lista não é checada.
Diluição, teto e marca impressa das bombas continuam em bic.py.

Para acrescentar: uma linha em LISTA, com a fonte da equivalência (bula ou par já escrito no repositório). Nome em
minúsculas e sem acento. Droga que se prescreve em dois itens de rotina (bomba, antiemético) leva `repete=True`; droga
sem dia contado (bomba, antiemético, proteção gástrica) leva `conta_dia=False`. Marca nova de bomba entra também em
MARCAS, no bic.py, para a ficha-cola a imprimir.
Nome repetido, linha sem fonte e nome com acento ou maiúscula impedem o carregamento, com o nome no erro.

Imprimir a lista, com a fonte de cada linha: python3 skills/sasi-ingest-export/scripts/drogas.py
"""
import unicodedata
from typing import NamedTuple


class Droga(NamedTuple):
    grupo: str               # o que uma alergia cobre junto; droga sem grupo de alergia repete o próprio genérico
    nomes: tuple             # marcas, sinônimos e abreviações
    fonte: str               # de onde saiu a equivalência
    so_bomba: tuple = ()     # abreviação que só vale como nome de bomba; as checagens não a leem
    repete: bool = False     # fixo mais resgate, ou bomba mais resgate, é prescrição normal: sem alerta de duplicidade
    conta_dia: bool = True   # False: o "(D3)" escrito depois dela é do antibiótico citado antes na oração


# fontes das linhas anteriores à lista única
DAS_CHECAGENS = "lista das checagens, sem bula anotada"
DAS_BOMBAS = "nomes de bomba do bic.py, sem bula anotada"
DA_FICHA = "genérico já reconhecido na ficha-cola, sem outro nome"

LISTA = (
    ("dipirona", Droga("dipirona", ("novalgina", "metamizol", "anador", "lisador", "buscopan composto"),
                       DAS_CHECAGENS)),
    ("paracetamol", Droga("paracetamol", ("tylenol", "acetaminofeno"), DAS_CHECAGENS)),
    # penicilinas
    ("penicilina", Droga("penicilina", ("benzetacil", "penicilina cristalina", "benzilpenicilina", "penicilina g",
                                        "pnc"), DAS_CHECAGENS)),
    ("amoxicilina", Droga("penicilina", ("clavulin", "amoxil", "amox/clav", "amoxi/clav",
                                         "amoxicilina-clavulanato"), DAS_CHECAGENS)),
    ("ampicilina", Droga("penicilina", ("unasyn", "ampi-sulbactam", "ampi/sulbactam",
                                        "ampicilina-sulbactam"), DAS_CHECAGENS)),
    ("oxacilina", Droga("penicilina", (), DAS_CHECAGENS)),
    ("piperacilina", Droga("penicilina", ("tazocin", "piperacilina-tazobactam", "pip-tazo", "pip/tazo", "piptazo",
                                          "pipetazo"), DAS_CHECAGENS)),
    # cefalosporinas
    ("cefalotina", Droga("cefalosporina", ("keflin",), DAS_CHECAGENS)),
    ("cefazolina", Droga("cefalosporina", ("kefazol",), DAS_CHECAGENS)),
    ("cefalexina", Droga("cefalosporina", ("keflex",), DAS_CHECAGENS)),
    ("cefuroxima", Droga("cefalosporina", ("zinacef",), DAS_CHECAGENS)),
    ("ceftriaxona", Droga("cefalosporina", ("rocefin", "triaxin", "ceftriaxone"), DAS_CHECAGENS)),
    ("cefotaxima", Droga("cefalosporina", ("claforan",), DAS_CHECAGENS)),
    ("ceftazidima", Droga("cefalosporina", ("fortaz",), DAS_CHECAGENS)),
    ("cefepima", Droga("cefalosporina", ("maxcef", "cefepime"), DAS_CHECAGENS)),
    ("ceftarolina", Droga("cefalosporina", ("zinforo",), DAS_CHECAGENS)),
    ("ceftazidima-avibactam", Droga("cefalosporina", ("torgena",), DAS_CHECAGENS)),
    # carbapenêmicos
    ("meropenem", Droga("carbapenemico", ("meronem", "mero"), DAS_CHECAGENS)),
    ("imipenem", Droga("carbapenemico", ("tienam",), DAS_CHECAGENS)),
    ("ertapenem", Droga("carbapenemico", ("invanz",), DAS_CHECAGENS)),
    # outros ATB
    ("sulfametoxazol", Droga("sulfonamida", ("bactrim", "trimetoprima", "smx-tmp", "smx/tmp", "smx+tmp", "smz-tmp",
                                             "smt-tmp"), DAS_CHECAGENS)),
    ("ciprofloxacino", Droga("quinolona", ("cipro",), DAS_CHECAGENS)),
    ("levofloxacino", Droga("quinolona", ("levaquin", "tavanic"), DAS_CHECAGENS)),
    ("moxifloxacino", Droga("quinolona", ("avalox",), DAS_CHECAGENS)),
    ("azitromicina", Droga("macrolideo", ("zitromax",), DAS_CHECAGENS)),
    ("claritromicina", Droga("macrolideo", ("klaricid",), DAS_CHECAGENS)),
    ("vancomicina", Droga("glicopeptideo", ("vancocina",), DAS_CHECAGENS)),
    ("metronidazol", Droga("nitroimidazol", ("flagyl",), DAS_CHECAGENS)),
    ("clindamicina", Droga("lincosamida", ("dalacin",), DAS_CHECAGENS)),
    ("teicoplanina", Droga("glicopeptideo", ("targocid",), DAS_CHECAGENS)),
    ("gentamicina", Droga("aminoglicosideo", (), DAS_CHECAGENS)),
    ("amicacina", Droga("aminoglicosideo", (), DAS_CHECAGENS)),
    ("polimixina", Droga("polimixina", ("polimixina b",), DAS_CHECAGENS)),
    ("linezolida", Droga("oxazolidinona", ("zyvox",), DAS_CHECAGENS)),
    # AINEs
    ("cetoprofeno", Droga("aine", ("profenid",), DAS_CHECAGENS)),
    ("ibuprofeno", Droga("aine", ("alivium",), DAS_CHECAGENS)),
    ("diclofenaco", Droga("aine", ("voltaren", "cataflam"), DAS_CHECAGENS)),
    ("tenoxicam", Droga("aine", ("tilatil",), DAS_CHECAGENS)),
    ("cetorolaco", Droga("aine", ("toragesic", "ketorolaco"), DAS_CHECAGENS)),
    ("parecoxibe", Droga("aine", ("bextra",), DAS_CHECAGENS)),
    ("nimesulida", Droga("aine", (), DAS_CHECAGENS)),
    ("acido acetilsalicilico", Droga("aine", ("aas", "aspirina"), DAS_CHECAGENS)),
    # opioides
    ("morfina", Droga("opioide", ("dimorf",), DAS_CHECAGENS)),
    ("fentanil", Droga("opioide", ("fentanila", "fentanest"), DAS_CHECAGENS, so_bomba=("fenta",))),
    ("tramadol", Droga("opioide", ("tramal",), DAS_CHECAGENS)),
    ("metadona", Droga("opioide", ("mytedom",), DAS_CHECAGENS)),
    ("oxicodona", Droga("opioide", ("oxycontin",), DAS_CHECAGENS)),
    ("codeina", Droga("opioide", (), DAS_CHECAGENS)),
    ("meperidina", Droga("opioide", ("dolantina",), DAS_CHECAGENS)),
    ("nalbufina", Droga("opioide", ("nubain",), DAS_CHECAGENS)),
    ("remifentanil", Droga("opioide", ("ultiva",), DAS_CHECAGENS)),
    ("sufentanil", Droga("opioide", ("sufenta",), DAS_CHECAGENS)),
    # IBP e anticoagulantes (duplicidade e TEV)
    ("pantoprazol", Droga("ibp", ("pantozol",), DAS_CHECAGENS)),
    ("omeprazol", Droga("ibp", ("losec",), DAS_CHECAGENS)),
    ("esomeprazol", Droga("ibp", ("nexium",), DAS_CHECAGENS)),
    ("lansoprazol", Droga("ibp", (), DAS_CHECAGENS)),
    ("enoxaparina", Droga("anticoagulante", ("clexane", "enoxa", "hbpm"), DAS_CHECAGENS)),
    ("heparina", Droga("anticoagulante", ("hnf", "liquemine"), DAS_CHECAGENS)),
    ("fondaparinux", Droga("anticoagulante", ("arixtra",), DAS_CHECAGENS)),
    ("dalteparina", Droga("anticoagulante", ("fragmin",), DAS_CHECAGENS)),
    ("rivaroxabana", Droga("anticoagulante", ("xarelto",), DAS_CHECAGENS)),
    ("apixabana", Droga("anticoagulante", ("eliquis",), DAS_CHECAGENS)),
    ("dabigatrana", Droga("anticoagulante", ("pradaxa",), DAS_CHECAGENS)),
    ("varfarina", Droga("anticoagulante", ("marevan",), DAS_CHECAGENS)),
    # proteção gástrica que só a ficha-cola conhecia, sem marca: não há equivalência a conferir
    ("rabeprazol", Droga("ibp", (), DA_FICHA, conta_dia=False)),
    ("ranitidina", Droga("anti-h2", (), DA_FICHA, conta_dia=False)),
    ("famotidina", Droga("anti-h2", (), DA_FICHA, conta_dia=False)),
    # antieméticos: cada um responde só por si
    ("metoclopramida", Droga("metoclopramida", ("plasil",), "bulas do Plasil: Sanofi e bulas.med.br",
                             repete=True, conta_dia=False)),
    ("ondansetrona", Droga("ondansetrona", ("zofran",), "bulas do Zofran: Novartis e bulas.med.br",
                           repete=True, conta_dia=False)),
    # drogas de bomba que as checagens não conheciam (fentanil e morfina estão nos opioides); "nora" só na bomba porque,
    # no campo de alergia, é a parente que informou
    ("noradrenalina", Droga("noradrenalina", ("norepinefrina", "hyponor"), DAS_BOMBAS, so_bomba=("nora",),
                            repete=True, conta_dia=False)),
    ("vasopressina", Droga("vasopressina", ("encrise",), DAS_BOMBAS, repete=True, conta_dia=False)),
    ("adrenalina", Droga("adrenalina", ("epinefrina",), DAS_BOMBAS, repete=True, conta_dia=False)),
    ("dobutamina", Droga("dobutamina", ("dobutrex", "dobuta"), DAS_BOMBAS, repete=True, conta_dia=False)),
    ("milrinone", Droga("milrinone", ("milrinona", "primacor"), DAS_BOMBAS, repete=True, conta_dia=False)),
    ("nitroprussiato", Droga("nitroprussiato", ("nipride",), DAS_BOMBAS, repete=True, conta_dia=False)),
    ("nitroglicerina", Droga("nitroglicerina", ("tridil",), DAS_BOMBAS, repete=True, conta_dia=False)),
    ("dopamina", Droga("dopamina", ("revivan",), DAS_BOMBAS, repete=True, conta_dia=False)),
    ("midazolam", Droga("midazolam", ("dormonid", "mida"), DAS_BOMBAS, repete=True, conta_dia=False)),
    ("propofol", Droga("propofol", ("diprivan", "propovan"), DAS_BOMBAS, repete=True, conta_dia=False)),
    ("cetamina", Droga("cetamina", ("ketamina", "ketalar"), DAS_BOMBAS, repete=True, conta_dia=False)),
    ("dexmedetomidina", Droga("dexmedetomidina", ("precedex",), DAS_BOMBAS, repete=True, conta_dia=False)),
    ("rocuronio", Droga("rocuronio", ("esmeron",), DAS_BOMBAS, repete=True, conta_dia=False)),
)


def sem_acento(txt):
    return "".join(c for c in unicodedata.normalize("NFD", str(txt).lower()) if unicodedata.category(c) != "Mn")


def _conferida(lista):
    """A lista como dict {genérico: Droga}. Linha mal escrita levanta ValueError com o nome."""
    dono = {}
    for generico, d in lista:
        if isinstance(d.nomes, str) or isinstance(d.so_bomba, str):
            raise ValueError(f'lista de drogas: os outros nomes de "{generico}" têm de ser tupla: ("marca",)')
        if not d.fonte.strip():
            raise ValueError(f'lista de drogas: "{generico}" está sem fonte')
        for nome in (generico, *d.nomes, *d.so_bomba):
            if not nome.strip():
                raise ValueError(f'lista de drogas: "{generico}" tem nome vazio')
            if nome != sem_acento(nome):
                raise ValueError(f'lista de drogas: "{nome}" tem de ser em minúsculas e sem acento')
            if nome in dono:
                raise ValueError(f'lista de drogas: "{nome}" aparece duas vezes, em {dono[nome]} e em {generico}')
            dono[nome] = generico
    return dict(lista)


DROGAS = _conferida(LISTA)


def _imprimir():
    print("droga | outros nomes | grupo de alergia | pode repetir | fonte")
    for generico, d in DROGAS.items():
        nomes = ", ".join([*d.nomes, *(f"{n} (só bomba)" for n in d.so_bomba)]) or "-"
        print(f"{generico} | {nomes} | {d.grupo} | {'sim' if d.repete else 'não'} | {d.fonte}")


if __name__ == "__main__":
    _imprimir()
