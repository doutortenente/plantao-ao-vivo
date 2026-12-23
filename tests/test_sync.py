# -*- coding: utf-8 -*-
"""Regras da sincronização com o OneDrive (sync/plantao_sync.py). Rodar: python3 -m unittest discover -s tests

A rodada do sync é testada pelo comando, com pastas locais no lugar do OneDrive e tests/rclone_local.py no do rclone."""
import fcntl
import os
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "sync"))
import plantao_sync as S  # noqa: E402

AGORA = datetime(2026, 11, 22, 13, 0, tzinfo=timezone.utc)
VELHA = AGORA - timedelta(days=5)
SCRIPT = RAIZ / "sync" / "plantao_sync.py"
TEM_POPPLER = bool(shutil.which("pdftotext") and shutil.which("pdftoppm"))
VIGENTE, ANTIGA = "22-12-26-uti2-diurno", "15-12-26-uti2-not"


def pdf(paginas, texto=""):
    """PDF de `paginas` páginas; sem texto, faz o papel do escaneado."""
    fluxo = f"BT /F1 12 Tf 10 100 Td ({texto}) Tj ET" if texto else ""
    filhos = " ".join(f"{i + 5} 0 R" for i in range(paginas))
    objetos = ["<</Type/Catalog/Pages 2 0 R>>", f"<</Type/Pages/Count {paginas}/Kids[{filhos}]>>",
               "<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>",
               f"<</Length {len(fluxo)}>>\nstream\n{fluxo}\nendstream"]
    objetos += ["<</Type/Page/Parent 2 0 R/MediaBox[0 0 300 200]/Contents 4 0 R/Resources<</Font<</F1 3 0 R>>>>>>"] \
        * paginas
    corpo, posicoes = "%PDF-1.4\n", []
    for n, o in enumerate(objetos, 1):
        posicoes.append(len(corpo))
        corpo += f"{n} 0 obj\n{o}\nendobj\n"
    tabela = "".join(f"{p:010d} 00000 n \n" for p in posicoes)
    return (f"{corpo}xref\n0 {len(objetos) + 1}\n0000000000 65535 f \n{tabela}"
            f"trailer\n<</Size {len(objetos) + 1}/Root 1 0 R>>\nstartxref\n{len(corpo)}\n%%EOF\n").encode()


def por(arquivo, conteudo, horas=0):
    """Grava o arquivo com a última mexida há `horas` horas."""
    arquivo.parent.mkdir(parents=True, exist_ok=True)
    arquivo.write_bytes(conteudo)
    quando = time.time() - horas * 3600
    os.utime(arquivo, (quando, quando))


def arvore(pasta):
    return {str(f.relative_to(pasta)): f.read_bytes() for f in sorted(pasta.rglob("*")) if f.is_file()}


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


