# -*- coding: utf-8 -*-
"""Testes dos cruzamentos de segurança. Rodar: python3 -m unittest discover -s tests"""
import copy
import json
import sys
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "skills" / "sasi-ingest-export" / "scripts"))
import build_passagem as motor  # noqa: E402
import checagens as C  # noqa: E402

EXEMPLO = json.loads((RAIZ / "gerador" / "exemplo" / "plantao-exemplo.json").read_text(encoding="utf-8"))


def leito(mudar=None):
    l = copy.deepcopy(EXEMPLO["leitos"][0])
    if mudar:
        mudar(l)
    return l


class Alergia(unittest.TestCase):
    def test_exemplo_sem_alerta(self):
        self.assertEqual(C.checar(leito()), [])

    def test_caso_antigo_dipirona_com_novalgina(self):
        al = C.checar(leito(lambda l: l["ficha"]["sistemas"].append(
            ["ANALGESIA", ["Novalgina (dipirona) 1 g EV 6/6 h => 10-16-22-04"]])))
        self.assertTrue(any("alergia a Dipirona e dipirona prescrito" in a for a in al), al)

    def test_classe_e_reacao_cruzada(self):
        def mudar(l):
            l["alergia"] = "Penicilina"
            l["ficha"]["infusoes"][1] = ["ATB", ["Rocefin (ceftriaxona) 2 g EV 1x/dia"]]
            l["terapias"][0] = "ATB: Rocefin 2 g EV 1x/dia."
        al = "\n".join(C.checar(leito(mudar)))
        self.assertIn("ceftriaxona prescrito: reação cruzada possível", al)
        al = "\n".join(C.checar(leito(lambda l: l.__setitem__("alergia", "AINEs"))) +
                       C.checar(leito(lambda l: (l.__setitem__("alergia", "AINEs"),
                                                 l["terapias"].append("ANALGESIA: Cetoprofeno 100 mg EV 12/12h")))))
        self.assertIn("cetoprofeno prescrito (aine)", al)

    def test_nega_nao_alerta(self):
        self.assertEqual(C.checar(leito(lambda l: l.__setitem__("alergia", "Nega"))), [])


class TevEDuplicidade(unittest.TestCase):
    def test_sem_tev(self):
        def mudar(l):
            l["ficha"]["sistemas"] = [s for s in l["ficha"]["sistemas"] if s[0] != "PROFILAXIA"]
            l["terapias"] = [t for t in l["terapias"] if "Enoxaparina" not in t]
            l["conduta"] = [c for c in l["conduta"] if "Profilax" not in c]
        self.assertTrue(any("sem profilaxia de TEV" in a for a in C.checar(leito(mudar))))

    def test_plano_que_fala_de_tev_nao_alerta(self):
        def mudar(l):
            l["ficha"]["sistemas"] = [s for s in l["ficha"]["sistemas"] if s[0] != "PROFILAXIA"]
            l["terapias"] = [t for t in l["terapias"] if "Enoxaparina" not in t]
            l["conduta"][-1] = "4. Profilaxias: TEV: contraindicada (plaquetopenia); LAMG: pantoprazol."
        self.assertEqual(C.checar(leito(mudar)), [])

    def test_dois_ibp(self):
        al = C.checar(leito(lambda l: l["ficha"]["sistemas"].append(["TGI", ["Omeprazol 40 mg VO"]])))
        self.assertTrue(any("dois IBP" in a for a in al), al)


class Suspenso(unittest.TestCase):
    def test_suspenso_no_plano_anterior(self):
        al = C.checar(leito(lambda l: l.__setitem__("plano_anterior", ["1. Infeccioso: Suspendo Azitromicina (D2)."])))
        self.assertTrue(any("suspender azitromicina" in a for a in al), al)

    def test_suspenso_que_saiu_da_prescricao(self):
        def mudar(l):
            l["plano_anterior"] = ["- Azitromicina suspensa."]
            atb = next(x for x in l["ficha"]["infusoes"] if x[0] == "ATB")
            atb[1] = [atb[1][0]]
            l["ficha"]["sistemas"].append(["SUSPENSOS", ["Azitromicina"]])
        self.assertEqual(C.checar(leito(mudar)), [])


