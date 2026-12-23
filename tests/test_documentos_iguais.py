# -*- coding: utf-8 -*-
"""Trava dos documentos: a evolução e a ficha-cola saem iguais às gravadas em fixtures/documentos-esperados.json.

Gera os documentos do plantão de exemplo e de um plantão fictício cheio de casos de prescrição, lê o Word de volta e
compara parágrafo a parágrafo: em que célula está, o texto, o negrito e o tamanho. Não olha o XML nem a soma do
arquivo, para não quebrar com outra versão da biblioteca de Word, e não precisa do LibreOffice.

O esperado é o que o código fazia, certo ou não. Só se regrava quando a mudança é de propósito e está escrita no
ticket; depois, ler o `git diff` do esperado linha a linha:
  python3 -B tests/test_documentos_iguais.py --regravar
"""
import copy
import difflib
import json
import sys
import tempfile
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "gerador"))
import estilo  # noqa: E402
import ficha_cola  # noqa: E402
import gerar_docx  # noqa: E402
import validar  # noqa: E402
from docx import Document  # noqa: E402
from docx.oxml.ns import qn  # noqa: E402
from docx.text.paragraph import Paragraph  # noqa: E402

FIXTURES = RAIZ / "tests" / "fixtures"
ESPERADO = FIXTURES / "documentos-esperados.json"
PLANTAO_EXEMPLO = RAIZ / "gerador" / "exemplo" / "plantao-exemplo.json"
PLANTAO_PRESCRICAO = FIXTURES / "prescricao-ficticia.json"

# (anotações, intercorrências, corpo em pt, exame físico compacto[, variante]), como o ajuste da ficha escolhe.
# Os valores vêm do gerador: se o ajuste mudar, a forma travada muda junto e a diferença aparece aqui.
FOLHA_CHEIA = (6, ficha_cola.N_INTER, estilo.CORPO, False, ficha_cola.VARIANTES[-1])
EXAME_COMPACTO = (0, ficha_cola.N_INTER_COMPACTO, estilo.AJUSTE[-1], True)


def plantao_preparado(caminho):
    return gerar_docx.motor.preparar(json.loads(caminho.read_text(encoding="utf-8")))[0]


def texto(el):
    return "".join(t.text or "" for t in el.iter(qn("w:t"))).strip()


def trechos(p, padrao):
    """[[texto, negrito, tamanho], …] do parágrafo; vizinhos com o mesmo formato contam como um trecho só."""
    out = []
    for r in p.runs:
        formato = [bool(r.bold), (r.font.size or padrao).pt]
        if out and out[-1][1:] == formato:
            out[-1][0] += r.text
        elif r.text:
            out.append([r.text] + formato)
    return out


def paragrafos(el, doc, onde="página"):
    """[onde, trecho, trecho, …] de cada parágrafo, na ordem do papel, entrando nas tabelas de dentro das células.

    Na tabela de dentro de uma célula, `onde` leva o rótulo da linha ("TGI") no lugar do número: a diferença diz o
    quadro, e uma linha a mais não muda o `onde` das de baixo."""
    n_tabela = 0
    for filho in el:
        if filho.tag == qn("w:p"):
            yield [onde] + trechos(Paragraph(filho, doc), doc.styles["Normal"].font.size)
        elif filho.tag == qn("w:tbl"):
            n_tabela += 1
            for n, tr in enumerate(filho.tr_lst, 1):
                rotulo = texto(tr.tc_lst[0])[:20] if onde != "página" else ""
                linha = f"{onde} > tabela {n_tabela}, {rotulo or f'linha {n}'}"
                for coluna, tc in enumerate(tr.tc_lst, 1):
                    yield from paragrafos(tc, doc, f"{linha}, coluna {coluna}")


def documento_gerado(gerar, plantao, *args):
    """Grava o documento numa pasta temporária e o abre de volta."""
    with tempfile.TemporaryDirectory() as tmp:
        caminho = Path(tmp) / "documento.docx"
        gerar(copy.deepcopy(plantao), caminho, *args)
        return Document(str(caminho))


