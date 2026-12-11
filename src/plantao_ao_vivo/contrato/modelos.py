# -*- coding: utf-8 -*-
"""
modelos.py — a FORMA do JSON do plantão, em Pydantic: que campos existem, de que tipo, e o que cada um é.

Fonte única da forma. Daqui saem:
  - os erros de tipo do validar.py (`erros_de_forma`), com as frases de sempre;
  - o aviso de chave que o contrato não tem (`campos_desconhecidos`): "exame_fisco" some calado sem ele;
  - docs/schema-plantao.json (JSON Schema), gerado por este arquivo e conferido por teste.

O que NÃO mora aqui: regra clínica (faixa de peso, droga da tabela, dicionário do balanço, alergia × ficha).
Isso continua no validar.py. O significado de cada campo, com exemplo, está em docs/schema-plantao.md.

Campo novo no JSON: acrescentar aqui, rodar o comando abaixo e commitar o schema junto.

Uso: uv run python -m plantao_ao_vivo.contrato.modelos            (regrava docs/schema-plantao.json)
"""
import json
from pathlib import Path
from typing import Annotated, Any, TypedDict, get_args, get_origin

from pydantic import BaseModel, ConfigDict, Field, PlainValidator, ValidationError
from pydantic.json_schema import GenerateJsonSchema
from pydantic_core import PydanticCustomError
from typing_extensions import TypeAliasType

from plantao_ao_vivo.motor import build_passagem as motor

SCHEMA = Path(__file__).resolve().parents[3] / "docs" / "schema-plantao.json"


# ── Conferência de forma: cada tipo do contrato tem a função que o confere e escreve o erro ──────────────

def _forma(*frases):
    """Erro de forma. A frase traz {onde}; `erros_de_forma` troca pelo caminho do campo (`ficha.sistemas`)."""
    return PydanticCustomError("forma", "forma do JSON", {"frases": list(frases)})


def _com(confere, tipo):
    """Tipo do contrato: `tipo` vai para o JSON Schema; quem confere o valor (e escreve o erro) é `confere`."""
    return Annotated[tipo, PlainValidator(confere, json_schema_input_type=tipo)]


def _so_documenta(v):
    return v  # o tipo fica no schema; a conferência do valor (faixa, formato) é do validar.py


def _texto(v):
    if v is not None and not isinstance(v, str):
        raise _forma(f"`{{onde}}` tem de ser texto, veio {type(v).__name__}")
    return v


def _lista_de_textos(v):
    if v is not None and not (isinstance(v, list) and all(isinstance(x, str) for x in v)):
        raise _forma("`{onde}` tem de ser lista de textos")
    return v


def _blocos(v):
    ok = v is None or (isinstance(v, list) and all(
        isinstance(x, list) and len(x) == 2 and isinstance(x[0], str) and x[0].strip()
        and isinstance(x[1], list) and all(isinstance(i, str) for i in x[1]) for x in v))
    if not ok:
        raise _forma("`{onde}` tem de ser [[\"RÓTULO\", [\"item\", …]], …] (item único também vai numa lista)")
    return v


def celula_ok(v):
    """Célula da folha: número ou texto ("?", "< 20"). Verdadeiro/falso não é célula."""
    return isinstance(v, (int, float, str)) and not isinstance(v, bool)


def frases_serie(serie, onde):
    """Erros de uma série: por hora ({"07": 146}), lista ([146, "?"]) ou agregado ({"max", "min", "flag"})."""
    if isinstance(serie, list):
        return [] if all(celula_ok(v) for v in serie) else [f"`{onde}` com célula que não é número nem texto"]
    if isinstance(serie, dict):
        if set(serie) <= motor.AGREGADO:
            return []
        ruins = motor.chaves_fora_de_hora(serie)
        if ruins:
            return [f"`{onde}` com chave que não é hora da folha: {', '.join(map(str, ruins))}"]
        if not all(celula_ok(v) or (isinstance(v, list) and all(celula_ok(x) for x in v)) for v in serie.values()):
            return [f"`{onde}` com célula que não é número nem texto"]
        return []
    return [f"`{onde}` tem de ser série por hora ({{\"07\": 146}}) ou lista, veio {type(serie).__name__}"]


def _vitais(v):
    if v is None:
        return v
    if not isinstance(v, dict):
        raise _forma("`{onde}` tem de ser {\"PAS\": {\"07\": 146}, …}")
    frases = [f for nome, serie in v.items() for f in frases_serie(serie, f"{{onde}}.{nome}")]
    if frases:
        raise _forma(*frases)
    return v


