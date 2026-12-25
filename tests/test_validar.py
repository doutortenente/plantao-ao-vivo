# -*- coding: utf-8 -*-
"""Testes do gerador/validar.py. Rodar: python3 -m unittest discover -s tests"""
import copy
import json
import sys
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "gerador"))
import validar as V  # noqa: E402

EXEMPLO = json.loads((RAIZ / "gerador" / "exemplo" / "plantao-exemplo.json").read_text(encoding="utf-8"))


def com(mudar):
    dados = copy.deepcopy(EXEMPLO)
    mudar(dados["leitos"][0], dados)
    return V.validar(dados)


def aviso_da_lista(caso):
    """O aviso que o caso de tests/fixtures/suporte-casos.json pede: `historia` ou `plano` trazem o trecho citado."""
    if "historia" in caso:
        return [f"L99: `sup_o2` com história (\"{caso['historia']}\"): o campo leva só o suporte atual com os parâmetros; a "
                f"história vai em Evolução / Eventos: {caso['texto']}"]
    if "plano" in caso:
        return [f"L99: `sup_o2` com plano ou negação de tubo (\"{caso['plano']}\"): o campo leva só o suporte atual com os "
                f"parâmetros; o plano vai no Plano: {caso['texto']}"]
    return []


class Validar(unittest.TestCase):
    def test_exemplo_passa_limpo(self):
        self.assertEqual(V.validar(EXEMPLO), ([], []))

    def test_plantao_cru_e_preparado_dao_o_mesmo(self):
        cru = copy.deepcopy(EXEMPLO)
        leito = cru["leitos"][0]
        del leito["dia_uti"]  # sai de `admissao_uti`
        leito["laboratorio"] = "\n".join(leito["laboratorio"])  # texto com quebras de linha vale como lista
        leito["conduta"][1] += " (revisar)"
        preparado, _ = V.motor.preparar(cru)
        erros, avisos = V.validar(cru)
        self.assertEqual(erros, ["L99: \"(revisar)\" em `conduta`: dúvida vai para o Conferir, nunca para o bloco"])
        self.assertEqual(V.validar(preparado), (erros, avisos))
        self.assertNotIn("dia_uti", leito)  # validar não altera o plantão que recebe

    def test_campo_obrigatorio(self):
        erros, _ = com(lambda l, d: (l["ficha"].pop("lab"), l.pop("alergia"), d["meta"].pop("data_prescricao")))
        for campo in ("L99: falta `ficha.lab`", "L99: falta `alergia`", "meta: falta `data_prescricao`"):
            self.assertTrue(any(e.startswith(campo) for e in erros), (campo, erros))
        self.assertEqual(com(lambda l, d: l.pop("hd"))[0], ["L99: falta `hd` (ou `ficha.hd`)"])

    def test_data_do_plantao_fora_do_calendario_e_erro(self):
        for data in ("31/02/2026", "29/02/2026", "31/04/2026"):
            with self.subTest(data):
                erros, _ = com(lambda l, d: d["meta"].__setitem__("data", data))
                self.assertEqual(erros, [f"meta: `data` ({data}) não existe no calendário"])
        self.assertEqual(com(lambda l, d: d["meta"].__setitem__("data", "29/02/2028"))[0], [])

    def test_alergia_divergente_e_erro(self):
        # o exemplo antigo: alergia a dipirona no leito, "nega" na ficha e Novalgina prescrita
        erros, _ = com(lambda l, d: l["ficha"].__setitem__("alergia", "nega"))
        self.assertTrue(any("alergia diverge" in e for e in erros))

    def test_diagnostico_no_leito_e_erro(self):
        erros, _ = com(lambda l, d: l.__setitem__("diagnostico", "PAC"))
        self.assertTrue(any("`diagnostico` está fora do contrato: o nome é `hd`" in e for e in erros), erros)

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
        for nome in ("Tazocin", "Azitromicina"):
            self.assertIn(f"{nome} está em `uso.antibioticos` e fora da linha ATB da ficha", txt)
        self.assertIn("ATB da ficha fora de `uso.antibioticos`: Rocefin (ceftriaxona) 2 g EV", txt)

    def test_generico_entre_parenteses_conta_como_mesmo_atb(self):
        _, avisos = com(lambda l, d: l["uso"]["antibioticos"][0].__setitem__("nome", "Piperacilina + tazobactam"))
        self.assertEqual(avisos, [])

    def test_item_de_balanco_desconhecido_e_erro(self):
        erros, _ = com(lambda l, d: l["ganhos"].append({"nome": "xpto", "ml": 300}))
        self.assertTrue(any("\"xpto\" fora do dicionário" in e for e in erros))

    def test_revisar_e_erro(self):
        erros, _ = com(lambda l, d: l["terapias"].append("CV: nora 5 ml/h (revisar)"))
        self.assertTrue(any("(revisar)" in e for e in erros))

    def gaso(self, rotulo):
        """(erros, avisos) do exemplo com este rótulo na linha da gasometria."""
        return com(lambda l, d: l["laboratorio"].__setitem__(-1, f"{rotulo} pH 7,31 / pO2 78 / Lactato 3,1"))

    def test_gaso_fora_da_forma_e_erro(self):  # 05/12/2026: a hora da coleta não sai da linha Gaso
        for rotulo in ("Gaso:", "Gaso A:", "Gaso (arterial):", "Gasometria arterial:", "GASO:", "Gaso arterial:",
                       "Gaso arterial (01/01):", "Gaso A (01/01 05:40):", "Gasometria arterial (01/01 05:40):",
                       "Gaso arterial 01/01 05:40:", "Gaso mista (01/01 05:40):", "GasoA:", "GasoV (01/01):", "- Gaso:",
                       "- Gaso arterial (01/01 05:40):", "Gasoarterial (01/01 05:40):"):
            with self.subTest(rotulo):
                erros, _ = self.gaso(rotulo)
                self.assertEqual(len(erros), 1, erros)
                self.assertIn("linha de gasometria fora da forma \"Gaso <arterial|venosa> (<dd/mm hh:mm>): …\"", erros[0])

    def test_gaso_na_forma_passa_e_sem_o_tipo_avisa(self):
        for rotulo in ("Gaso arterial (01/01 05:40):", "Gaso venosa (01/01 05:40):"):
            with self.subTest(rotulo):
                self.assertEqual(self.gaso(rotulo), ([], []))
        for rotulo in ("Gaso arterial (01/01 ?):", "Gaso venosa (?):"):  # o leitor escreve "?" sem a hora no laudo
            with self.subTest(rotulo):
                self.assertEqual(self.gaso(rotulo)[0], [])
        erros, avisos = self.gaso("Gaso (01/01 05:40):")
        self.assertEqual(erros, [])
        self.assertTrue(any("gasometria sem o tipo" in a for a in avisos), avisos)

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

    def test_barra_vertical_em_texto_livre_avisa_o_campo(self):  # não cria célula na grade da ficha
        casos = {"dieta": "SNE | água: 200 ml 6/6 h", "sup_o2": "cateter | 3 L/min",
                 "outros_balanco": ["PVC: 8 | SF 0,9%: 20 ml/h", "UF programada: 2.000 ml | 4 h"]}
        for campo, valor in casos.items():
            erros, avisos = com(lambda l, d: l.__setitem__(campo, valor))
            self.assertEqual(erros, [])
            self.assertEqual(len(avisos), 1, avisos)  # um por campo, mesmo com duas linhas
            self.assertIn(f"L99: `{campo}` com \" | \"", avisos[0])

    def test_suporte_com_historia_avisa_e_pede_so_o_atual(self):
        for sup, trecho in (("extubado 27/12 em VNI, re-IOT 28/12", "extubado"), ("VNI, reintubado", "reintubado"),
                            ("VM por TOT, re-IOT", "re-IOT"), ("macro 5 L/min, decanulado", "decanulado"),
                            ("IOT, quase autoextubação", "autoextubação"), ("VNI, optou-se por intubar", "intubar"),
                            ("cateter 2 L/min, saiu da VM", "saiu da"), ("VNI, intubamos", "intubamos"), ("VM desde 5/1", "desde"),
                            ("CNAF, voltou para VNI", "voltou"), ("VNI ontem, cateter 2 L/min", "ontem"),
                            ("cateter 2 L/min, IOT prévia", "prévia"), ("VNI desde 14/08", "desde"), ("VNI em 14/08", "14/08"),
                            ("VNI 14/08 a 16/08", "16/08"), ("PSV 10, 14/08", "14/08"), ("cateter 2 L/min, IOT por 5 dias", "5 dias")):
            with self.subTest(sup):
                erros, avisos = com(lambda l, d: l.__setitem__("sup_o2", sup))
                self.assertEqual(erros, [])
                self.assertEqual(avisos, [
                    f"L99: `sup_o2` com história (\"{trecho}\"): o campo leva só o suporte atual com os parâmetros; a "
                    f"história vai em Evolução / Eventos: {sup}"])

    def test_lista_do_suporte_so_avisa_a_historia_e_o_plano(self):
        casos = json.loads((RAIZ / "tests" / "fixtures" / "suporte-casos.json").read_text(encoding="utf-8"))
        for caso in casos:
            with self.subTest(caso["texto"]):
                erros, avisos = com(lambda l, d: l.__setitem__("sup_o2", caso["texto"]))
                ilegivel = [f"L99: \"?\" em `sup_o2`: {caso['texto']}"] if "?" in caso["texto"] else []
                self.assertEqual((erros, avisos), ([], ilegivel + aviso_da_lista(caso)))

    def test_tubo_em_uso_nao_e_plano(self):
        for sup in ("não colaborativo em IOT", "sem sedação em IOT", "se adapta bem à VM", "paciente se mantém em VM",
                    "segue se adaptando à VM", "VM se adaptando bem", "VNI se necessário durante o dia, VM à noite",
                    "ventilação mecânica não invasiva se necessário", "VNI, se necessário durante o dia, VM à noite",
                    "aguardando em VM", "desmame programado em VM", "VM, se piora, prona", "IOT, se TRE ok",
                    "VM, se dessaturar aumentar PEEP", "se mantém bem acoplado e confortável, VM"):
            with self.subTest(sup):
                self.assertEqual(com(lambda l, d: l.__setitem__("sup_o2", sup)), ([], []))

    def test_o_contrato_diz_o_que_vai_no_suporte(self):
        texto = V.contrato.carregar()["$defs"]["leito"]["properties"]["sup_o2"]["description"]
        self.assertEqual(texto, "Só o suporte atual com os parâmetros, sem história (`docs/BRIEFING.md`, parte 7).")
        self.assertIn(f"| `sup_o2` | texto |  | {texto} |",
                      (RAIZ / "gerador" / "schema-plantao.md").read_text(encoding="utf-8"))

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

    def test_profilaxias_fora_do_fim_do_plano_avisa(self):
        _, avisos = com(lambda l, d: l["conduta"].append("5. Social: visita."))
        self.assertEqual(avisos, ["L99: o último item do plano tem de ser Profilaxias (TEV, LAMG, cabeceira); está "
                                  "\"5. Social: visita.\""])


