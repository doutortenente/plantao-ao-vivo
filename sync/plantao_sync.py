#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""plantao_sync.py — pasta do plantão sincronizada entre o OneDrive e o Tijolão, pelo rclone (22/11/2026).

Roda quando o Claude chama, no Tijolão: no começo do plantão e depois de pôr a entrega em `outputs/` (sem timer,
22/11/2026). A cada rodada do sync:

1. Arquiva: no OneDrive, `000_PLANTÂO_AO_VIVO/` fica só com o plantão vigente (a pasta com a data mais recente no
   nome, "DD-MM-AA-…"). As mais antigas vão para `Plantao-ao-vivo-historico/` quando ficam 12 h sem mexida (move no
   próprio OneDrive: nada é apagado). Pasta sem data no começo do nome não é tocada. Sem conseguir ler o histórico do
   OneDrive, não arquiva nada: não dá para saber o que já está guardado lá.
2. Desce: `000_PLANTÂO_AO_VIVO/<plantão>/` → `~/Downloads/DOCS-E-RASCUNHOS-PLANTOES/<plantão>/`. Cópia, nunca
   espelho (o que sumir da nuvem não some do PC) e `--update` (arquivo mais novo no PC não é sobrescrito).
3. Páginas: PDF escaneado (sem camada de texto) ganha as páginas em JPEG em `<plantão>/paginas-jpg/`, para o Claude
   ler sem subir o PDF inteiro (controles em cor, 200 dpi; o resto em cinza, 180 dpi). São todas da versão do PDF que
   está no PC, ou nenhuma: PDF trocado tem as páginas refeitas. Cada página leva dentro a marca do sync; ele
   só apaga página marcada e a pasta provisória (`.gerando-…`) que sobra quando é morto no meio da geração.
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
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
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
PROVISORIA = ".gerando-"  # começo do nome da pasta, em paginas-jpg/, onde as páginas são geradas antes de valer
MARCA = b"plantao-sync "  # começo do comentário que o sync põe dentro de cada página que gera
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


def prefixo_das_paginas(relativo):
    """Começo do nome das páginas de um PDF: "controle.pdf" -> "controle", e daí "controle-1.jpg".

    PDF em subpasta leva o nome dela na frente, e ".PDF" fica no nome: um PDF não toma a página do outro."""
    return "--".join(relativo.parts).removesuffix(".pdf")


def nome_da_pagina(prefixo, n, total):
    """O nome que o pdftoppm dá: "controle-1.jpg", ou "controle-01.jpg" quando o PDF passa de 9 páginas."""
    return f"{prefixo}-{n:0{len(str(total))}d}.jpg"


def _fim_do_cabecalho(jpeg):
    """Onde entra o comentário: depois do começo do JPEG e do cabeçalho JFIF, que tem de ser o primeiro."""
    return 4 + int.from_bytes(jpeg[4:6], "big") if jpeg[2:4] == b"\xff\xe0" else 2


def marcar(jpeg, **marca):
    """O mesmo JPEG com a marca do sync num comentário, que não aparece na imagem."""
    texto = MARCA + json.dumps(marca).encode()
    corte = _fim_do_cabecalho(jpeg)
    return jpeg[:corte] + b"\xff\xfe" + (len(texto) + 2).to_bytes(2, "big") + texto + jpeg[corte:]


def ler_marca(arquivo):
    """A marca da página que o sync gerou, ou None: arquivo sem marca, ou copiado com outro nome, não é dele."""
    with arquivo.open("rb") as f:
        jpeg = f.read(65_536)
    corte = _fim_do_cabecalho(jpeg)
    fim = corte + 2 + int.from_bytes(jpeg[corte + 2:corte + 4], "big")
    if jpeg[corte:corte + 2] != b"\xff\xfe" or not jpeg.startswith(MARCA, corte + 4):
        return None
    try:
        marca = json.loads(jpeg[corte + 4 + len(MARCA):fim])
        nome = nome_da_pagina(prefixo_das_paginas(Path(marca["pdf"])), marca["pagina"], marca["total"])
    except (ValueError, KeyError, TypeError):
        return None
    return marca if nome == arquivo.name else None


def paginas_do_sync(destino, prefixo):
    """{página: marca} das que o sync gerou em `destino` com exatamente esse começo de nome."""
    marcas = {f: ler_marca(f) for f in sorted(destino.glob(f"{glob.escape(prefixo)}-*.jpg")) if f.is_file()}
    # "controle-*" também acha as de "controle-2.pdf"
    return {f: m for f, m in marcas.items() if m and prefixo_das_paginas(Path(m["pdf"])) == prefixo}


