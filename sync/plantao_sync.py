#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""plantao_sync.py — pasta do plantão sincronizada entre o OneDrive e o Tijolão, pelo rclone (22/11/2026).

Roda quando o Claude chama, no Tijolão: no começo do plantão e depois de pôr a entrega em `outputs/` (sem timer,
22/11/2026). A cada rodada:

1. Arquiva: no OneDrive, `000_PLANTÂO_AO_VIVO/` fica só com o plantão vigente (a pasta com a data mais recente no
   nome, "DD-MM-AA-…"). As mais antigas vão para `Plantao-ao-vivo-historico/` quando ficam 12 h sem mexida (move no
   próprio OneDrive: nada é apagado). Pasta sem data no começo do nome não é tocada.
2. Desce: `000_PLANTÂO_AO_VIVO/<plantão>/` → `~/Downloads/DOCS-E-RASCUNHOS-PLANTOES/<plantão>/`. Cópia, nunca
   espelho (o que sumir da nuvem não some do PC) e `--update` (arquivo mais novo no PC não é sobrescrito).
3. Páginas: PDF escaneado (sem camada de texto) ganha as páginas em JPEG em `<plantão>/paginas-jpg/`, para o Claude
   ler sem subir o PDF inteiro (controles em cor, 200 dpi; o resto em cinza, 180 dpi).
4. Sobe: `<plantão>/outputs/` do PC → a mesma pasta no OneDrive, esteja ela no vigente ou já no histórico (pasta que
   não existe em nenhum dos dois não é criada). `paginas-jpg/` não sobe.

Falha numa etapa não para o que não depende dela. Na tela, com ou sem -v: `FALHA <etapa>: <alvo>: <motivo>` (etapas
listar, arquivar, descer, páginas, subir e rodada), `AVISO <etapa>: …` e, na última linha, `sync: …` com o estado da
rodada do sync. Código 1 = pelo menos uma falha; 0 = completa, ou não rodou porque já havia outra em andamento.