def paragrafos_do_documento(gerar, plantao, *args):
    """Gera o documento e devolve a lista dos parágrafos dele, no formato de `paragrafos`."""
    doc = documento_gerado(gerar, plantao, *args)
    return list(paragrafos(doc.element.body, doc))


def documentos():
    """{nome: parágrafos} de todos os documentos travados."""
    plantao_exemplo, plantao_prescricao = plantao_preparado(PLANTAO_EXEMPLO), plantao_preparado(PLANTAO_PRESCRICAO)
    todos = [leito["leito"] for leito in plantao_prescricao["leitos"]]
    pedida = copy.deepcopy(plantao_prescricao)
    for leito in pedida["leitos"]:
        leito["ficha"]["lado_direito"] = ["SN", "ACM", "SUSPENSOS"]
    evolucao, ficha = gerar_docx.gerar_evolucoes, ficha_cola.gerar
    folha_cheia, exame_compacto = dict.fromkeys(todos, FOLHA_CHEIA), dict.fromkeys(todos, EXAME_COMPACTO)
    return {
        "exemplo: evolução": paragrafos_do_documento(evolucao, plantao_exemplo),
        "exemplo: ficha-cola": paragrafos_do_documento(ficha, plantao_exemplo),
        "prescrição: evolução": paragrafos_do_documento(evolucao, plantao_prescricao),
        "prescrição: ficha-cola": paragrafos_do_documento(ficha, plantao_prescricao),
        "prescrição: ficha-cola, folha cheia": paragrafos_do_documento(ficha, plantao_prescricao, folha_cheia),
        "prescrição: ficha-cola, exame compacto em 9 pt": paragrafos_do_documento(ficha, plantao_prescricao,
                                                                                  exame_compacto),
        "prescrição: ficha-cola, coluna 3 pedida": paragrafos_do_documento(ficha, pedida),
    }


def em_linhas(pars):
    """Uma linha de JSON por parágrafo: é o que se grava e o que a diferença mostra."""
    return [json.dumps(p, ensure_ascii=False) for p in pars]


def regravar():
    blocos = [json.dumps(nome, ensure_ascii=False) + ": [\n" + ",\n".join(em_linhas(pars)) + "\n]"
              for nome, pars in documentos().items()]
    ESPERADO.write_text("{\n" + ",\n".join(blocos) + "\n}\n", encoding="utf-8")


class DocumentosIguais(unittest.TestCase):
    def test_plantao_ficticio_passa_na_validacao(self):
        erros, _ = validar.validar(plantao_preparado(PLANTAO_PRESCRICAO))
        self.assertEqual(erros, [])

    def test_evolucao_e_ficha_saem_iguais_as_gravadas(self):
        esperados, gerados = json.loads(ESPERADO.read_text(encoding="utf-8")), documentos()
        self.assertEqual(list(gerados), list(esperados))
        for nome, pars in gerados.items():
            with self.subTest(documento=nome):
                mudou = list(difflib.unified_diff(em_linhas(esperados[nome]), em_linhas(pars), "esperado", "gerado",
                                                  lineterm="", n=0))
                if mudou:
                    self.fail(f"{nome} mudou (- esperado, + gerado):\n" + "\n".join(mudou))

    def test_folha_cheia_tem_menos_ar_entre_as_linhas(self):
        plantao_prescricao = plantao_preparado(PLANTAO_PRESCRICAO)
        for cfg, ar in ((None, (2.5, 1.05)), ({"98": FOLHA_CHEIA}, (0.5, 1.0))):
            doc = documento_gerado(ficha_cola.gerar, plantao_prescricao, cfg)
            pendencia = next(p for p in doc.element.body.iter(qn("w:p")) if texto(p) == "□  Meta PAM ≥ 65")
            f = Paragraph(pendencia, doc).paragraph_format
            self.assertEqual((f.space_after.pt, f.line_spacing), ar)


if __name__ == "__main__":
    if sys.argv[1:] == ["--regravar"]:
        regravar()
        print(f"Regravado: {ESPERADO}")
    else:
        unittest.main()
