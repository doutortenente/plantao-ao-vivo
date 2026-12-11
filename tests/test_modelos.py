# -*- coding: utf-8 -*-
"""Testes do plantao_ao_vivo/contrato/modelos.py (a forma do JSON do plantão). Rodar: uv run pytest"""
import copy
import json
import random
import unittest
from pathlib import Path

from plantao_ao_vivo.contrato import modelos as M
from plantao_ao_vivo.contrato import validar as V

RAIZ = Path(__file__).resolve().parents[1]
EXEMPLO = json.loads((RAIZ / "data" / "exemplo" / "plantao.json").read_text(encoding="utf-8"))


def com(mudar):
    dados = copy.deepcopy(EXEMPLO)
    mudar(dados["leitos"][0], dados)
    return V.validar(dados)


class Schema(unittest.TestCase):
    def test_schema_versionado_e_o_dos_modelos(self):
        self.assertEqual(M.SCHEMA.read_text(encoding="utf-8"), M.schema(),
                         "docs/schema-plantao.json desatualizado: rode uv run python -m plantao_ao_vivo.contrato.modelos")

    def test_obrigatorios_do_contrato_sao_os_que_o_validar_cobra(self):
        def obrigatorios(parte):
            return {n for n, c in parte.model_fields.items() if c.is_required()}
        self.assertEqual(obrigatorios(M.Meta), set(V.META_OBRIGATORIO))
        self.assertEqual(obrigatorios(M.Ficha), set(V.FICHA_OBRIGATORIO))
        # dia_uti sai da conta quando há admissao_uti: obrigatório depois do motor.preparar, não no JSON
        self.assertEqual(obrigatorios(M.Leito), (set(V.LEITO_OBRIGATORIO) - {"dia_uti"}) | {"ficha"})


class Forma(unittest.TestCase):
    def test_exemplo_esta_na_forma_e_so_tem_campo_do_contrato(self):
        self.assertEqual([M.erros_de_forma(leito) for leito in EXEMPLO["leitos"]], [[]])
        self.assertEqual(M.campos_desconhecidos(EXEMPLO, M.Plantao), [])

    def test_todos_os_erros_de_forma_saem_juntos(self):
        def mudar(l, d):
            l["hd"] = ["PAC"]
            l["ficha"]["alergia"] = 3
            l["vitais"]["PAS"] = "146"
            l["ganhos"].append({"ml": True})
        erros, _ = com(mudar)
        self.assertEqual(sorted(erros), sorted([
            "L99: `hd` tem de ser texto, veio list",
            "L99: `ficha.alergia` tem de ser texto, veio int",
            "L99: `vitais.PAS` tem de ser série por hora ({\"07\": 146}) ou lista, veio str",
            "L99: item de `ganhos` sem `nome` em texto",
            "L99: item de `ganhos` \"None\" sem `serie` nem `ml`"]))

    def test_peso_e_bombas_fora_de_forma_sao_erro_e_nao_quebram(self):
        erros, _ = com(lambda l, d: l.__setitem__("peso", "66 kg"))
        self.assertEqual(erros, ["L99: `peso` tem de ser {\"kg\": 66, \"altura_cm\": 153}"])
        erros, _ = com(lambda l, d: l.__setitem__("infusoes_continuas", {"droga": "Hyponor"}))
        self.assertEqual(erros, ["L99: `infusoes_continuas` tem de ser lista de {\"droga\", \"ampolas\", \"diluente_ml\", …}"])

    def test_texto_em_linhas_passa_depois_do_preparar(self):
        # o JSON pode trazer texto com quebra de linha; o motor.preparar separa em lista antes do validar
        from plantao_ao_vivo.motor import build_passagem as motor
        dados = copy.deepcopy(EXEMPLO)
        dados["leitos"][0]["exame_fisico"] = "\n".join(dados["leitos"][0]["exame_fisico"])
        preparado, _ = motor.preparar(dados)
        self.assertEqual(V.validar(preparado)[0], [])

    def test_nenhuma_forma_errada_escapa_sem_frase_do_contrato(self):
        # todo tipo do contrato tem a sua função de conferência: a frase de reserva ("fora do contrato") não aparece
        valores = [None, 5, 5.5, True, "x", [], ["a"], [1], {}, {"07": 1}, {"manhã": 1}, [["A", "b"]], [{"ml": 5}]]
        sorteio = random.Random(7)
        campos = list(M.Leito.model_fields) + ["ficha." + c for c in M.Ficha.model_fields]
        for _ in range(400):
            leito = copy.deepcopy(EXEMPLO["leitos"][0])
            for campo in sorteio.sample(campos, 3):
                alvo, chave = (leito["ficha"], campo[6:]) if campo.startswith("ficha.") else (leito, campo)
                if isinstance(alvo, dict):
                    alvo[chave] = copy.deepcopy(sorteio.choice(valores))
            for frase in M.erros_de_forma(leito):
                self.assertNotIn("fora do contrato", frase)


class ChaveForaDoContrato(unittest.TestCase):
    """Chave que o contrato não tem: o gerador não lê e o texto sumiria calado. Vira aviso, em todos os níveis."""

    def test_avisa_em_cada_nivel(self):
        def mudar(l, d):
            d["versao"] = 2
            d["meta"]["turnoo"] = "diurno"
            l["exame_fisco"] = ["- SNC: ..."]
            l["ficha"]["vigia"] = ["x"]
            l["peso"]["quilos"] = 66
            l["ganhos"][0]["mll"] = 100
            l["infusoes_continuas"][0]["ampola"] = 4
        erros, avisos = com(mudar)
        self.assertEqual(erros, [])
        fora = sorted(a for a in avisos if "não é campo do contrato" in a)
        self.assertEqual([a.split(" não é")[0] for a in fora],
                         ["L99: `exame_fisco`", "L99: `ficha.vigia`", "L99: `ganhos.mll`",
                          "L99: `infusoes_continuas.ampola`", "L99: `peso.quilos`", "`meta.turnoo`", "`versao`"])

    def test_nome_de_sinal_vital_e_total_da_enfermagem_sao_livres(self):
        def mudar(l, d):
            l["vitais"]["PVC"] = {"07": 8}
            l["conferencia_enfermagem"]["diurese"] = 1100
        _, avisos = com(mudar)
        self.assertEqual([a for a in avisos if "não é campo do contrato" in a], [])

    def test_campo_renomeado_e_erro_e_nao_repete_no_aviso(self):
        erros, avisos = com(lambda l, d: l.__setitem__("diagnostico", "PAC"))
        self.assertTrue(any("`diagnostico` foi renomeado" in e for e in erros))
        self.assertEqual([a for a in avisos if "não é campo do contrato" in a], [])


if __name__ == "__main__":
    unittest.main()
