# -*- coding: utf-8 -*-
"""Testes do plantao_ao_vivo/contrato/validar.py. Rodar: uv run pytest"""
import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
from plantao_ao_vivo.contrato import validar as V  # noqa: E402

EXEMPLO = json.loads((RAIZ / "data" / "exemplo" / "plantao.json").read_text(encoding="utf-8"))


def com(mudar):
    dados = copy.deepcopy(EXEMPLO)
    mudar(dados["leitos"][0], dados)
    return V.validar(dados)


class Validar(unittest.TestCase):
    def test_exemplo_passa_limpo(self):
        self.assertEqual(V.validar(EXEMPLO), ([], []))

    def test_campo_obrigatorio(self):
        erros, _ = com(lambda l, d: (l["ficha"].pop("lab"), l.pop("hd"), d["meta"].pop("data_prescricao")))
        self.assertIn("L99: falta `ficha.lab`", erros)
        self.assertIn("L99: falta `hd` (ou `ficha.hd`)", erros)
        self.assertIn("meta: falta `data_prescricao`", erros)

    def test_alergia_divergente_e_erro(self):
        # o exemplo antigo: alergia a dipirona no leito, "nega" na ficha e Novalgina prescrita
        erros, _ = com(lambda l, d: l["ficha"].__setitem__("alergia", "nega"))
        self.assertTrue(any("alergia diverge" in e for e in erros))

    def test_diagnostico_no_leito_e_erro(self):
        erros, _ = com(lambda l, d: l.__setitem__("diagnostico", "PAC"))
        self.assertTrue(any("`diagnostico` foi renomeado para `hd`" in e for e in erros))

    def test_ficha_dx_antigo_e_erro(self):
        erros, _ = com(lambda l, d: l["ficha"].__setitem__("dx", l["hd"]))
        self.assertTrue(any("ficha.dx` foi renomeado" in e for e in erros))

    def test_copias_divergentes_sao_aviso(self):
        def mudar(l, d):
            l["ficha"]["hd"] = "Outra coisa"
            l["ficha"]["lab"].append("Hb 12,1")
            i = next(n for n, x in enumerate(l["ficha"]["infusoes"]) if x[0] == "ATB")
            l["ficha"]["infusoes"][i] = ["ATB", ["Rocefin (ceftriaxona) 2 g EV 1x/dia (D2, I: 31/12)"]]
        _, avisos = com(mudar)
        txt = "\n".join(avisos)
        self.assertIn("hd diverge", txt)
        self.assertIn("12,1", txt)
        self.assertIn("ATB da ficha (ceftriaxona, rocefin) não bate", txt)

    def test_generico_entre_parenteses_conta_como_mesmo_atb(self):
        _, avisos = com(lambda l, d: l["terapias"].__setitem__(0, "ATB: Piperacilina + tazobactam 4,5 g EV 6/6h; Azitromicina 500 mg."))
        self.assertFalse(any("ATB" in a for a in avisos))

    def test_item_de_balanco_desconhecido_e_erro(self):
        erros, _ = com(lambda l, d: l["ganhos"].append({"nome": "xpto", "ml": 300}))
        self.assertTrue(any("\"xpto\" fora do dicionário" in e for e in erros))

    def test_revisar_e_erro(self):
        erros, _ = com(lambda l, d: l["terapias"].append("CV: nora 5 ml/h (revisar)"))
        self.assertTrue(any("(revisar)" in e for e in erros))

    def test_gaso_sem_a_hora_da_coleta_e_erro(self):  # 05/12/2026: a hora da coleta não sai da linha Gaso
        for linha in ("Gaso: pH 7,31 / Lactato 3,1", "Gaso A: pH 7,31", "Gaso (arterial): pH 7,31"):
            def mudar(l, d, linha=linha):
                l["laboratorio"][-1] = linha
            erros, _ = com(mudar)
            self.assertTrue(any("linha Gaso sem a data e a hora" in e for e in erros), (linha, erros))
        for linha in ("Gaso (05/12 00:34): pH 7,31", "Gaso A (05/12 00:34): pH 7,31", "Gaso (?): pH 7,31"):
            def mudar(l, d, linha=linha):
                l["laboratorio"][-1] = linha
            erros, _ = com(mudar)
            self.assertFalse(any("linha Gaso" in e for e in erros), (linha, erros))

    def test_avisos(self):
        def mudar(l, d):
            l["ficha"]["sistemas"].append(["PROFILAXIA", ["Novalgina (dipirona) 1 g EV"]])
            l["ficha"]["sistemas"].append(["OFTALMO", ["Lacrifilm colírio"]])
            l["impressao"].append("IRA ↑")
            l["terapias"].append("ATB: ? 1 g EV")
            l["ficha"]["vigiar"] = ["só uma"]
        _, avisos = com(mudar)
        txt = "\n".join(avisos)
        for trecho in ("PROFILAXIA só tem TEV e LAMG", "seta", "\"?\" em `terapias`", "1 pendência(s)"):
            self.assertIn(trecho, txt)
        # 22/11/2026: a ficha leva a prescrição inteira (colírio, pele, tópicos): nada de "não vai na ficha-cola"
        self.assertNotIn("não vai na ficha-cola", txt)
        self.assertNotIn("classe OFTALMO", txt)

    def test_item_acm_fora_do_bloco_acm_avisa(self):
        _, avisos = com(lambda l, d: l["ficha"]["sistemas"].append(["CV", ["Tridil 50 mg/250 ml EV em BIC ACM"]]))
        self.assertTrue(any("é ACM (a princípio suspenso): vai no bloco ACM" in a for a in avisos), avisos)
        _, avisos = com(lambda l, d: l["ficha"]["sistemas"].append(["ACM", ["Tridil 50 mg/250 ml EV em BIC"]]))
        self.assertFalse(any("é ACM" in a for a in avisos), avisos)

    def test_meta_maior_ou_igual_nao_e_seta(self):
        _, avisos = com(lambda l, d: l["impressao"].append("Choque, meta PAM >= 65 atingida"))
        self.assertFalse(any("seta" in a for a in avisos))

    def test_plano_sem_profilaxia(self):
        _, avisos = com(lambda l, d: l.__setitem__("conduta", [c for c in l["conduta"] if "Profilax" not in c]))
        self.assertTrue(any("Profilaxias" in a for a in avisos))