class NoMotor(unittest.TestCase):
    def test_alerta_sai_no_topo_dos_avisos(self):
        dados = copy.deepcopy(EXEMPLO)
        dados["leitos"][0]["ficha"]["sistemas"].append(["ANALGESIA", ["Novalgina (dipirona) 1 g EV"]])
        _, avisos = motor.build(dados)
        self.assertTrue(avisos[0].startswith("L99: ALERTA: alergia"), avisos)


def _sem_tev(l):
    l["ficha"]["sistemas"] = [r for r in l["ficha"]["sistemas"] if r[0] != "PROFILAXIA"]
    l["terapias"] = [t for t in l["terapias"] if "Enoxaparina" not in t]


class RevisaoDe19Out(unittest.TestCase):
    """Achados da revisão adversarial das etapas 1–8 (19/10/2026)."""

    def test_linha_de_profilaxia_do_plano_nao_dispensa_o_alerta_de_tev(self):
        def mudar(l):
            _sem_tev(l); l["conduta"] = ["4. Profilaxias: TEV: Enoxaparina 40 mg/dia; LAMG: Pantoprazol"]
        self.assertTrue(any("sem profilaxia de TEV" in a for a in C.checar(leito(mudar))))

    def test_tev_justificado_no_plano_nao_alerta(self):
        def mudar(l):
            _sem_tev(l); l["conduta"] = ["4. Profilaxias: TEV contraindicada (plaquetopenia); LAMG: Pantoprazol"]
        self.assertEqual(C.checar(leito(mudar)), [])

    def test_meias_elasticas_contam_como_profilaxia(self):
        def mudar(l):
            _sem_tev(l); l["terapias"].append("HEMATO: Meias elásticas MMII.")
        self.assertEqual(C.checar(leito(mudar)), [])

    def test_classes_de_alergia_com_hifen_espaco_e_beta(self):
        for alergia, droga in (("Beta-lactâmicos", None), ("beta lactâmicos", None), ("β-lactâmicos", None),
                               ("Fluoroquinolonas", "Levofloxacino 750 mg EV"), ("Carbapenem", "Meropenem 1 g EV"),
                               ("Anti inflamatórios", "Cetoprofeno 100 mg EV")):
            def mudar(l, a=alergia, d=droga):
                l["alergia"] = a
                if d:
                    l["terapias"].append("ATB: " + d)
            self.assertTrue(any(f"alergia a {alergia} e" in a for a in C.checar(leito(mudar))), alergia)

    def test_sulfato_nao_e_sulfa(self):
        def mudar(l):
            l["alergia"] = "Sulfato ferroso"; l["terapias"].append("ATB: Bactrim F 1 cp VO 12/12h")
        self.assertFalse(any("alergia" in a for a in C.checar(leito(mudar))))

    def test_aliases_benzilpenicilina_e_cefepime(self):
        def mudar(l, t):
            l["alergia"] = "Penicilina"; l["ficha"]["infusoes"][1] = ["ATB", [t]]; l["terapias"][0] = "ATB: " + t
        al = C.checar(leito(lambda l: mudar(l, "Benzilpenicilina potássica 4 MUI EV 4/4h")))
        self.assertTrue(any("penicilina prescrito (penicilina)" in a for a in al), al)
        al = C.checar(leito(lambda l: mudar(l, "Cefepime 2 g EV 8/8 h")))
        self.assertTrue(any("cefepima prescrito: reação cruzada" in a for a in al), al)

    def test_alergia_com_oracao_negativa_ainda_checa_o_resto(self):
        al = C.checar(leito(lambda l: l.__setitem__("alergia", "Nega outras; dipirona") or
                            l["terapias"].append("Dipirona 1 g EV 6/6 h")))
        self.assertTrue(any("dipirona prescrito" in a for a in al), al)

    def test_alergia_so_na_ficha_aparece_no_alerta(self):
        def mudar(l):
            l.pop("alergia"); l["ficha"]["alergia"] = "Dipirona"; l["terapias"].append("Dipirona 1 g EV")
        self.assertIn("ALERTA: alergia a Dipirona e dipirona prescrito (dipirona)", C.checar(leito(mudar)))

    def test_texto_em_string_nao_vira_letras(self):
        def mudar(l):
            _sem_tev(l); l["conduta"] = "4. Profilaxias: TEV contraindicada (plaquetopenia)."
        self.assertEqual(C.checar(leito(mudar)), [])

    def test_suspensos_por_oracao(self):
        casos = {
            "1. Infeccioso: suspendo azitromicina e mantenho Tazocin (D3).": {"azitromicina"},
            "- Tazocin mantido e azitromicina suspensa.": {"azitromicina"},
            "- Suspender dipirona e iniciar paracetamol 750 mg": {"dipirona"},
            "- Não suspender enoxaparina.": set(),
            "- Se sangramento, suspender enoxaparina.": set(),
            "- Avaliar suspensão do pantoprazol amanhã.": set(),
            "- Azitromicina: suspensa": {"azitromicina"},
            "- Azitromicina (D5): SUSPENSA.": {"azitromicina"},
            "- Suspensos: azitromicina, claritromicina.": {"azitromicina", "claritromicina"},
        }
        for linha, esperado in casos.items():
            self.assertEqual(C.suspensos_no_plano([linha]), esperado, linha)

    def test_item_suspenso_nao_conta_como_prescrito(self):
        def rotulo(l):
            l["alergia"] = "Dipirona"; l["ficha"]["sistemas"].append(["SUSPENSAS", ["Dipirona 1 g EV"]])
        self.assertEqual(C.checar(leito(rotulo)), [])
        def inline(l):
            l["alergia"] = "Dipirona"; l["ficha"]["sistemas"].append(["ANALGESIA", ["**Dipirona — SUSPENSA**"]])
        self.assertEqual(C.checar(leito(inline)), [])
        def enoxa(l):
            _sem_tev(l); l["terapias"].append("HEMATO: Enoxaparina suspensa por plaquetopenia.")
        self.assertTrue(any("sem profilaxia de TEV" in a for a in C.checar(leito(enoxa))))

    def test_ficha_fora_do_formato_nao_quebra(self):
        self.assertIsInstance(C.checar(leito(lambda l: l["ficha"].__setitem__("sistemas", {"TGI": ["x"]}))), list)
        self.assertIsInstance(C.checar(leito(lambda l: l["ficha"].__setitem__("sistemas", [[None, ["x"]]]))), list)