def apagar(paginas):
    for pagina in paginas:
        pagina.unlink()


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

    def paginas_da_pasta(self, pasta):
        """A etapa de páginas de um plantão: cada PDF, e o aviso do que parece página e não é do sync."""
        pdfs = [p.relative_to(pasta) for p in sorted(pasta.rglob("*.[pP][dD][fF]"))
                if SAIDAS not in p.parts and PAGINAS not in p.parts]
        if not self.seco:
            self.limpar_provisorias(pasta)
        for relativo in pdfs:
            try:
                self.refazer_paginas(pasta, relativo)
            except OSError as e:
                self.falha("páginas", f"{pasta.name}/{relativo}", str(e))
        if not self.seco:
            self.avisar_paginas_alheias(pasta, pdfs)

    def limpar_provisorias(self, pasta):
        """Apaga as páginas parciais de um sync que foi morto no meio; com a trava, nenhum outro as está gerando."""
        for provisoria in sorted((pasta / PAGINAS).glob(f"{PROVISORIA}*")):
            try:
                if provisoria.is_dir() and not provisoria.is_symlink():
                    shutil.rmtree(provisoria)
            except OSError as e:
                self.falha("páginas", f"{pasta.name}/{PAGINAS}/{provisoria.name}", str(e))

    def refazer_paginas(self, pasta, relativo):
        """Deixa em `paginas-jpg/` todas as páginas da versão atual do PDF, ou nenhuma; em dia, não mexe.

        A marca de cada página diz de que PDF ela saiu, a data dele e o total de páginas."""
        pdf, destino, prefixo = pasta / relativo, pasta / PAGINAS, prefixo_das_paginas(relativo)
        versao = pdf.stat().st_mtime_ns
        existentes = paginas_do_sync(destino, prefixo)
        minhas = {f: m for f, m in existentes.items() if m["pdf"] == str(relativo)}
        if minhas and all((m["versao"], m["total"]) == (versao, len(minhas)) for m in minhas.values()):
            return
        texto = self.executar("pdftotext", "-l", "1", str(pdf), "-").stdout
        escaneado = len(texto.strip()) <= 20  # laudo com texto: o labs.py lê direto
        if self.seco:
            if escaneado:
                self.log(f"páginas: {pdf.name}")
            return
        apagar(minhas)
        if not escaneado:
            return
        do_outro = {f: m["pdf"] for f, m in existentes.items() if f not in minhas}
        for outro in do_outro.values():
            if (pasta / outro).is_file():  # "a/b.pdf" e "a--b.pdf"
                self.falha("páginas", f"{pasta.name}/{relativo}",
                           f"páginas com o mesmo nome das de {outro}; renomear um dos dois")
                return
        if self.gerar_paginas(pdf, f"{pasta.name}/{relativo}", destino, prefixo,
                              {"pdf": str(relativo), "versao": versao}, do_outro):
            self.log(f"páginas: {pdf.name} ok")

    def gerar_paginas(self, pdf, alvo, destino, prefixo, marca, orfas):
        """Gera à parte e só então põe em `destino`, no lugar das órfãs (de PDF que saiu da pasta); False = falhou."""
        cor = ["-r", "200"] if "control" in pdf.name.lower() else ["-r", "180", "-gray"]
        destino.mkdir(exist_ok=True)
        # dentro do destino, para a troca de cada arquivo ser inteira ou nenhuma
        with tempfile.TemporaryDirectory(prefix=PROVISORIA, dir=destino) as tmp:
            r = self.executar("pdftoppm", *cor, "-jpeg", "-jpegopt", "quality=72", str(pdf), f"{tmp}/{prefixo}")
            if r.returncode != 0:
                self.falha("páginas", alvo, r.stderr)
                return False
            novas = sorted(Path(tmp).iterdir())
            for n, nova in enumerate(novas, 1):
                nova.write_bytes(marcar(nova.read_bytes(), **marca, pagina=n, total=len(novas)))
            apagar(orfas)
            postas = []
            try:
                for nova in novas:
                    postas.append(nova.replace(destino / nova.name))
            except BaseException:  # disco com erro, Ctrl-C: não fica parte das páginas
                apagar(postas)
                raise
        return True

    def avisar_paginas_alheias(self, pasta, pdfs):
        """Página da versão antiga do sync ou posta à mão: o sync não apaga, mas o agente pode tomá-la por atual."""
        nomes = "|".join(re.escape(n) for p in pdfs for n in {p.stem, prefixo_das_paginas(p)})
        parece = re.compile(rf"(?:{nomes})-\d+\.jpg")
        try:
            alheias = [f.name for f in sorted((pasta / PAGINAS).glob("*.jpg"))
                       if parece.fullmatch(f.name) and f.is_file() and not ler_marca(f)]
        except OSError as e:
            self.falha("páginas", f"{pasta.name}/{PAGINAS}", str(e))
            return
        if alheias:
            self.aviso("páginas", f"{pasta.name}/{PAGINAS}: o sync não gerou {', '.join(alheias)}; "
                                  "podem ser de outra versão do PDF")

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

    def arquivar(self, vigentes, historico):
        """Move os plantões anteriores para o histórico do OneDrive e acerta as duas listas."""
        candidatas = [p for p in vigentes if data_da_pasta(p)]
        mais_nova = max((data_da_pasta(p) for p in candidatas), default=None)
        mexida, falhou = {}, set()
        for p in candidatas:
            if data_da_pasta(p) != mais_nova:
                m = self.ultima_mexida(f"{REMOTO}/{p}")
                (falhou.add(p) if m is ERRO else mexida.__setitem__(p, m))
        for p in a_arquivar([v for v in vigentes if v not in falhou], mexida, datetime.now(timezone.utc)):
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

    def subir(self, saida, vigentes, historico, sem_destino):
        """Sobe os outputs de uma pasta local mexida há pouco; `sem_destino` = motivo do aviso se ela não for achada."""
        p = saida.parent.name
        limite = datetime.now() - timedelta(days=SOBE_DIAS)
        if not saida.is_dir() or datetime.fromtimestamp(saida.stat().st_mtime) < limite and \
                not any(datetime.fromtimestamp(f.stat().st_mtime) >= limite for f in saida.iterdir()):
            return
        destino = destino_da_saida(p, vigentes, historico)
        if destino is None:
            self.aviso("subir", f"{p}/{SAIDAS}: {sem_destino}; não subiu")
            return
        self.copiar("subir", f"{p}/{SAIDAS}", str(saida), destino)

    def fazer_etapas(self):
        """Arquivar, descer, gerar páginas e subir, nesta ordem."""
        vigentes = self.pastas(REMOTO)
        if vigentes is None:  # sem a lista não se sabe o que descer nem para onde subir
            return
        historico = self.pastas(HISTORICO, pode_faltar=True)

        # 1. arquivar
        if historico is None:  # ilegível: não se sabe o que já está lá, e arquivar gravaria por cima
            historico, sem_destino = [], "fora do vigente, e o histórico do OneDrive não pôde ser lido"
        else:
            self.arquivar(vigentes, historico)
            sem_destino = "não achei a pasta no OneDrive"

        # 2. descer, 3. páginas
        if not any(data_da_pasta(p) for p in vigentes):
            self.aviso("descer", "nenhuma pasta com data no vigente; nada desceu")
        for p in vigentes:
            if not data_da_pasta(p):
                self.aviso("descer", f"{p}: pasta do vigente sem data no começo do nome; não desceu")
                continue
            local = LOCAL / p
            self.copiar("descer", p, f"{REMOTO}/{p}", str(local), "--exclude", f"{PAGINAS}/**")
            if local.exists():
                self.paginas_da_pasta(local)

        # 4. subir os outputs
        for saida in sorted(LOCAL.glob(f"*/{SAIDAS}")):
            try:
                self.subir(saida, vigentes, historico, sem_destino)
            except OSError as e:  # atalho quebrado, pasta sem permissão: as outras sobem
                self.falha("subir", f"{saida.parent.name}/{SAIDAS}", str(e))


def main():
    ap = argparse.ArgumentParser(description="Sincroniza a pasta do plantão entre o OneDrive e o Tijolão (rclone)")
    ap.add_argument("--dry-run", action="store_true", help="mostra o que faria, sem mover nem copiar nada")
    ap.add_argument("-v", action="store_true", help="escreve o log também na tela")
    a = ap.parse_args()
    return Sync(seco=a.dry_run, falante=a.v).rodar()


if __name__ == "__main__":
    sys.exit(main())