@unittest.skipUnless(TEM_POPPLER, "sem poppler")
class RodadaDoSync(unittest.TestCase):
    """O comando inteiro, em subprocesso: código, tela, log e o que ficou em cada pasta."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.vigente, self.historico, self.pc = (self.tmp / n for n in ("vigente", "historico", "pc"))
        for pasta in (self.vigente, self.historico, self.pc, self.tmp / "trava"):
            pasta.mkdir()
        self.log = self.tmp / "sync.log"
        self.rclone = self.tmp / "rclone"
        self.rclone.write_text(f'#!/bin/sh\nexec {shlex.quote(sys.executable)} -B '
                               f'{shlex.quote(str(RAIZ / "tests" / "rclone_local.py"))} "$@"\n', encoding="utf-8")
        self.rclone.chmod(0o755)

    def rodada(self, *args, falha="", **ambiente):
        env = {**os.environ, "HOME": str(self.tmp), "XDG_RUNTIME_DIR": str(self.tmp / "trava"),
               "RCLONE": str(self.rclone), "RCLONE_FALHA": falha, "RCLONE_CONFIG": str(self.tmp / "rclone.conf"),
               "PLANTAO_REMOTO": str(self.vigente), "PLANTAO_HISTORICO": str(self.historico),
               "PLANTAO_LOCAL": str(self.pc), "PLANTAO_LOG": str(self.log), **ambiente}
        return subprocess.run([sys.executable, "-B", str(SCRIPT), *args], env=env, capture_output=True, text=True)

    def arvores(self):
        return [arvore(p) for p in (self.vigente, self.historico, self.pc)]

    def montar_plantao(self):
        """Um plantão vigente com material e entrega, e um anterior quieto há 5 dias."""
        por(self.vigente / VIGENTE / "controle.pdf", pdf(3))
        por(self.vigente / ANTIGA / "notas.txt", b"plantao anterior", horas=120)
        por(self.pc / VIGENTE / "outputs" / "evolucao.docx", b"evolucao")

    def conferir_plantao(self):
        self.assertEqual(arvore(self.historico), {f"{ANTIGA}/notas.txt": b"plantao anterior"})
        self.assertEqual(sorted(arvore(self.vigente)),
                         [f"{VIGENTE}/controle.pdf", f"{VIGENTE}/outputs/evolucao.docx"])
        self.assertEqual(sorted(arvore(self.pc / VIGENTE)),
                         ["controle.pdf", "outputs/evolucao.docx", "paginas-jpg/controle-1.jpg",
                          "paginas-jpg/controle-2.jpg", "paginas-jpg/controle-3.jpg"])

    def test_arquiva_desce_gera_paginas_sobe_e_diz_que_ficou_completa(self):
        self.montar_plantao()
        r = self.rodada()
        self.assertEqual((r.returncode, r.stdout, r.stderr), (0, "sync: rodada completa\n", ""))
        self.conferir_plantao()

    def test_modo_detalhado_mostra_o_andamento_antes_da_linha_final(self):
        self.montar_plantao()
        linhas = self.rodada("-v").stdout.splitlines()
        self.assertRegex(linhas[0], rf"arquivado: {ANTIGA}")
        self.assertRegex(linhas[-2], rf"subiu: {VIGENTE}/outputs: 1 arquivo\(s\)$")
        self.assertEqual(linhas[-1], "sync: rodada completa")

    @unittest.skipUnless(shutil.which("rclone"), "sem rclone")
    def test_mesma_sequencia_com_o_rclone_de_verdade(self):
        self.montar_plantao()
        r = self.rodada(RCLONE=shutil.which("rclone"))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.conferir_plantao()

    def test_laudo_com_texto_nao_ganha_paginas(self):
        por(self.vigente / VIGENTE / "laudo.pdf", pdf(1, "Hemoglobina 10,2 Leucocitos 12000"))
        self.assertEqual(self.rodada().returncode, 0)
        self.assertEqual(list(arvore(self.pc)), [f"{VIGENTE}/laudo.pdf"])

    def test_arquivo_mais_novo_no_computador_fica(self):
        por(self.vigente / VIGENTE / "notas.txt", b"da nuvem", horas=3)
        por(self.pc / VIGENTE / "notas.txt", b"do computador", horas=1)
        self.assertEqual(self.rodada().returncode, 0)
        self.assertEqual((self.pc / VIGENTE / "notas.txt").read_bytes(), b"do computador")

    def test_o_que_sumiu_de_um_lado_nao_some_do_outro(self):
        por(self.vigente / VIGENTE / "outputs" / "ficha.docx", b"so na nuvem")
        por(self.pc / VIGENTE / "notas.txt", b"so no computador")
        self.assertEqual(self.rodada().returncode, 0)
        self.assertEqual((self.pc / VIGENTE / "notas.txt").read_bytes(), b"so no computador")
        self.assertEqual((self.vigente / VIGENTE / "outputs" / "ficha.docx").read_bytes(), b"so na nuvem")

    def test_pasta_antiga_mexida_ha_2_h_fica_no_vigente(self):
        por(self.vigente / VIGENTE / "notas.txt", b"a")
        por(self.vigente / ANTIGA / "notas.txt", b"b", horas=2)
        self.assertEqual(self.rodada().returncode, 0)
        self.assertEqual(sorted(arvore(self.vigente)), [f"{ANTIGA}/notas.txt", f"{VIGENTE}/notas.txt"])
        self.assertEqual(arvore(self.historico), {})

    def test_pasta_que_ja_esta_no_historico_fica_no_vigente(self):
        por(self.vigente / VIGENTE / "notas.txt", b"a")
        por(self.vigente / ANTIGA / "notas.txt", b"do vigente", horas=120)
        por(self.historico / ANTIGA / "notas.txt", b"do historico", horas=200)
        self.assertEqual(self.rodada().returncode, 0)
        self.assertEqual((self.vigente / ANTIGA / "notas.txt").read_bytes(), b"do vigente")
        self.assertEqual(arvore(self.historico), {f"{ANTIGA}/notas.txt": b"do historico"})

    def test_outputs_de_pasta_ja_arquivada_sobem_para_o_historico(self):
        por(self.vigente / VIGENTE / "notas.txt", b"a")
        por(self.historico / ANTIGA / "notas.txt", b"b", horas=120)
        por(self.pc / ANTIGA / "outputs" / "evolucao.docx", b"evolucao")
        self.assertEqual(self.rodada().returncode, 0)
        self.assertEqual((self.historico / ANTIGA / "outputs" / "evolucao.docx").read_bytes(), b"evolucao")

    def test_simulacao_nao_muda_nada(self):
        self.montar_plantao()
        antes = self.arvores()
        self.assertEqual(self.rodada("--dry-run").returncode, 0)
        self.assertEqual(self.arvores(), antes)

    def test_falha_ao_subir_sai_na_tela_e_no_codigo(self):
        self.montar_plantao()
        r = self.rodada(falha="copy:outputs")
        self.assertEqual(r.returncode, 1)
        self.assertEqual(r.stderr, f"FALHA subir: {VIGENTE}/outputs: NOTICE: Failed: falha simulada\n")
        self.assertEqual(r.stdout.splitlines()[-1], "sync: rodada INCOMPLETA, 1 falha(s)")
        self.assertIn(f"ERRO subir: {VIGENTE}/outputs: NOTICE: Failed: falha simulada", self.log.read_text("utf-8"))
        self.assertEqual(sorted(arvore(self.pc / VIGENTE / "paginas-jpg")),
                         ["controle-1.jpg", "controle-2.jpg", "controle-3.jpg"])

    def test_falha_ao_descer_uma_pasta_nao_segura_a_outra(self):
        outro = "22-12-26-uti3-diurno"
        por(self.vigente / VIGENTE / "notas.txt", b"a")
        por(self.vigente / outro / "notas.txt", b"b")
        por(self.pc / outro / "outputs" / "evolucao.docx", b"evolucao")
        r = self.rodada(falha=f"copy:vigente/{VIGENTE}")
        self.assertEqual(r.returncode, 1)
        self.assertEqual(r.stderr, f"FALHA descer: {VIGENTE}: NOTICE: Failed: falha simulada\n")
        self.assertEqual(sorted(arvore(self.pc)), [f"{outro}/notas.txt", f"{outro}/outputs/evolucao.docx"])
        self.assertEqual((self.vigente / outro / "outputs" / "evolucao.docx").read_bytes(), b"evolucao")

    def test_sem_a_lista_do_vigente_a_rodada_para_e_nada_muda(self):
        self.montar_plantao()
        antes = self.arvores()
        casos = {"ilegível": {"falha": "lsf:vigente"}, "inexistente": {"PLANTAO_REMOTO": str(self.tmp / "nada")},
                 "sem rclone": {"RCLONE": str(self.tmp / "nao-instalado")}}
        for caso, com in casos.items():
            with self.subTest(caso):
                r = self.rodada(**com)
                self.assertEqual(r.returncode, 1)
                self.assertRegex(r.stderr, r"\AFALHA listar: .+: .+\n\Z")
                self.assertEqual(r.stdout, "sync: rodada INCOMPLETA, 1 falha(s)\n")
                self.assertEqual(self.arvores(), antes)

    def test_falha_ao_arquivar_nao_segura_a_entrega(self):
        casos = {"moveto": f"FALHA arquivar: {ANTIGA}: NOTICE: Failed: falha simulada\n",
                 "lsjson": f"FALHA listar: {ANTIGA}: NOTICE: Failed: falha simulada\n"}
        for comando, tela in casos.items():
            with self.subTest(comando):
                self.montar_plantao()
                r = self.rodada(falha=f"{comando}:{ANTIGA}")
                self.assertEqual((r.returncode, r.stderr), (1, tela))
                self.assertEqual(r.stdout, "sync: rodada INCOMPLETA, 1 falha(s)\n")
                self.assertEqual((self.vigente / ANTIGA / "notas.txt").read_bytes(), b"plantao anterior")
                self.assertEqual((self.vigente / VIGENTE / "outputs" / "evolucao.docx").read_bytes(), b"evolucao")

    def test_historico_que_ainda_nao_existe_nao_e_falha(self):
        self.montar_plantao()
        self.historico.rmdir()
        r = self.rodada()
        self.assertEqual((r.returncode, r.stdout, r.stderr), (0, "sync: rodada completa\n", ""))
        self.conferir_plantao()
        self.assertNotIn("ERRO", self.log.read_text("utf-8"))

    def test_historico_ilegivel_e_falha(self):
        por(self.vigente / VIGENTE / "notas.txt", b"a")
        r = self.rodada(falha="lsf:historico")
        self.assertEqual(r.returncode, 1)
        self.assertEqual(r.stderr, f"FALHA listar: {self.historico}: NOTICE: Failed: falha simulada\n")
        self.assertEqual(list(arvore(self.pc)), [f"{VIGENTE}/notas.txt"])

    def test_falha_de_paginas_nao_segura_a_entrega(self):
        self.montar_plantao()
        por(self.vigente / VIGENTE / "a-estragado.pdf", b"nao e um PDF")
        r = self.rodada()
        self.assertEqual(r.returncode, 1)
        self.assertRegex(r.stderr, rf"\AFALHA páginas: {VIGENTE}/a-estragado\.pdf: .+\n\Z")
        self.assertEqual(r.stdout, "sync: rodada INCOMPLETA, 1 falha(s)\n")
        self.assertTrue((self.pc / VIGENTE / "paginas-jpg" / "controle-3.jpg").exists())
        self.assertEqual((self.vigente / VIGENTE / "outputs" / "evolucao.docx").read_bytes(), b"evolucao")

    def test_sem_poppler_a_entrega_sobe(self):
        self.montar_plantao()
        r = self.rodada(PATH=str(self.tmp))
        self.assertEqual(r.returncode, 1)
        self.assertRegex(r.stderr, rf"\AFALHA páginas: {VIGENTE}/controle\.pdf: .*pdftoppm.*\n\Z")
        self.assertEqual((self.vigente / VIGENTE / "outputs" / "evolucao.docx").read_bytes(), b"evolucao")

    def test_simulacao_diz_que_nada_foi_copiado(self):
        self.montar_plantao()
        r = self.rodada("--dry-run")
        self.assertEqual((r.returncode, r.stdout, r.stderr),
                         (0, "sync: simulação completa, nada foi copiado\n", ""))
        r = self.rodada("--dry-run", falha="copy:outputs")
        self.assertEqual((r.returncode, r.stdout), (1, "sync: simulação INCOMPLETA, 1 falha(s)\n"))

    def test_trava_ocupada_diz_que_nao_rodou(self):
        self.montar_plantao()
        antes = self.arvores()
        with open(self.tmp / "trava" / "plantao-sync.lock", "w") as trava:
            fcntl.flock(trava, fcntl.LOCK_EX)
            r = self.rodada()
        self.assertEqual((r.returncode, r.stdout, r.stderr),
                         (0, "sync: NÃO rodou, outra rodada em andamento\n", ""))
        self.assertEqual(self.arvores(), antes)

    def test_avisos_nao_mudam_o_codigo(self):
        por(self.vigente / VIGENTE / "notas.txt", b"a")
        por(self.vigente / ANTIGA / "notas.txt", b"b", horas=120)
        por(self.historico / ANTIGA / "notas.txt", b"c", horas=200)
        por(self.vigente / "uti2 22-12-26" / "notas.txt", b"d")
        por(self.pc / "21-12-26-uti2-not" / "outputs" / "evolucao.docx", b"evolucao")
        r = self.rodada()
        self.assertEqual(r.returncode, 0)
        self.assertEqual(r.stderr.splitlines(), [
            f"AVISO arquivar: {ANTIGA}: já existe no histórico do OneDrive; fica no vigente",
            "AVISO descer: uti2 22-12-26: pasta do vigente sem data no começo do nome; não desceu",
            "AVISO subir: 21-12-26-uti2-not/outputs: não achei a pasta no OneDrive; não subiu"])
        self.assertEqual(r.stdout, "sync: rodada completa, 3 aviso(s)\n")
        self.assertIn("AVISO subir: 21-12-26-uti2-not/outputs", self.log.read_text("utf-8"))
        self.assertEqual(sorted(p.name for p in self.vigente.iterdir()), [ANTIGA, VIGENTE, "uti2 22-12-26"])
        self.assertFalse((self.pc / "uti2 22-12-26").exists())

    def test_vigente_sem_nenhuma_pasta_com_data_avisa(self):
        r = self.rodada()
        self.assertEqual((r.returncode, r.stderr, r.stdout),
                         (0, "AVISO descer: nenhuma pasta com data no vigente; nada desceu\n",
                          "sync: rodada completa, 1 aviso(s)\n"))

    def test_erro_nao_previsto_tem_linha_final(self):
        por(self.vigente / VIGENTE / "notas.txt", b"a")
        velha = self.pc / VIGENTE / "outputs"
        velha.mkdir(parents=True)
        (velha / "evolucao.docx").symlink_to(self.tmp / "nada")  # atalho quebrado
        os.utime(velha, (1, 1))
        casos = {"atalho quebrado": {}, "sem pasta para a trava": {"XDG_RUNTIME_DIR": str(self.tmp / "nada")}}
        for caso, com in casos.items():
            with self.subTest(caso):
                self.log.unlink(missing_ok=True)
                r = self.rodada(**com)
                self.assertEqual(r.returncode, 1)
                self.assertRegex(r.stderr, r"\AFALHA rodada: erro não previsto: FileNotFoundError: .+\n\Z")
                self.assertEqual(r.stdout, "sync: rodada INCOMPLETA, 1 falha(s)\n")
                registro = self.log.read_text("utf-8")
                self.assertIn("ERRO rodada: erro não previsto: FileNotFoundError", registro)
                self.assertIn("Traceback", registro)

    def test_log_que_nao_grava_nao_segura_a_entrega(self):
        self.montar_plantao()
        r = self.rodada(PLANTAO_LOG=str(self.rclone / "sync.log"))  # "pasta" que é um arquivo
        self.assertEqual((r.returncode, r.stdout), (0, "sync: rodada completa, 1 aviso(s)\n"))
        self.assertRegex(r.stderr, r"\AAVISO log: não gravou: .+\n\Z")
        self.conferir_plantao()


if __name__ == "__main__":
    unittest.main()