class RevisaoDe21Out(unittest.TestCase):
    """Achados da revisão adversarial final (21/10/2026)."""

    def test_forma_farmaceutica_suspensao_continua_prescrita(self):
        def mudar(l):
            l["alergia"] = "Sulfa"; l["terapias"].append("ATB: Bactrim suspensão oral 20 ml 12/12h")
        self.assertTrue(any("sulfametoxazol prescrito" in a for a in C.checar(leito(mudar))))
        self.assertFalse(C.suspenso("Bactrim suspensão oral"))
        self.assertEqual(C.prescritas_em("Bactrim 800/160 mg · Azitromicina suspensa"), ["sulfametoxazol"])
        self.assertTrue(C.suspenso("Azitromicina SUSPENSA"))

    def test_suspender_com_condicao_depois_nao_e_suspensao(self):
        self.assertEqual(C.suspensos_no_plano(["- Suspender enoxaparina se plaquetas < 50.000"]), set())
        self.assertEqual(C.suspensos_no_plano(["- Caso piore, suspender azitromicina"]), set())
        self.assertEqual(C.suspensos_no_plano(["- Suspender Clexane 12 h antes da traqueostomia"]), set())

    def test_tev_sem_contraindicacao_nao_dispensa_o_alerta(self):
        def mudar(l):
            _sem_tev(l); l["conduta"] = ["4. Profilaxias: TEV sem contraindicação; LAMG: Pantoprazol"]
        self.assertTrue(any("sem profilaxia de TEV" in a for a in C.checar(leito(mudar))))

    def test_heparina_de_selo_nao_e_profilaxia(self):
        def mudar(l):
            _sem_tev(l); l["terapias"].append("RENAL: Heparina 5.000 UI no selo do cateter de HD")
        self.assertTrue(any("sem profilaxia de TEV" in a for a in C.checar(leito(mudar))))

    def test_justificativa_na_oracao_que_prescreve_nao_vale(self):
        def mudar(l):
            _sem_tev(l); l["conduta"] = ["4. Profilaxias: TEV: Enoxaparina 40 mg/dia, baixo risco"]
        self.assertTrue(any("sem profilaxia de TEV" in a for a in C.checar(leito(mudar))))

    def test_aliases_de_uti(self):
        for alergia, droga, generico in (("Penicilina", "Pip/tazo 4,5 g EV 6/6h", "piperacilina"),
                                         ("Penicilina", "Amox/clav 875 mg VO", "amoxicilina"),
                                         ("Metronidazol", "Flagyl 500 mg EV 8/8h", "metronidazol"),
                                         ("Clindamicina", "Dalacin 600 mg EV", "clindamicina")):
            def mudar(l, a=alergia, d=droga):
                l["alergia"] = a; l["terapias"].append("ATB: " + d)
            self.assertTrue(any(f"{generico} prescrito" in a for a in C.checar(leito(mudar))), droga)

    def test_lista_depois_do_verbo_e_plural_antes(self):
        casos = {
            "1. Infeccioso: suspendo azitromicina e claritromicina; mantenho Tazocin.": {"azitromicina",
                                                                                      "claritromicina"},
            "- Suspender: dipirona, cetoprofeno e tramadol.": {"dipirona", "cetoprofeno", "tramadol"},
            "- Azitromicina e claritromicina suspensas.": {"azitromicina", "claritromicina"},
            "- Suspendo azitromicina 500 mg EV e vancomicina (D5), mantenho meropenem": {"azitromicina",
                                                                                        "vancomicina"},
            "- Azitromicina suspensa e Tazocin mantido": {"azitromicina"},
        }
        for linha, esperado in casos.items():
            self.assertEqual(C.suspensos_no_plano([linha]), esperado, linha)

    def test_alergia_escrita_com_nao(self):
        for alergia, alerta in (("Não tolera dipirona", True), ("Não pode usar dipirona", True),
                                ("Não há alergias conhecidas", False), ("Sem alergias conhecidas", False)):
            def mudar(l, a=alergia):
                l["alergia"] = a; l["terapias"].append("Dipirona 1 g EV 6/6 h")
            self.assertEqual(any("dipirona prescrito" in a for a in C.checar(leito(mudar))), alerta, alergia)

    def test_abreviacoes_de_alergia_e_de_droga(self):
        for alergia, droga, generico in (("PNC", "Tazocin 4,5 g EV", "piperacilina"),
                                         ("AINH", "Cetoprofeno 100 mg EV", "cetoprofeno"),
                                         ("Sulfa", "SMX-TMP 800/160 mg VO", "sulfametoxazol"),
                                         ("Cefalosporinas", "Ceftriaxone 2 g EV", "ceftriaxona"),
                                         ("Opioides", "Fentanest 50 mcg/h", "fentanil"),
                                         ("Penicilina", "Pipetazo 4,5 g EV", "piperacilina")):
            def mudar(l, a=alergia, d=droga):
                l["alergia"] = a; l["terapias"].append(d)
            self.assertTrue(any(f"{generico} prescrito" in a for a in C.checar(leito(mudar))), droga)

    def test_alergia_com_reacao_entre_parenteses_ou_travessao(self):
        for alergia in ("Dipirona (urticária).", "Dipirona - anafilaxia"):
            def mudar(l, a=alergia):
                l["alergia"] = a; l["terapias"].append("Dipirona 1 g EV 6/6 h")
            self.assertTrue(any("dipirona prescrito" in a for a in C.checar(leito(mudar))), alergia)