def _itens_de_balanco(v):
    if v is None:
        return v
    if not isinstance(v, list) or not all(isinstance(i, dict) for i in v):
        raise _forma("`{onde}` tem de ser lista de {\"nome\", \"serie\"}")
    frases = []
    for i in v:
        if not isinstance(i.get("nome"), str):
            frases.append("item de `{onde}` sem `nome` em texto")
        if i.get("serie") is not None:
            frases += frases_serie(i["serie"], f"{{onde}}.{i.get('nome')}")
        elif not celula_ok(i.get("ml")):
            frases.append(f"item de `{{onde}}` \"{i.get('nome')}\" sem `serie` nem `ml`")
    if frases:
        raise _forma(*frases)
    return v


def _conferencia(v):
    if v is not None and not (isinstance(v, dict) and all(celula_ok(x) for x in v.values())):
        raise _forma("`{onde}` tem de ser {\"ganhos\": 1840, …}")
    return v


def _peso(v):
    if v is not None and not isinstance(v, dict):
        raise _forma("`{onde}` tem de ser {\"kg\": 66, \"altura_cm\": 153}")
    return v


def _bombas(v):
    if v is not None and not (isinstance(v, list) and all(isinstance(i, dict) for i in v)):
        raise _forma("`{onde}` tem de ser lista de {\"droga\", \"ampolas\", \"diluente_ml\", …}")
    return v


def _ficha(v):
    return v if isinstance(v, dict) else {}  # sem o bloco: o validar.py acusa a falta; aqui não há o que conferir


# ── Tipos do contrato ────────────────────────────────────────────────────────────────────────────────────

Celula = TypeAliasType("Celula", float | str)  # número ou texto ("?", "< 20")


class Agregado(TypedDict, total=False):
    """Série já resumida, quando a fonte não traz as células."""
    max: Celula
    min: Celula
    flag: int | dict[str, int]


# por hora da folha ({"07": 146, "09": [120, 118]}), lista sem hora ([146, "?"]) ou agregado
Serie = TypeAliasType("Serie", list[Celula] | dict[str, Celula | list[Celula]] | Agregado)
Numero = _com(_so_documenta, float | str)  # 66, 66.5 ou "66,5"; ilegível: "?"
Texto = _com(_texto, str)
ListaDeTextos = _com(_lista_de_textos, list[str])
TextoEmLinhas = _com(_lista_de_textos, list[str] | str)  # texto com quebras de linha: o motor separa em lista
Blocos = _com(_blocos, list[tuple[str, list[str]]])
Livre = _com(_so_documenta, Any)


class _Parte(BaseModel):
    model_config = ConfigDict(extra="allow")  # chave a mais não é erro: vira aviso (`campos_desconhecidos`)


class Meta(_Parte):
    """Dados do plantão inteiro."""
    unidade: Livre = Field(description="Unidade, como \"UTI 2\". Entra no nome do arquivo (uti2).")
    data: Livre = Field(description="Data do plantão, dd/mm/aaaa. Os dias de ATB e de UTI saem dela.")
    turno: Livre = Field(description="\"diurno\" ou \"noturno\". Noturno sem recorte: vitais e balanço de 07 a 19 h.")
    data_prescricao: Livre = Field(description="Data da prescrição lida, como \"11/10\".")
    janela: Livre = Field(None, description="Janela pedida. Padrão \"24 h\"; um leito pode sobrescrever.")
    horas_balanco: Numero | None = Field(
        None, description="Horas que o balanço cobre quando a janela não é 24 h (débito em ml/kg/h). De 1 a 24.")
    recorte: Livre = Field(None, description="Recorte de turno. Só quando ele pedir.")


class Peso(_Parte):
    """Peso do paciente. Só o kg é preciso para as contas por kg."""
    kg: Numero | None = Field(None, description="Peso em kg, de 30 a 250. Ilegível: \"?\".")
    altura_cm: Numero | None = Field(None, description="Altura em cm, de 120 a 230.")
    fonte: Livre = Field(None, description="De onde veio o peso, como \"EcoTT\".")
    data: Livre = Field(None, description="Data da medida, dd/mm/aaaa. Mais de 30 dias vira aviso.")


class ItemDeBalanco(_Parte):
    """Um ganho ou uma perda. O nome tem de estar no dicionário do motor (CANON)."""
    nome: str = Field(description="Nome do item, como \"soro EV\" ou \"diurese (SVD)\".")
    serie: Serie | None = Field(None, description="Células da folha, por hora ou em lista.")
    ml: Numero | None = Field(None, description="Total em ml, quando não há série.")


