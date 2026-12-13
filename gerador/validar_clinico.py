#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Validação clínica adicional, conservadora, sem alterar regras do motor.

Não substitui validar.py. Falha fechada em divergências de cópias de dados
críticos, sem tentar inferir equivalência semântica de texto clínico.
Uso: python3 gerador/validar_clinico.py plantao.json
"""
import json
import re
import sys
from pathlib import Path


def normalizar(texto):
    return re.sub(r"\s+", " ", str(texto or "").strip()).casefold()


def auditar(plantao):
    erros = []
    if not isinstance(plantao, dict) or not isinstance(plantao.get("leitos"), list):
        return ["estrutura: `leitos` deve ser uma lista"]
    for leito in plantao["leitos"]:
        if not isinstance(leito, dict):
            erros.append("estrutura: leito não é objeto")
            continue
        ident = f"L{leito.get('leito', '?')}"
        ficha = leito.get("ficha")
        if not isinstance(ficha, dict):
            continue  # validar.py já reprova ficha ausente
        # Duas versões textuais da mesma informação não podem divergir silenciosamente.
        for origem, copia in (("dispositivos", "disp"), ("hd", "hd")):
            a, b = leito.get(origem), ficha.get(copia)
            if a and b and normalizar(a) != normalizar(b):
                erros.append(f"{ident}: divergência entre `{origem}` e `ficha.{copia}`; reconciliar com a fonte")
        # Campos marcados com incerteza explícita exigem revisão antes da liberação.
        # Não aplica a narrativas livres; apenas identificação clínica estruturada.
        for campo in ("alergia", "dispositivos"):
            valor = leito.get(campo)
            if isinstance(valor, str) and valor.strip() == "?":
                erros.append(f"{ident}: `{campo}` desconhecido; revisão obrigatória")
    return erros


def main(argv=None):
    import argparse
    p = argparse.ArgumentParser(description="Auditoria clínica adicional do JSON")
    p.add_argument("json")
    args = p.parse_args(argv)
    dados = json.loads(Path(args.json).read_text(encoding="utf-8"))
    erros = auditar(dados)
    for erro in erros:
        print("ERRO CLÍNICO: " + erro)
    print("Auditoria clínica: " + (f"{len(erros)} erro(s)" if erros else "OK"))
    return 2 if erros else 0


if __name__ == "__main__":
    sys.exit(main())