class ContratoVersao2(unittest.TestCase):
    """Regras de conteúdo dos blocos fixos: o que entra errado na fronteira sai errado na evolução."""

    def erros(self, mudar):
        return com(mudar)[0]

    def test_contrato_antigo_para_na_estrutura(self):
        erros, avisos = com(lambda l, d: (d["meta"].pop("contrato"), l.__setitem__("dispositivos", "CVC VJID 01/01"),
                                          l["impressao"].append("IRA ↑")))
        self.assertIn("o contrato do JSON mudou", erros[0])
        self.assertTrue(any("`dispositivos` tem de ser lista" in e for e in erros), erros)
        self.assertEqual(avisos, [])  # o conteúdo só se confere com a estrutura certa

    def test_json_que_nao_e_plantao_nao_quebra(self):
        for dados in (None, [], {}, {"meta": 1, "leitos": 2}, {"meta": {"contrato": 2}, "leitos": [None]}):
            with self.subTest(dados):
                self.assertTrue(V.validar(dados)[0])

    def test_falta_dispositivo_de_base(self):
        for i, nome in enumerate(("IOT", "CVC", "Cateter arterial", "SVD", "SNE, SNG ou SNE/SNG")):
            with self.subTest(nome):
                [erro] = self.erros(lambda l, d: l["dispositivos"].pop(i))
                self.assertIn(f"falta {nome} em `dispositivos`", erro)

    def test_sonda_e_linha_livre_contam_como_base(self):
        for troca in ({"nome": "SNG", "inicio": "30/12/25"}, {"nome": "SNE/SNG"}, "SNE - Sim. (30/12/25 - Atual)"):
            with self.subTest(troca):
                self.assertEqual(com(lambda l, d: l["dispositivos"].__setitem__(4, troca)), ([], []))
        [erro] = self.erros(lambda l, d: l["dispositivos"].__setitem__(4, "Outros - SNE em casa"))
        self.assertIn("falta SNE", erro)

    def test_inicio_sem_ano_so_no_retirado(self):
        self.assertEqual(self.erros(lambda l, d: l["dispositivos"][3].update(inicio="28/12", fim="30/12/25")), [])
        [erro] = self.erros(lambda l, d: l["dispositivos"][3].update(inicio="28/12"))
        self.assertIn("SVD com início 28/12 sem o ano", erro)

    def test_nao_no_uso_e_erro(self):  # sem uso = lista vazia
        for campo in ("dva", "sedacao"):
            for item in ("Não (desligada às 08 h)", "Não", "nao.", "- Não"):
                with self.subTest(campo=campo, item=item):
                    self.assertEqual(self.erros(lambda l, d: l["uso"].__setitem__(campo, [item])),
                                     [f"L99: `uso.{campo}` com \"{item}\": sem uso = lista vazia; o motor escreve \"Não.\""])
        [erro] = self.erros(lambda l, d: l["uso"]["antibioticos"][0].__setitem__("nome", "Não"))
        self.assertIn("`uso.antibioticos` com \"Não\": sem uso = lista vazia", erro)

    def test_dose_no_uso_e_erro(self):
        for nome in ("Tazocin 4,5 g", "Tazocin EV", "Tazocin 6/6 h", "Tazocin 8/8h", "Tazocin 1x/dia", "Tazocin VO",
                     "Tazocin SC", "Tazocin 500.000 UI", "Meronem 1 grama", "Meronem 2 gramas", "Tazocin ev", "Tazocin vo",
                     "Tazocin iv", "Tazocin de 12 em 12 h", "Tazocin 12 em 12h", "Meropenem 1 gr", "Meropenem 1gr",
                     "Vanco a cada 12 h", "Vanco a cada 12 horas", "Tazocin q8h", "Tazocin Q 8 h", "Meropenem 3x ao dia",
                     "Meropenem 3 x por dia", "Meropenem 3 vezes ao dia"):
            with self.subTest(nome):
                [erro] = self.erros(lambda l, d: l["uso"]["antibioticos"][0].__setitem__("nome", nome))
                self.assertIn(f"`uso.antibioticos` com dose, via ou intervalo (\"{nome}\")", erro)
        for campo, valor in (("dva", ["Noradrenalina 0,05 mcg/kg/min"]), ("sedacao", ["Propofol 10 ml/h"]),
                             ("antibioticos_previos", [{"nome": "Ceftriaxona 2 g", "inicio": "28/12/25",
                                                        "fim": "30/12/25"}])):
            with self.subTest(campo):
                [erro] = self.erros(lambda l, d: l["uso"].__setitem__(campo, valor))
                self.assertIn(f"`uso.{campo}` com dose", erro)

    def test_nome_composto_e_hemocomponente_passam(self):
        def mudar(l, d):
            l["uso"]["sedacao"] = ["Dexmedetomidina", "Cetamina S"]
            l["infusoes_continuas"].append({"droga": "Precedex", "ampolas": 2, "diluente_ml": 96, "ml_h": 5})
            l["uso"]["antibioticos_previos"] = [{"nome": "Polimixina B", "inicio": "28/12/25", "fim": "28/12/25"}]
            l["uso"]["hemocomponentes"] = [{"item": "02CH", "data": "31/12/25"}, {"item": "300 ml de PFC",
                                                                                "data": "31/12/25"}]
        self.assertEqual(com(mudar), ([], []))

    def test_peso_e_alergia_dentro_dos_textos_fixos_e_erro(self):
        casos = (("historia", "Peso: 70 kg | Altura: 172 cm", "`peso_kg` e `altura_cm`"),
                 ("antecedentes", "Peso aprox.: 70kg.", "`peso_kg` e `altura_cm`"),
                 ("antecedentes", "Composição corporal: Altura 170 cm | Peso 80 kg", "`peso_kg` e `altura_cm`"),
                 ("antecedentes", "AP: HAS | Altura: 172 cm", "`peso_kg` e `altura_cm`"),
                 ("muc", "Alergias: Dipirona", "`alergia`"), ("muc", "MUC: AAS. // ALERGIAS: Nega", "`alergia`"),
                 ("historia", "- Alergia: nega", "`alergia`"),
                 # com qualificador antes dos dois-pontos
                 ("antecedentes", "Alergias medicamentosas: Nega", "`alergia`"),
                 ("muc", "Alergias conhecidas: Nega", "`alergia`"),
                 ("historia", "Alergia medicamentosa: Dipirona", "`alergia`"),
                 ("antecedentes", "AP: HAS | Alergias (medicamentosas): Nega", "`alergia`"),
                 ("antecedentes", "Alergia a dipirona: urticária", "`alergia`"),
                 # com ponto de abreviatura no rótulo
                 ("antecedentes", "Alergias (med.): Nega", "`alergia`"),
                 ("muc", "Alergia med.: Dipirona", "`alergia`"),
                 ("historia", "Alergias med. conhecidas: Nega", "`alergia`"),
                 ("antecedentes", "AP: HAS | Alergias (med. e alim.) ref.: Nega", "`alergia`"),
                 ("historia", "Peso estimado: 70 kg", "`peso_kg` e `altura_cm`"),
                 ("antecedentes", "Peso atual: 70 kg", "`peso_kg` e `altura_cm`"),
                 ("muc", "Peso (aprox.): 70kg", "`peso_kg` e `altura_cm`"),
                 ("muc", "Peso atual (estimado): 70 kg", "`peso_kg` e `altura_cm`"),
                 ("antecedentes", "AP: HAS // Altura referida: 1,70 m", "`peso_kg` e `altura_cm`"))
        for campo, linha, destino in casos:
            with self.subTest(linha):
                [erro] = self.erros(lambda l, d: l[campo].append(linha))
                self.assertIn(f"`{campo}` com linha de ", erro)
                self.assertIn(f"em {destino}", erro)
        for linha in ("HMA: perda de peso há 3 meses; nega alergias.", "Peso habitual: 80 kg há 3 meses",
                      "Peso (habitual): 80 kg", "Altura da queda: 2 m.",
                      "Alergia respiratória na infância. Internação em 2019: pneumonia.",
                      "Alergia na infância (rinite). Internação em 2019: pneumonia.",
                      "Alergia na infância. Internação (2019): pneumonia.",
                      "Alergia respiratória na infância // Internação em 2019: pneumonia."):
            with self.subTest(linha):
                self.assertEqual(com(lambda l, d: l["historia"].append(linha)), ([], []))

    def test_sigla_com_grafia_errada_e_erro(self):
        for campo, texto, sigla in (("impressao", "LRA KADIGO I: em melhora.", "KDIGO"),
                                    ("problemas", "LRA KDGO I", "KDIGO"), ("conduta", "- kadigo 2: dose renal;", "KDIGO"),
                                    ("historia", "HMA: NIHS 12 na chegada.", "NIHSS"),
                                    ("antecedentes", "AP: APACHI II 20.", "APACHE")):
            with self.subTest(texto):
                erros = self.erros(lambda l, d: l[campo].insert(0, texto))
                self.assertEqual(len(erros), 1, erros)
                self.assertIn(f"em `{campo}`", erros[0])
                self.assertIn(f"a sigla é {sigla}", erros[0])
        self.assertEqual(self.erros(lambda l, d: l["ficha"].__setitem__("exames", ["LRA KADIGO I"]))[0],
                         "L99: \"KADIGO\" em `ficha`: a sigla é KDIGO")
        for texto in ("HMA: digo que NIHSS 12, APACHE II 20 e KDIGO 2.", "HMA: ferido por rifle."):
            with self.subTest(texto):
                self.assertEqual(self.erros(lambda l, d: l["historia"].append(texto)), [])

    def test_dva_em_bomba_e_no_uso_andam_juntas(self):
        _, avisos = com(lambda l, d: l["uso"].__setitem__("dva", []))
        self.assertEqual(avisos, ["L99: Noradrenalina em `infusoes_continuas` e `uso.dva` vazio: a evolução sai com "
                                  "\"Drogas Vasoativas: Não.\""])
        _, avisos = com(lambda l, d: l.pop("infusoes_continuas"))
        self.assertEqual(avisos, ["L99: Noradrenalina em `uso.dva` sem droga vasoativa em `infusoes_continuas`: a "
                                  "evolução sai sem a dose"])
        sedacao = [{"droga": "Dormonid", "ampolas": 3, "diluente_ml": 120, "ml_h": 4}]  # não é droga vasoativa
        _, avisos = com(lambda l, d: (l["uso"].update(dva=[], sedacao=["Midazolam"]),
                                      l.__setitem__("infusoes_continuas", sedacao)))
        self.assertEqual(avisos, [])

    def test_sedacao_em_bomba_e_no_uso_andam_juntas(self):
        propofol = {"droga": "Propofol", "ampolas": 5, "volume_final_ml": 0, "ml_h": 10}
        _, avisos = com(lambda l, d: l["infusoes_continuas"].append(propofol))
        self.assertEqual(avisos, ["L99: Propofol em `infusoes_continuas` e `uso.sedacao` vazio: a evolução sai com "
                                  "\"Sedação: Não.\""])
        _, avisos = com(lambda l, d: l["uso"].__setitem__("sedacao", ["Propofol"]))
        self.assertEqual(avisos, ["L99: Propofol em `uso.sedacao` sem sedação em `infusoes_continuas`: a evolução sai "
                                  "sem a dose"])
        rocuronio = {"droga": "Esmeron", "ampolas": 2, "diluente_ml": 90, "ml_h": 5}  # bloqueador não é sedação
        self.assertEqual(com(lambda l, d: l["infusoes_continuas"].append(rocuronio)), ([], []))

    def test_droga_de_bomba_so_no_balanco_avisa(self):  # a evolução sairia sem a linha dela em Infusões
        for nome, droga in (("EV NORA", "Noradrenalina"), ("Noradrenalina", "Noradrenalina"), ("Dormonid EV", "Midazolam")):
            with self.subTest(nome):
                def mudar(l, d):
                    l["uso"]["dva"] = []
                    l["infusoes_continuas"] = []
                    l["ganhos"].append({"nome": nome, "serie": {"07": 5}})
                erros, avisos = com(mudar)
                self.assertEqual(erros, [])
                self.assertEqual(avisos, [f"L99: {droga} em `ganhos` (\"{nome}\") e fora de `infusoes_continuas`: a "
                                          "evolução sai sem a dose"])
        self.assertEqual(com(lambda l, d: l["ganhos"].append({"nome": "EV NORA", "serie": {"07": 0, "13": 5, "21": 3}})),
                         ([], []))

    def test_bomba_repetida_a_mao_nos_sistemas_da_ficha(self):
        def item(rotulo, texto):
            return com(lambda l, d: l["ficha"]["sistemas"].append([rotulo, [texto]]))[0]
        for texto in ("Noradrenalina 4 amp 0,1 mcg/kg/min", "Hyponor 4 amp + SG 234 ml EV em BIC", "Nora 5ml/h",
                      "Noradrenalina EV contínua"):
            with self.subTest(texto):
                [erro] = item("CV", texto)
                self.assertIn("`ficha.sistemas` linha CV repete Noradrenalina de `infusoes_continuas`", erro)
        for rotulo, texto in (("ACM", "Noradrenalina 5 ml/h"), ("SUSPENSOS", "Noradrenalina 5 ml/h"),
                              ("CV", "Noradrenalina em BIC sem uso"), ("CV", "Noradrenalina 1 amp EV em bolus")):
            with self.subTest(rotulo=rotulo, texto=texto):  # a ficha leva a prescrição inteira
                self.assertEqual(item(rotulo, texto), [])

    def test_droga_de_bomba_so_citada_nos_sistemas_passa(self):  # tirar o item apagaria a hidrocortisona da ficha
        def item(texto):
            return com(lambda l, d: l["ficha"]["sistemas"].append(["CV", [texto]]))[0]
        for texto in ("Hidrocortisona 50 mg EV 6/6h se noradrenalina >= 0,25 mcg/kg/min",
                      "Iniciar vasopressina se nora > 0,25 mcg/kg/min", "Desmame de noradrenalina em BIC se PAM > 65",
                      "Noradrenalina > 0,25 mcg/kg/min: iniciar hidrocortisona 50 mg 6/6h",
                      "Noradrenalina se PAM < 65: 5 ml/h", "Noradrenalina: desmamar 1 ml/h a cada 2 h",
                      "Vasopressina 0,03 UI/min associada à noradrenalina em BIC",
                      "Noradrenalina 1 amp em bolus até a vasopressina em BIC"):
            with self.subTest(texto):
                self.assertEqual(item(texto), [])
        for texto in ("SF 0,9% 234 ml + Noradrenalina 4 amp EV em BIC", "1. Hemitartarato de noradrenalina 16 mg 5 ml/h",
                      "Hyponor (noradrenalina) 4 amp EV em BIC", "BIC: noradrenalina 4 amp",
                      "Noradrenalina 4 amp em BIC, titular se PAM < 65"):
            with self.subTest(texto):  # a própria prescrição da bomba
                self.assertEqual(len(item(texto)), 1)

    def test_bomba_repetida_em_outros_balanco(self):
        self.assertEqual(com(lambda l, d: l.__setitem__("outros_balanco", ["Noradrenalina ACM"])), ([], []))
        [erro] = com(lambda l, d: l.__setitem__("outros_balanco", ["Noradrenalina 5 ml/h"]))[0]
        self.assertIn("`outros_balanco` repete Noradrenalina", erro)

    def test_parte_sem_conteudo_avisa(self):  # a seção some da evolução com o título
        _, avisos = com(lambda l, d: l.update(exame_fisico=[], impressao=[" "], conduta=""))
        self.assertEqual(avisos, ["L99: sem `exame_fisico`, `impressao` e `conduta`: a evolução sai sem essas partes"])
        _, avisos = com(lambda l, d: l.pop("laboratorio"))
        self.assertEqual(avisos, ["L99: sem `laboratorio`: a evolução sai sem essa parte"])

    def test_atb_da_ficha_que_nao_corre_nao_cobra_o_uso(self):
        _, avisos = com(lambda l, d: l["ficha"]["infusoes"][0][1].append("Meronem (meropenem) 1 g EV ACM"))
        self.assertFalse(any("uso.antibioticos" in a for a in avisos), avisos)

    def test_exame_sem_data_avisa(self):
        for linha, avisa in (("- TC de crânio: sem sangramento.", True), ("- TC de crânio (30/12): normal.", False),
                             ("- TC de crânio (30/12/25, externa): normal.", False), ("Exames Externos:", False),
                             ("=> Demais achados: não.", False), ("- TC (sem contraste): normal.", True)):
            with self.subTest(linha):
                _, avisos = com(lambda l, d: l["exames_complementares"].append(linha))
                self.assertEqual(any("sem a data entre parênteses" in a for a in avisos), avisa, avisos)

    def test_data_ilegivel_avisa_com_o_nome(self):
        def mudar(l, d):
            l["dispositivos"][1]["inicio"] = "?"
            l["uso"]["antibioticos_previos"] = [{"nome": "Ceftriaxona", "inicio": "?", "fim": "30/12/25"}]
            l["fontes"]["blocos_fixos"]["data"] = "?"
        erros, avisos = com(mudar)
        self.assertEqual(erros, [])
        self.assertEqual(avisos, ["L99: \"?\" em `dispositivos`: CVC (inicio)",
                                  "L99: \"?\" em `uso`: Ceftriaxona (inicio)",
                                  "L99: \"?\" em `fontes`: evolução (data)"])

    def test_disp_da_ficha_diferente_dos_presentes_avisa(self):
        presentes = "CVC VJID 01/01  ·  Cateter arterial radial E 01/01  ·  SVD 30/12  ·  SNE 30/12"
        self.assertEqual(com(lambda l, d: l["ficha"].__setitem__("disp", presentes)), ([], []))
        _, avisos = com(lambda l, d: l["ficha"].__setitem__("disp", "TQT 06/10"))
        self.assertTrue(any("dispositivos diverge" in a for a in avisos), avisos)

    def test_paciente_sem_dispositivo_nenhum_passa(self):
        def mudar(l, d):
            l["dispositivos"] = [{"nome": n} for n in ("IOT", "CVC", "Cateter arterial", "SVD", "SNE/SNG")]
        self.assertEqual(com(mudar), ([], []))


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
                              (lambda l, d: l["ficha"]["sistemas"].append(["SN", "Zofran 8 mg EV"]),
                               "`ficha.sistemas[4][1]` tem de ser lista de textos"),
                              (lambda l, d: l["ficha"].__setitem__("sistemas", {"TGI": ["x"]}), "`ficha.sistemas`")):
            erros, _ = com(mudar)
            self.assertTrue(any(trecho in e for e in erros), (trecho, erros))

    def test_interrogacao_colada_e_no_cabecalho_avisa(self):
        _, avisos = com(lambda l, d: l["terapias"].append("ATB: Vancomicina 1?00 mg EV 12/12h"))
        self.assertTrue(any("1?00" in a for a in avisos), avisos)
        _, avisos = com(lambda l, d: l.__setitem__("alergia", "?"))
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
            (lambda l, d: l["vitais"].__setitem__("FC", {"07": True}), "`vitais.FC.07` tem de ser número ou texto"),
            (lambda l, d: l.__setitem__("ganhos", "SF 500"), "`ganhos` tem de ser lista"),
            (lambda l, d: l["perdas"].append({"nome": "dreno"}), "`perdas[2]`: falta `serie` ou falta `ml`"),
            (lambda l, d: l.__setitem__("conferencia_enfermagem", {"bh": [1, 2]}), "`conferencia_enfermagem.bh` tem de ser número ou texto"),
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


if __name__ == "__main__":
    unittest.main()
