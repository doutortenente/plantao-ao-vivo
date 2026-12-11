# -*- coding: utf-8 -*-
"""Regras da sincronização com o OneDrive (plantao_ao_vivo/entrega/plantao_sync.py). Rodar: uv run pytest"""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

RAIZ = Path(__file__).resolve().parents[1]
from plantao_ao_vivo.entrega import plantao_sync as S  # noqa: E402

AGORA = datetime(2026, 11, 22, 13, 0, tzinfo=timezone.utc)
VELHA = AGORA - timedelta(days=5)


class Arquivar(unittest.TestCase):
    def test_fica_so_o_plantao_mais_recente(self):
        pastas = ["21-11-26-uti2-not", "14-11-26- UTI 2-not", "17-10-26-UTI2-not", "Leia-me"]
        mexida = {"14-11-26- UTI 2-not": VELHA, "17-10-26-UTI2-not": VELHA}
        self.assertEqual(S.a_arquivar(pastas, mexida, AGORA), ["17-10-26-UTI2-not", "14-11-26- UTI 2-not"])

    def test_pasta_antiga_mexida_ha_pouco_espera(self):
        # plantão novo criado, mas o anterior ainda recebeu output há 2 h: fica até 12 h quieto
        pastas = ["28-11-26-uti2-not", "21-11-26-uti2-not"]
        mexida = {"21-11-26-uti2-not": AGORA - timedelta(hours=2)}
        self.assertEqual(S.a_arquivar(pastas, mexida, AGORA), [])

    def test_uma_pasta_so_nao_mexe(self):
        self.assertEqual(S.a_arquivar(["21-11-26-uti2-not"], {}, AGORA), [])

    def test_sem_data_no_nome_nao_e_tocada(self):
        self.assertIsNone(S.data_da_pasta("outputs"))
        self.assertIsNone(S.data_da_pasta("31-02-26-x"))  # data impossível
        self.assertEqual(str(S.data_da_pasta("22-11-26-uti2-diurno")), "2026-11-22")


class Subir(unittest.TestCase):
    def test_outputs_vao_para_onde_a_pasta_esta(self):
        self.assertEqual(S.destino_da_saida("21-11-26-uti2-not", ["21-11-26-uti2-not"], []),
                         f"{S.REMOTO}/21-11-26-uti2-not/outputs")
        self.assertEqual(S.destino_da_saida("14-11-26-not", [], ["14-11-26-not"]),
                         f"{S.HISTORICO}/14-11-26-not/outputs")
        self.assertIsNone(S.destino_da_saida("pasta-local-so", ["a"], ["b"]))  # não cria pasta no OneDrive