Uso: python3 plantao_sync.py [--dry-run] [-v]
Configuração por ambiente: RCLONE, PLANTAO_REMOTO, PLANTAO_HISTORICO, PLANTAO_LOCAL, PLANTAO_LOG.
"""
import argparse
import fcntl
import json
import os
import re
import subprocess
import sys
import traceback
from datetime import datetime, timedelta, timezone
from pathlib import Path

CASA = Path.home()
RCLONE = os.environ.get("RCLONE", str(CASA / ".local" / "bin" / "rclone"))
REMOTO = os.environ.get("PLANTAO_REMOTO", "onedrive:000_PLANTÂO_AO_VIVO")
HISTORICO = os.environ.get("PLANTAO_HISTORICO", "onedrive:Plantao-ao-vivo-historico")
LOCAL = Path(os.environ.get("PLANTAO_LOCAL", str(CASA / "Downloads" / "DOCS-E-RASCUNHOS-PLANTOES")))
LOG = Path(os.environ.get("PLANTAO_LOG", str(CASA / ".local" / "state" / "plantao-sync.log")))
QUIETO_H = 12          # pasta antiga só vai para o histórico depois de 12 h sem mexida
SOBE_DIAS = 3          # só sobem os outputs de pastas locais mexidas nos últimos 3 dias
DATA = re.compile(r"^\s*(\d{2})-(\d{2})-(\d{2})(?!\d)")
NAO_EXISTE = 3         # código do rclone para pasta que não existe
LIMITE_S = 600         # cada chamada ao rclone ou ao poppler
SAIDAS, PAGINAS = "outputs", "paginas-jpg"
FEITO = {"descer": "desceu", "subir": "subiu"}  # etapa de cópia -> como ela aparece no log
ERRO = object()        # rclone falhou: na dúvida, a pasta não é arquivada


def data_da_pasta(nome):
    m = DATA.match(nome)
    if not m:
        return None
    try:
        return datetime.strptime("".join(m.groups()), "%d%m%y").date()
    except ValueError:
        return None


def _quando(txt):
    if not txt:
        return None
    try:
        return datetime.fromisoformat(txt.replace("Z", "+00:00"))
    except ValueError:
        return None


def a_arquivar(pastas, mexida, agora, quieto_h=QUIETO_H):
    """Nomes que saem do vigente para o histórico.

    pastas: nomes das pastas em 000_PLANTÂO_AO_VIVO; mexida: {nome: datetime da última mudança dentro dela}.
    Fica a de data mais recente no nome (e as do mesmo dia); as outras, com data e quietas há `quieto_h` h, saem."""
    datadas = [(data_da_pasta(p), p) for p in pastas]
    datadas = [(d, p) for d, p in datadas if d]
    if len(datadas) < 2:
        return []
    mais_nova = max(d for d, _ in datadas)
    sai = []
    for d, p in sorted(datadas):
        if d >= mais_nova:
            continue
        m = mexida.get(p)
        if m is not None and agora - m < timedelta(hours=quieto_h):
            continue
        sai.append(p)
    return sai


def destino_da_saida(nome, vigentes, historico):
    """Onde sobem os outputs da pasta local `nome`: no vigente, no histórico, ou em lugar nenhum (None)."""
    if nome in vigentes:
        return f"{REMOTO}/{nome}/{SAIDAS}"
    if nome in historico:
        return f"{HISTORICO}/{nome}/{SAIDAS}"
    return None


class Sync:
    def __init__(self, seco=False, falante=False):
        self.seco, self.falante = seco, falante
        self.falhas, self.avisos, self.sem_log = [], [], False

    def log(self, msg):
        linha = f"{datetime.now():%d/%m %H:%M:%S} {'[seco] ' if self.seco else ''}{msg}"
        if self.falante:
            print(linha)
        try:
            LOG.parent.mkdir(parents=True, exist_ok=True)
            if LOG.exists() and LOG.stat().st_size > 1_000_000:
                LOG.write_text(LOG.read_text(encoding="utf-8")[-200_000:], encoding="utf-8")
            with LOG.open("a", encoding="utf-8") as f:
                f.write(linha + "\n")
        except (OSError, ValueError) as e:  # o log não segura a rodada do sync
            if not self.sem_log:
                self.sem_log = True
                self.aviso("log", f"não gravou: {e}", registrar=False)

    def falha(self, etapa, alvo, motivo):
        """Guarda a falha para o fim da rodada do sync; de `motivo` (às vezes o stderr inteiro) vale a última linha."""
        linhas = [x.strip() for x in motivo.splitlines() if x.strip()]
        self.falhas.append(f"{etapa}: {alvo}: {linhas[-1][-300:] if linhas else 'sem mensagem'}")
        self.log(f"ERRO {self.falhas[-1]}")

    def aviso(self, etapa, texto, registrar=True):
        """O que não é falha, mas quem chamou o sync precisa saber."""
        self.avisos.append(f"{etapa}: {texto}")
        if registrar:
            self.log(f"AVISO {self.avisos[-1]}")

    def executar(self, *cmd):
        """Chama o rclone ou o poppler; programa ausente e tempo estourado voltam como código diferente de 0."""
        try:
            return subprocess.run(cmd, capture_output=True, text=True, errors="replace", timeout=LIMITE_S)
        except subprocess.TimeoutExpired:
            return subprocess.CompletedProcess(cmd, 127, "", f"passou de {LIMITE_S} s")
        except OSError as e:
            return subprocess.CompletedProcess(cmd, 127, "", str(e))

    def rclone(self, *args, ler=False):
        return self.executar(RCLONE, *args, *(["--dry-run"] if self.seco and not ler else []))

    def copiar(self, etapa, alvo, origem, destino, *opcoes):
        """Copia sem sobrescrever o mais novo; diz no log quantos arquivos foram e guarda a falha da etapa."""
        r = self.rclone("copy", origem, destino, "--update", *opcoes, "-v")
        copiados = sum("Copied" in linha for linha in r.stderr.splitlines())
        if copiados:
            self.log(f"{FEITO[etapa]}: {alvo}: {copiados} arquivo(s)")
        if r.returncode != 0:
            self.falha(etapa, alvo, r.stderr)

    def pastas(self, remoto, pode_faltar=False):
        r = self.rclone("lsf", "--dirs-only", remoto, ler=True)
        if r.returncode == NAO_EXISTE and pode_faltar:
            return []
        if r.returncode != 0:
            self.falha("listar", remoto, r.stderr)
            return None
        return [x.rstrip("/") for x in r.stdout.splitlines() if x.strip()]

    def ultima_mexida(self, remoto_pasta):
        r = self.rclone("lsjson", "-R", "--files-only", "--no-mimetype", remoto_pasta, ler=True)
        if r.returncode != 0:
            self.falha("listar", remoto_pasta.rsplit("/", 1)[-1], r.stderr)
            return ERRO
        datas = [_quando(x.get("ModTime")) for x in json.loads(r.stdout or "[]")]
        datas = [d for d in datas if d]
        return max(datas) if datas else None

    def paginas(self, pasta):
        for pdf in sorted(pasta.rglob("*.pdf")):
            if SAIDAS in pdf.parts or PAGINAS in pdf.parts:
                continue
            destino = pasta / PAGINAS
            if any(destino.glob(f"{pdf.stem}-*.jpg")):
                continue
            texto = self.executar("pdftotext", "-l", "1", str(pdf), "-").stdout
            if len(texto.strip()) > 20:  # laudo com texto: o labs.py lê direto
                continue
            if self.seco:
                self.log(f"páginas: {pdf.name}")
                continue
            destino.mkdir(exist_ok=True)
            cor = ["-r", "200"] if "control" in pdf.name.lower() else ["-r", "180", "-gray"]
            r = self.executar("pdftoppm", *cor, "-jpeg", "-jpegopt", "quality=72", str(pdf), str(destino / pdf.stem))
            if r.returncode != 0:
                self.falha("páginas", str(pdf.relative_to(LOCAL)), r.stderr)
            else:
                self.log(f"páginas: {pdf.name} ok")

    def rodar(self):
        try:
            trava = open(Path(os.environ.get("XDG_RUNTIME_DIR", "/tmp")) / "plantao-sync.lock", "w")
            try:
                fcntl.flock(trava, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                print("sync: NÃO rodou, outra rodada em andamento")
                return 0
            self.fazer_etapas()
        except Exception as e:
            self.falha("rodada", "erro não previsto", f"{type(e).__name__}: {' '.join(str(e).split())}")
            self.log(traceback.format_exc().rstrip())
        return self.fechar()

    def fechar(self):
        """Diz na tela os avisos, as falhas e, no fim, o estado da rodada do sync; devolve o código de saída."""
        for a in self.avisos:
            print(f"AVISO {a}", file=sys.stderr)
        for f in self.falhas:
            print(f"FALHA {f}", file=sys.stderr)
        nome = "simulação" if self.seco else "rodada"
        if self.falhas:
            print(f"sync: {nome} INCOMPLETA, {len(self.falhas)} falha(s)")
            return 1
        if self.seco:
            print("sync: simulação completa, nada foi copiado")
        else:
            print("sync: rodada completa" + (f", {len(self.avisos)} aviso(s)" if self.avisos else ""))
        return 0

    def fazer_etapas(self):
        """Arquivar, descer, gerar páginas e subir, nesta ordem."""
        vigentes = self.pastas(REMOTO)
        if vigentes is None:  # sem a lista não se sabe o que descer nem para onde subir
            return
        historico = self.pastas(HISTORICO, pode_faltar=True) or []
        agora = datetime.now(timezone.utc)

        # 1. arquivar
        candidatas = [p for p in vigentes if data_da_pasta(p)]
        mais_nova = max((data_da_pasta(p) for p in candidatas), default=None)
        mexida, falhou = {}, set()
        for p in candidatas:
            if data_da_pasta(p) != mais_nova:
                m = self.ultima_mexida(f"{REMOTO}/{p}")
                (falhou.add(p) if m is ERRO else mexida.__setitem__(p, m))
        for p in a_arquivar([v for v in vigentes if v not in falhou], mexida, agora):
            if p in historico:
                self.aviso("arquivar", f"{p}: já existe no histórico do OneDrive; fica no vigente")
                continue
            r = self.rclone("moveto", f"{REMOTO}/{p}", f"{HISTORICO}/{p}")
            if r.returncode != 0:
                self.falha("arquivar", p, r.stderr)
            else:
                self.log(f"arquivado: {p} -> {HISTORICO}")
                if not self.seco:
                    vigentes.remove(p); historico.append(p)

        # 2. descer, 3. páginas
        if not candidatas:
            self.aviso("descer", "nenhuma pasta com data no vigente; nada desceu")
        for p in vigentes:
            if not data_da_pasta(p):
                self.aviso("descer", f"{p}: pasta do vigente sem data no começo do nome; não desceu")
                continue
            local = LOCAL / p
            self.copiar("descer", p, f"{REMOTO}/{p}", str(local), "--exclude", f"{PAGINAS}/**")
            if local.exists():
                self.paginas(local)

        # 4. subir os outputs
        limite = datetime.now() - timedelta(days=SOBE_DIAS)
        for saida in sorted(LOCAL.glob(f"*/{SAIDAS}")):
            p = saida.parent.name
            if not saida.is_dir() or datetime.fromtimestamp(saida.stat().st_mtime) < limite and \
                    not any(datetime.fromtimestamp(f.stat().st_mtime) >= limite for f in saida.iterdir()):
                continue
            destino = destino_da_saida(p, vigentes, historico)
            if destino is None:
                self.aviso("subir", f"{p}/{SAIDAS}: não achei a pasta no OneDrive; não subiu")
                continue
            self.copiar("subir", f"{p}/{SAIDAS}", str(saida), destino)


def main():
    ap = argparse.ArgumentParser(description="Sincroniza a pasta do plantão entre o OneDrive e o Tijolão (rclone)")
    ap.add_argument("--dry-run", action="store_true", help="mostra o que faria, sem mover nem copiar nada")
    ap.add_argument("-v", action="store_true", help="escreve o log também na tela")
    a = ap.parse_args()
    return Sync(seco=a.dry_run, falante=a.v).rodar()


if __name__ == "__main__":
    sys.exit(main())