class Bomba(_Parte):
    """Droga em bomba de infusão contínua (DVA, sedação, BNM), da tabela das calculadoras."""
    droga: str = Field(description="Genérico, marca ou apelido da tabela (Hyponor, Dormonid, Precedex…).")
    ampolas: Numero | None = Field(None, description="Número de ampolas da prescrição, de 0,1 a 50.")
    diluente_ml: Numero | None = Field(
        None, description="Diluente em ml (o volume final soma o das ampolas). Ou este, ou volume_final_ml.")
    volume_final_ml: Numero | None = Field(None, description="Volume final em ml (0 = puro). Ou este, ou diluente_ml.")
    ml_h: Numero | Serie | None = Field(
        None, description="Vazão em ml/h: número ou série por hora. Sem ela, vale a série do balanço com o nome da droga.")
    mg_por_ampola: Numero | None = Field(None, description="Só quando a apresentação difere da tabela.")
    ml_por_ampola: Numero | None = Field(None, description="Só quando a apresentação difere da tabela.")


class Ficha(_Parte):
    """Bloco da ficha-cola do leito. Texto curto, sem frase explicativa."""
    janela_controles: Texto | None = Field(None, description="Padrão: \"<data>  ·  07 - 05 h\" ou a janela do leito.")
    janela_balanco: Texto | None = Field(None, description="Padrão: \"07 - 05 h\" ou a janela do leito.")
    alergia: Texto | None = Field(None, description="Padrão: a do leito. Diferente da do leito é erro.")
    hd: Texto | None = Field(None, description="Hipóteses diagnósticas mais curtas que as do leito. Padrão: as do leito.")
    disp: Texto | None = Field(None, description="Dispositivos. Padrão: os do leito.")
    infusoes: Blocos = Field(
        description="INFUSÕES E TERAPIAS: ATB, VM/O2, DIETA/NPT, TRS. DVA, SEDAÇÃO e BNM saem de infusoes_continuas.")
    sistemas: Blocos = Field(
        description="Todos os itens da prescrição, um por linha, por sistema. PROFILAXIA só TEV e LAMG; ACM à parte.")
    vigiar: ListaDeTextos = Field(description="De 3 a 7 pendências, uma linha cada, ação concreta.")
    exames: ListaDeTextos | None = Field(None, description="Exame relevante em uma linha.")
    lab_titulo: Texto | None = Field(None, description="Título do laboratório de 72 h. O labs_72h monta.")
    lab: ListaDeTextos = Field(description="Séries do laboratório de 72 h. O valor atual tem de estar em laboratorio.")
    lado_direito: Livre = Field(None, description="Força o que vai para a coluna 3. Padrão: ACM e SUSPENSOS.")
    denso: Livre = Field(None, description="Força menos ar entre as linhas. Padrão: o ajuste decide.")


class Leito(_Parte):
    """Um leito: números crus da folha e os textos da evolução. Quem soma e formata é o motor."""
    leito: Texto = Field(description="Número do leito, em texto (\"01\").")
    nome: Texto = Field(description="Nome completo.")
    iniciais: Texto | None = None
    idade_sexo: Texto = Field(description="Como \"36F\". Idade e sexo do ClCr saem daqui.")
    dia_uti: Texto | None = Field(None, description="Como \"D4 UTI\". Calculado quando há admissao_uti.")
    admissao_uti: Texto | None = Field(None, description="Data da admissão na UTI (= D1).")
    dia_internacao: Livre = None
    turno: Livre = Field(None, description="Sobrescreve o turno da meta neste leito.")
    hd: Texto | None = Field(None, description="Hipóteses diagnósticas (rótulo HD da ficha). Aqui ou em ficha.hd.")
    alergia: Texto | None = Field(None, description="Fonte única. Sem alergia: \"nega\". Sem saber: \"?\".")
    dispositivos: Texto | None = Field(None, description="Dispositivos do cabeçalho da ficha. Aqui ou em ficha.disp.")
    dieta: Texto | None = Field(None, description="Vai na linha de balanço.")
    sup_o2: Texto | None = Field(None, description="AA ou cateter vai junto do SpO2; VM tem linha própria.")
    evacuacao: Texto | None = None
    peso: Annotated[Peso | None, PlainValidator(_peso, json_schema_input_type=Peso | None)] = None
    janela: Texto | None = Field(None, description="Sobrescreve a janela da meta neste leito.")
    recorte: Livre = None
    horas_balanco: Numero | None = Field(None, description="Sobrescreve o da meta neste leito. De 1 a 24.")
    vitais: _com(_vitais, dict[str, Serie]) | None = Field(
        None, description="Uma série por sinal (PAS, PAD, PAM, FC, FR, SpO2, TAX, Dx). Por hora é o preferido.")
    ganhos: _com(_itens_de_balanco, list[ItemDeBalanco]) | None = None
    perdas: _com(_itens_de_balanco, list[ItemDeBalanco]) | None = None
    conferencia_enfermagem: _com(_conferencia, dict[str, Celula]) | None = Field(
        None, description="Totais do rodapé da folha (ganhos, perdas, diurese, bh). Só para conferir a conta.")
    infusoes_continuas: _com(_bombas, list[Bomba]) | None = None
    outros_balanco: TextoEmLinhas | None = Field(
        None, description="Linha livre do bloco de balanço. Droga em bomba não vem aqui.")
    avisos: ListaDeTextos | None = Field(None, description="Vai para o rodapé Conferir, nunca para o bloco.")
    laboratorio: TextoEmLinhas | None = None
    terapias: TextoEmLinhas | None = Field(None, description="O D do ATB quem escreve é o motor: \"(D?, I: 08/10)\".")
    exame_fisico: TextoEmLinhas | None = None
    evolucao: TextoEmLinhas | None = None
    impressao: TextoEmLinhas | None = Field(None, description="Problema e tendência em uma linha, em palavras.")
    conduta: TextoEmLinhas | None = Field(None, description="Plano numerado, com a linha de Profilaxias.")
    plano_anterior: TextoEmLinhas | None = Field(None, description="Plano da evolução anterior.")
    alertas: ListaDeTextos | None = Field(None, description="Até 3 frases curtas, para o chat.")
    prescricao_lida: Livre = Field(None, description="O que a página de extração leu da prescrição.")
    ficha: Annotated[Ficha, PlainValidator(lambda v: Ficha.model_validate(_ficha(v)), json_schema_input_type=Ficha)]