class LabDaFicha(unittest.TestCase):
    """28/11/2026: a ficha tem a série de 72 h e a evolução só anterior => atual; o aviso listava todo número antigo
    da série (e 10,10 x 10,1, 141.000 x 141 mil). Compara só o valor atual, pelo número."""

    def avisos(self, lab, ficha):
        def mudar(l, d):
            l["laboratorio"], l["ficha"]["lab"] = lab, ficha
        return [a for a in com(mudar)[1] if "lab da ficha" in a]

    def test_serie_de_72h_nao_avisa(self):
        self.assertEqual(self.avisos(["HB: 10,40 => 10,60 g/dl | PLAQ: 139.000 => 133.000 /mm3", "NA: 128,8 | K: 4,2"],
                                     ["Hb 9,8 => 10,4 => 10,6 | Plaq 143 => 139 => 133 mil",
                                      "Na 140,5 => 143,2 => **128,8** | K 4,8 => 5,3 => 4,2"]), [])

    def test_ph_arredondado_na_ficha_nao_avisa(self):  # 29/11/2026: labs_72h escreve 7,32; o laudo, 7,319
        self.assertEqual(self.avisos(["Gaso (29/11 05:10): pH 7,319 / pCO2 62,1 / HCO3 32,3"],
                                     ["pH 7,40 => 7,32 | pCO2 50,4 => 62,1", "HCO3 31,4 => 32,3"]), [])

    def test_valor_atual_diferente_avisa(self):
        av = self.avisos(["HB: 10,40 => 10,60 g/dl"], ["Hb 9,8 => 10,4 => 11,6"])
        self.assertTrue(av and "11,6" in av[0] and "9,8" not in av[0], av)


class RevisaoDe19Out(unittest.TestCase):
    """Achados da revisão adversarial das etapas 1–8 (19/10/2026)."""

    def test_data_sem_ano_e_erro(self):
        erros, _ = com(lambda l, d: d["meta"].__setitem__("data", "01/01"))
        self.assertTrue(any("`data` tem de ser dd/mm/aaaa" in e for e in erros), erros)

    def test_tipos_errados_sao_erro_e_nao_quebram(self):
        for mudar, trecho in ((lambda l, d: l.__setitem__("hd", ["PAC", "Choque"]), "`hd` tem de ser texto"),
                              (lambda l, d: l.__setitem__("alergia", ["Dipirona"]), "`alergia` tem de ser texto"),
                              (lambda l, d: l.__setitem__("leito", 5), "`leito` tem de ser texto"),
                              (lambda l, d: l["ficha"]["sistemas"].append(["SN", "Zofran 8 mg EV"]), "`ficha.sistemas`"),
                              (lambda l, d: l["ficha"].__setitem__("sistemas", {"TGI": ["x"]}), "`ficha.sistemas`")):
            erros, _ = com(mudar)
            self.assertTrue(any(trecho in e for e in erros), (trecho, erros))

    def test_interrogacao_colada_e_no_cabecalho_avisa(self):
        _, avisos = com(lambda l, d: l["terapias"].append("ATB: Vancomicina 1?00 mg EV 12/12h"))
        self.assertTrue(any("1?00" in a for a in avisos), avisos)
        _, avisos = com(lambda l, d: (l.__setitem__("alergia", "?"), l["ficha"].pop("alergia", None)))
        self.assertTrue(any("`alergia`" in a for a in avisos), avisos)

    def test_revisar_no_rodape_e_no_chat_pode(self):
        erros, _ = com(lambda l, d: (l["avisos"].append("PAS 03 h ilegível (revisar)"),
                                     l.setdefault("alertas", []).append("Alergia (revisar)")))
        self.assertEqual([e for e in erros if "(revisar)" in e], [])