class OndeEstaORclone(unittest.TestCase):
    """No PC dele vale o ~/.local/bin/rclone; em outra máquina (nuvem, CI), o que estiver no PATH."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.casa = Path(tmp.name) / "casa"
        self.do_path = self.programa(Path(tmp.name) / "bin" / "rclone")

    def programa(self, arquivo):
        arquivo.parent.mkdir(parents=True)
        arquivo.write_text("#!/bin/sh\n", encoding="utf-8")
        arquivo.chmod(0o755)
        return arquivo

    def rclone(self, **ambiente):
        env = {**os.environ, "HOME": str(self.casa), "PATH": f"{self.do_path.parent}{os.pathsep}{os.environ['PATH']}"}
        env.pop("RCLONE", None)
        r = subprocess.run([sys.executable, "-c", "from plantao_ao_vivo.entrega import plantao_sync as S; print(S.RCLONE)"],
                           env={**env, **ambiente}, capture_output=True, text=True, check=True)
        return r.stdout.strip()

    def test_sem_o_do_pc_vale_o_do_path(self):
        self.assertEqual(self.rclone(), str(self.do_path))

    def test_com_o_do_pc_vale_o_do_pc(self):
        do_pc = self.programa(self.casa / ".local" / "bin" / "rclone")
        self.assertEqual(self.rclone(), str(do_pc))

    def test_a_variavel_rclone_manda(self):
        self.assertEqual(self.rclone(RCLONE="/outro/rclone"), "/outro/rclone")


@unittest.skipUnless(shutil.which("rclone"), "sem rclone")
class Banco(unittest.TestCase):
    """Passo 5, com o rclone de verdade entre duas pastas da máquina (o OneDrive do teste é uma pasta)."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.pc = self.tmp / "pc" / "banco" / "plantao.duckdb"
        self.nuvem = self.tmp / "onedrive" / "historico" / "banco" / "plantao.duckdb"
        valores = dict(RCLONE=shutil.which("rclone"), LOG=self.tmp / "sync.log", LOCAL=self.tmp / "pc",
                       REMOTO=str(self.tmp / "onedrive" / "vigente"), HISTORICO=str(self.tmp / "onedrive" / "historico"),
                       ARQUIVO_DO_BANCO=self.pc, BANCO=str(self.nuvem.parent))
        for nome, valor in valores.items():
            troca = mock.patch.object(S, nome, valor)
            troca.start()
            self.addCleanup(troca.stop)

    def escreve(self, arquivo, texto, idade_s=0):
        arquivo.parent.mkdir(parents=True, exist_ok=True)
        arquivo.write_text(texto, encoding="utf-8")
        quando = datetime.now().timestamp() - idade_s
        os.utime(arquivo, (quando, quando))

    def log(self):
        return S.LOG.read_text(encoding="utf-8") if S.LOG.exists() else ""

    def test_o_banco_do_pc_sobe(self):
        self.escreve(self.pc, "banco do pc")
        self.escreve(self.pc.with_name("anotacao.txt"), "não é o banco")
        S.Sync().banco()
        self.assertEqual(self.nuvem.read_text(encoding="utf-8"), "banco do pc")
        self.assertEqual([f.name for f in self.nuvem.parent.iterdir()], ["plantao.duckdb"])  # só o banco sobe
        self.assertIn("subiu: banco", self.log())
        self.assertNotIn("ERRO", self.log())

    def test_o_banco_do_onedrive_desce_para_o_pc_que_nao_tem(self):
        self.escreve(self.nuvem, "banco da nuvem")
        S.Sync().banco()
        self.assertEqual(self.pc.read_text(encoding="utf-8"), "banco da nuvem")
        self.assertIn("desceu: banco", self.log())

    def test_vale_o_mais_novo_dos_dois(self):
        self.escreve(self.pc, "pc antigo", idade_s=3600)
        self.escreve(self.nuvem, "nuvem nova")
        S.Sync().banco()
        self.assertEqual(self.pc.read_text(encoding="utf-8"), "nuvem nova")
        self.escreve(self.pc, "pc mais novo ainda", idade_s=-60)
        S.Sync().banco()
        self.assertEqual(self.nuvem.read_text(encoding="utf-8"), "pc mais novo ainda")
        self.assertNotIn("ERRO", self.log())

    def test_sem_banco_em_lugar_nenhum_nao_e_erro(self):
        S.Sync().banco()
        self.assertEqual(self.log(), "")
        self.assertFalse(self.nuvem.parent.exists())

    def test_banco_aberto_para_escrita_nao_e_copiado(self):
        self.escreve(self.pc, "pela metade")
        self.escreve(self.pc.with_name("plantao.duckdb.wal"), "")
        self.escreve(self.nuvem, "inteiro", idade_s=-60)
        S.Sync().banco()
        self.assertEqual((self.pc.read_text("utf-8"), self.nuvem.read_text("utf-8")), ("pela metade", "inteiro"))
        self.assertIn("fica para a próxima rodada", self.log())

    def test_dry_run_nao_copia(self):
        self.escreve(self.pc, "banco do pc")
        S.Sync(seco=True).banco()
        self.assertFalse(self.nuvem.exists())

    def test_a_rodada_inteira_termina_no_banco_e_erro_nele_nao_muda_o_resultado(self):
        Path(S.REMOTO).mkdir(parents=True)
        self.escreve(self.pc, "banco do pc")
        self.assertEqual(S.Sync().rodar(), 0)
        self.assertEqual(self.nuvem.read_text(encoding="utf-8"), "banco do pc")
        with mock.patch.object(S.Sync, "banco", side_effect=OSError("disco cheio")):
            self.assertEqual(S.Sync().rodar(), 0)
        self.assertIn("ERRO banco: disco cheio", self.log())


if __name__ == "__main__":
    unittest.main()