class Plantao(_Parte):
    """Um arquivo por plantão."""
    meta: Meta
    leitos: list[Leito]


# ── O que o validar.py usa ───────────────────────────────────────────────────────────────────────────────

def erros_de_forma(leito):
    """Frases dos erros de forma de um leito, sem o "Lxx: ", na ordem dos campos do contrato."""
    try:
        Leito.model_validate(leito)
    except ValidationError as exc:
        frases = []
        for e in exc.errors():
            if e["type"] == "missing":
                continue  # a falta é do validar.py, que também acusa o campo vazio
            onde = ".".join(p for p in e["loc"] if isinstance(p, str))
            if e["type"] == "forma":
                frases += [f.replace("{onde}", onde) for f in e["ctx"]["frases"]]
            else:  # não era para acontecer: todo tipo do contrato tem a sua função de conferência
                frases.append(f"`{onde}` fora do contrato ({e['msg']})")
        return frases
    return []


def _modelo_em(anotacao):
    """A parte do contrato dentro de uma anotação (`Peso | None`, `list[Bomba]`), se houver."""
    if isinstance(anotacao, type) and issubclass(anotacao, BaseModel):
        return anotacao
    if get_origin(anotacao) is dict:
        return None  # dicionário livre (vitais, conferencia_enfermagem): as chaves não são campos
    return next((m for m in map(_modelo_em, get_args(anotacao)) if m), None)


def campos_desconhecidos(dado, modelo, onde=""):
    """Caminho de cada chave que o contrato não tem (`exame_fisco`, `ficha.vigia`): o gerador não a lê."""
    if not isinstance(dado, dict):
        return []
    fora = [f"{onde}{k}" for k in dado if k not in modelo.model_fields]
    for nome, campo in modelo.model_fields.items():
        parte, valor = _modelo_em(campo.annotation), dado.get(nome)
        for item in (valor if isinstance(valor, list) else [valor]) if parte else []:
            fora += campos_desconhecidos(item, parte, f"{onde}{nome}.")
    return fora


# ── JSON Schema ──────────────────────────────────────────────────────────────────────────────────────────

class _SemTitulo(GenerateJsonSchema):
    def field_title_should_be_set(self, schema):
        return False  # o nome do campo já diz; "Idade Sexo" só engorda o arquivo


def schema():
    """O contrato em JSON Schema, como texto (o que fica em docs/schema-plantao.json)."""
    s = Plantao.model_json_schema(schema_generator=_SemTitulo)
    s = {"$schema": "https://json-schema.org/draft/2020-12/schema", **s, "title": "Plantão ao Vivo: JSON do plantão"}
    return json.dumps(s, ensure_ascii=False, indent=2) + "\n"


if __name__ == "__main__":
    SCHEMA.write_text(schema(), encoding="utf-8")
    print(f"gravado: {SCHEMA}")