if __name__ == "__main__":
    unittest.main()


class AcmEAPrincipioSuspenso(unittest.TestCase):
    """21/11/2026: ACM = a critério médico = a princípio suspenso. Clexane prescrito + Xarelto ACM não são 2
    anticoagulantes; anticoagulante ACM não é profilaxia de TEV; mas alergia continua valendo (pode ser dado)."""

    def com(self, mudar):
        return "\n".join(C.checar(leito(mudar)))

    def test_anticoagulante_acm_nao_duplica(self):
        def mudar(l):
            l["ficha"]["sistemas"].append(["PROFILAXIA", ["Clexane (enoxaparina) 40 mg SC 1x/dia"]])
            l["ficha"]["sistemas"].append(["ACM", ["Xarelto (rivaroxabana) 20 mg VO"]])
        self.assertNotIn("dois anticoagulante", self.com(mudar))

    def test_acm_escrito_no_item_tambem_vale(self):
        def mudar(l):
            l["ficha"]["sistemas"].append(["PROFILAXIA", ["Clexane (enoxaparina) 40 mg SC 1x/dia"]])
            l["ficha"]["sistemas"].append(["CV", ["Xarelto (rivaroxabana) 20 mg VO ACM"]])
        self.assertNotIn("dois anticoagulante", self.com(mudar))

    def test_anticoagulante_so_acm_nao_e_profilaxia(self):
        def mudar(l):
            l["ficha"]["sistemas"] = [x for x in l["ficha"]["sistemas"] if x[0].upper() != "PROFILAXIA"]
            l["ficha"]["sistemas"].append(["ACM", ["Clexane (enoxaparina) 40 mg SC"]])
            l["terapias"] = [t for t in l["terapias"] if "noxaparina" not in t.lower() and "clexane" not in t.lower()]
            l["conduta"] = [c for c in l["conduta"] if "TEV" not in c]
        self.assertIn("sem profilaxia de TEV", self.com(mudar))

    def test_alergia_vale_para_item_acm(self):
        def mudar(l):
            l["alergia"] = "Dipirona"
            l["ficha"]["sistemas"].append(["ACM", ["Novalgina (dipirona) 1 g EV"]])
        self.assertIn("alergia a Dipirona e dipirona prescrito", self.com(mudar))


class CondicaoNoItem(unittest.TestCase):
    """28/11/2026: "Tramal ... se dor refratária à dipirona" contava como dipirona: alerta falso de duplicidade."""

    def com(self, itens):
        return "\n".join(C.checar(leito(lambda l: l["ficha"]["sistemas"].append(["ANALGESIA", itens]))))

    def test_droga_citada_na_condicao_nao_duplica(self):
        al = self.com(["Novalgina (dipirona) 1 g EV 6/6 h se dor ou febre",
                       "Tramal (tramadol) 100 mg EV 8/8 h se dor refratária à dipirona"])
        self.assertNotIn("dipirona aparece em", al)

    def test_duplicidade_de_verdade_continua(self):
        self.assertIn("dipirona aparece em 2 itens", self.com(["Novalgina (dipirona) 1 g EV 6/6 h", "Dipirona 1 g EV SN"]))