class RevisaoDe21Out(unittest.TestCase):
    """Achados da revisão adversarial final (21/10/2026): série fora do formato barra a ficha em vez de quebrar."""

    def test_series_fora_do_formato_sao_erro(self):
        casos = (
            (lambda l, d: l["vitais"].__setitem__("PAS", "146"), "`vitais.PAS` tem de ser série por hora"),
            (lambda l, d: l["vitais"].__setitem__("FC", {"manhã": 90}), "chave que não é hora da folha: manhã"),
            (lambda l, d: l["vitais"].__setitem__("FC", {"07": True}), "célula que não é número nem texto"),
            (lambda l, d: l.__setitem__("ganhos", "SF 500"), "`ganhos` tem de ser lista"),
            (lambda l, d: l["perdas"].append({"nome": "dreno"}), "\"dreno\" sem `serie` nem `ml`"),
            (lambda l, d: l.__setitem__("conferencia_enfermagem", {"bh": [1, 2]}), "`conferencia_enfermagem`"),
        )
        for mudar, trecho in casos:
            erros, _ = com(mudar)
            self.assertTrue(any(trecho in e for e in erros), (trecho, erros))

    def test_interrogacao_nas_linhas_que_o_motor_imprime(self):
        _, avisos = com(lambda l, d: l.update(sup_o2="VM PCV, PEEP 8, FiO2 ?%", dieta="enteral ? ml/h",
                                               outros_balanco=["Noradrenalina: ? -> 5 -> 3 ml/h"]))
        for campo in ("sup_o2", "dieta", "outros_balanco"):
            self.assertTrue(any(f"`{campo}`" in a for a in avisos), (campo, avisos))

    def test_agregado_e_lista_continuam_aceitos(self):
        erros, _ = com(lambda l, d: (l["vitais"].__setitem__("Dx", {"max": 180, "min": 90, "flag": 0}),
                                     l["vitais"].__setitem__("TAX", [36.5, "?"])))
        self.assertFalse(any("vitais" in e for e in erros), erros)


class ArquivoEEstrutura(unittest.TestCase):
    """O que vem antes do contrato: o arquivo tem de ser JSON, e o JSON tem de ter o mínimo de estrutura.
    Antes, cada um destes casos acabava numa pilha de erro do Python."""

    def test_fora_da_estrutura_e_erro_e_nao_estouro(self):
        for dados, trecho in (([], "tem de ser um objeto com `meta` e `leitos`, veio list"),
                              ("texto", "veio str"),
                              ({"meta": 1, "leitos": []}, "`meta` tem de ser um objeto, veio int"),
                              ({"meta": {}, "leitos": "07"}, "`leitos` tem de ser uma lista de leitos, veio str"),
                              ({"meta": {}, "leitos": [{}, None]}, "leitos[1] tem de ser um objeto (um leito)")):
            with self.subTest(dados=dados):
                erros, avisos = V.validar(dados)
                self.assertTrue(any(trecho in e for e in erros), erros)
                self.assertEqual(V.estrutura(dados), erros)
                self.assertEqual(avisos, [])

    def test_exemplo_tem_a_estrutura(self):
        self.assertEqual(V.estrutura(EXEMPLO), [])

    def test_ler(self):
        with tempfile.TemporaryDirectory() as tmp:
            arquivo = Path(tmp) / "plantao.json"
            with self.assertRaisesRegex(V.Ilegivel, "não achei .*plantao.json"):
                V.ler(arquivo)
            arquivo.write_text('{"meta": {},\n "leitos": [', encoding="utf-8")
            with self.assertRaisesRegex(V.Ilegivel, r"não é um JSON válido \(linha 2, coluna \d+\)"):
                V.ler(arquivo)
            arquivo.write_bytes("{\"nome\": \"José\"}".encode("latin-1"))
            with self.assertRaisesRegex(V.Ilegivel, "não está em UTF-8"):
                V.ler(arquivo)
            arquivo.write_text(json.dumps(EXEMPLO, ensure_ascii=False), encoding="utf-8")
            self.assertEqual(V.ler(arquivo), EXEMPLO)

    def test_comando_para_com_2_e_uma_frase(self):
        with tempfile.TemporaryDirectory() as tmp:
            for nome, conteudo, trecho in (("quebrado.json", "{", "ERRO: "), ("lista.json", "[]", "veio list"),
                                           ("falta.json", None, "ERRO: não achei")):
                with self.subTest(nome=nome):
                    if conteudo is not None:
                        (Path(tmp) / nome).write_text(conteudo, encoding="utf-8")
                    r = subprocess.run([sys.executable, "-m", "plantao_ao_vivo.contrato.validar",
                                        str(Path(tmp) / nome)], capture_output=True, text=True)
                    self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
                    self.assertIn(trecho, r.stdout)
                    self.assertNotIn("Traceback", r.stderr)


if __name__ == "__main__":
    unittest.main()
