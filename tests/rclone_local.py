# -*- coding: utf-8 -*-
"""rclone de teste: os quatro comandos que o sync usa (lsf, lsjson, copy, moveto), entre pastas locais.

Imita do rclone o que o sync observa: código 3 para pasta que não existe, `--update`, `--exclude`, `--dry-run`, data do
arquivo preservada e "Copied" no stderr. Comando ou opção fora desses sai com 2: o sync não apaga nem espelha.
RCLONE_FALHA="comando:trecho" faz sair com 5 a chamada desse comando que tenha o trecho num dos caminhos."""
import json
import os
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

COMANDOS = ("lsf", "lsjson", "copy", "moveto")
OPCOES = ("--dirs-only", "--files-only", "--no-mimetype", "-R", "-v", "--update", "--dry-run")


def sair(codigo, motivo):
    print(f"NOTICE: Failed: {motivo}", file=sys.stderr)
    sys.exit(codigo)


def ler_argumentos(args):
    caminhos, opcoes, excluida = [], set(), None
    resto = iter(args)
    for a in resto:
        if a == "--exclude":
            excluida = next(resto).removesuffix("/**")
        elif a in OPCOES:
            opcoes.add(a)
        elif a.startswith("-"):
            sair(2, f"unknown flag: {a}")
        else:
            caminhos.append(a)
    return caminhos, opcoes, excluida


def copiar(origem, destino, opcoes, excluida):
    for f in arquivos(origem):
        rel = f.relative_to(origem)
        alvo = destino / rel
        if excluida in rel.parts[:-1]:
            continue
        if "--update" in opcoes and alvo.exists() and alvo.stat().st_mtime >= f.stat().st_mtime:
            continue
        if "--dry-run" in opcoes:
            print(f"NOTICE: {rel}: Skipped copy as --dry-run is set", file=sys.stderr)
            continue
        alvo.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(f, alvo)
        print(f"INFO  : {rel}: Copied (new)", file=sys.stderr)


def arquivos(pasta):
    return [f for f in sorted(pasta.rglob("*")) if f.is_file()]


def main():
    comando = sys.argv[1]
    if comando not in COMANDOS:
        sair(2, f"unknown command {comando}")
    caminhos, opcoes, excluida = ler_argumentos(sys.argv[2:])
    falha, _, trecho = os.environ.get("RCLONE_FALHA", "").partition(":")
    if falha == comando and any(trecho in c for c in caminhos):
        sair(5, "falha simulada")
    origem = Path(caminhos[0])
    if not origem.is_dir():
        sair(3, "directory not found")
    if comando == "lsf":
        for d in sorted(origem.iterdir()):
            if d.is_dir():
                print(f"{d.name}/")
    elif comando == "lsjson":
        print(json.dumps([{"Path": str(f.relative_to(origem)),
                           "ModTime": datetime.fromtimestamp(f.stat().st_mtime, timezone.utc).isoformat()}
                          for f in arquivos(origem)]))
    else:
        copiar(origem, Path(caminhos[1]), opcoes, excluida)
        if comando == "moveto" and "--dry-run" not in opcoes:
            shutil.rmtree(origem)


if __name__ == "__main__":
    main()
