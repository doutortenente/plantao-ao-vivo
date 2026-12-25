# -*- coding: utf-8 -*-
"""Cabeçalho da ficha-cola: Idade/Sexo/Peso/Altura/HD e balanço sem Ganhos."""
import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "gerador"))

import ficha_cola  # noqa: E402
import motor  # noqa: E402

EXEMPLO = RAIZ / "gerador" / "exemplo" / "plantao-exemplo.json"


def texto_ficha(dados):
    from docx import Document
    with tempfile.TemporaryDirectory() as tmp:
        cola = Path(tmp) / "cola.docx"
        ficha_cola.gerar(dados, cola, {})
        return "\n".join(
            p.text for p in Document(str(cola)).element.body.iter() if hasattr(p, "text") and p.text)


class IdadeSexo(unittest.TestCase):
    def test_idade_sexo_ficha(self):
        self.assertEqual(ficha_cola.idade_sexo_ficha("76M"), ("76 anos", "masculino"))
        self.assertEqual(ficha_cola.idade_sexo_ficha("90F"), ("90 anos", "feminino"))
        self.assertEqual(ficha_cola.idade_sexo_ficha("?")[1], "?")


class CabecalhoDocx(unittest.TestCase):
    def test_rotulos_e_sem_ganhos_no_exemplo(self):
        dados = json.loads(EXEMPLO.read_text(encoding="utf-8"))
        txt = texto_ficha(dados)
        for pedaco in ("Idade:  60 anos", "Sexo:  masculino", "Peso:  70 kg", "Altura:  172 cm",
                       "HD:", "Pneumonia comunitária", "Disp.:"):
            self.assertIn(pedaco, txt, msg=pedaco)
        self.assertNotIn("balança", txt)
        self.assertNotIn("Ganhos", txt)
        self.assertNotIn("60M", txt)
        self.assertNotIn("90F", txt)

    def test_peso_sem_altura_mostra_interrogacao(self):
        dados = json.loads(EXEMPLO.read_text(encoding="utf-8"))
        l = copy.deepcopy(dados["leitos"][0])
        l["peso_kg"] = 70
        l.pop("altura_cm", None)
        txt = texto_ficha({"meta": dados["meta"], "leitos": [l]})
        self.assertIn("Peso:  70 kg", txt)
        self.assertIn("Altura:  ?", txt)

    def test_sem_peso_e_sem_altura_mostra_interrogacao_nas_duas_linhas(self):
        dados = json.loads(EXEMPLO.read_text(encoding="utf-8"))
        l = copy.deepcopy(dados["leitos"][0])
        l.pop("peso_kg", None)
        l.pop("altura_cm", None)
        txt = texto_ficha({"meta": dados["meta"], "leitos": [l]})
        self.assertIn("Peso:  ?", txt)
        self.assertIn("Altura:  ?", txt)

    def test_somente_altura_no_json_sem_peso_valido_para_motor(self):
        dados = json.loads(EXEMPLO.read_text(encoding="utf-8"))
        l = copy.deepcopy(dados["leitos"][0])
        l.pop("peso_kg", None)
        l["altura_cm"] = 165
        txt = texto_ficha({"meta": dados["meta"], "leitos": [l]})
        self.assertIn("Peso:  ?", txt)
        self.assertIn("Altura:  165 cm", txt)


class Dispositivos(unittest.TestCase):
    LISTA = [{"nome": "IOT"}, {"nome": "CVC", "sitio": "VJID", "inicio": "01/01/26"},
             {"nome": "SVD", "inicio": "28/12", "fim": "30/12/25"}]

    def test_lista_do_contrato_sai_so_com_os_presentes(self):
        dados = json.loads(EXEMPLO.read_text(encoding="utf-8"))
        dados["leitos"][0]["dispositivos"] = self.LISTA
        self.assertIn("Disp.:  CVC VJID 01/01\n", texto_ficha(dados))

    def test_texto_curto_da_ficha_passa_por_cima(self):
        dados = json.loads(EXEMPLO.read_text(encoding="utf-8"))
        dados["leitos"][0]["dispositivos"] = self.LISTA
        dados["leitos"][0]["ficha"]["disp"] = "CVC VJID"
        self.assertIn("Disp.:  CVC VJID\n", texto_ficha(dados))


class Balanco(unittest.TestCase):
    def test_sem_ganhos(self):
        dados = json.loads(EXEMPLO.read_text(encoding="utf-8"))
        l = dados["leitos"][0]
        r = motor.compute_leito(l, dados["meta"])
        _, bal = ficha_cola.celulas_da_grade(r)
        self.assertFalse(any(k == "Ganhos" for k, _ in bal))

    def test_perda_de_nome_comprido_sai_inteira_na_grade(self):
        # 37 letras: a perda entrava no BH e sumia da grade, calada
        dados = json.loads(EXEMPLO.read_text(encoding="utf-8"))
        dados["leitos"][0]["perdas"].append({"nome": "dreno penrose região inguinal direita", "ml": 300})
        txt = texto_ficha(dados)
        self.assertIn("Dreno penrose região inguinal direita\n300 ml\n", txt)
        self.assertIn("BH\n+100 ml\n", txt)  # 400 do exemplo menos os 300 do dreno

    def test_evacuacao_com_volume_nos_colchetes_sai_inteira(self):
        for escrito, na_grade in (("2x [melena, 300 ml]", "2x [melena, 300 ml]"), ("2x, 300 ml", "2x, 300")):
            dados = json.loads(EXEMPLO.read_text(encoding="utf-8"))
            dados["leitos"][0]["evacuacao"] = escrito  # sem colchetes, a grade aprovada não traz a unidade
            self.assertIn(f"Evac.\n{na_grade}\n", texto_ficha(dados))

    def test_grade_com_pontuacao_nos_nomes_e_nos_textos_livres(self):
        dados = json.loads(EXEMPLO.read_text(encoding="utf-8"))
        dados["leitos"][0].update(evacuacao="2x [melena]", dieta="SNE | água: 200 ml 6/6 h",
                                  outros_balanco=["PVC: 8 | SF 0,9%: 20 ml/h", "BH: + 100 ml"])
        dados["leitos"][0]["perdas"] += [{"nome": "dreno | tórax", "ml": 200}, {"nome": "dreno: tórax", "ml": 100}]
        txt = texto_ficha(dados)
        for celula in ("Dreno | tórax\n200 ml\n", "Dreno: tórax\n100 ml\n", "BH\n+100 ml\n",
                       "Evac.\n2x [melena]\n"):
            self.assertIn(celula, txt)
        for falsa in ("PVC", "SF 0,9%", "água\n"):
            self.assertNotIn(falsa, txt)


if __name__ == "__main__":
    unittest.main()
