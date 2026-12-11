#!/bin/bash
# Deixa a máquina pronta para o Plantão ao Vivo (nuvem do Claude Code, CI ou outro Ubuntu 24.04).
#
# Instala o que o gerador usa e não vem na máquina:
#   - LibreOffice Writer: PDF da ficha-cola e contagem de folhas;
#   - poppler-utils: pdfinfo, pdftoppm e pdftotext (conferência e preparo);
#   - fonte Liberation: mesma métrica da Times New Roman, que não existe no Linux;
#   - rclone: a cópia com o OneDrive (plantao_sync.py). A chave do OneDrive não vem junto: é o Dr. quem põe;
#   - as bibliotecas de Python, nas versões travadas no uv.lock;
#   - o leitor de PDF do comando exames (pdf.js), na versão travada no n8n/exames/package-lock.json.
# Pode rodar quantas vezes quiser: o que já está pronto é pulado.
#
# Quem chama:
#   - a sessão na nuvem, sozinha, quando começa (.claude/settings.json, gancho SessionStart);
#   - o CI (.github/workflows/testes.yml), com --aqui;
#   - o Claude, à mão, numa sessão em que o gancho não rodou:  bash scripts/preparar_nuvem.sh --aqui
#
# Sem --aqui e fora da nuvem (CLAUDE_CODE_REMOTE diferente de "true") o script não faz nada: no
# computador do Dr. ninguém instala nada sem ele pedir.

MODO="${1:-}"
if [ "$MODO" != "--aqui" ] && [ "${CLAUDE_CODE_REMOTE:-}" != "true" ]; then
  exit 0
fi

cd "$(dirname "$0")/.." || exit 1
REGISTRO="$(mktemp /tmp/preparar_nuvem.XXXXXX.log)"

preparar() {
  set -e
  local falta=()
  command -v soffice >/dev/null 2>&1 || falta+=(libreoffice-writer)
  command -v pdftoppm >/dev/null 2>&1 || falta+=(poppler-utils)
  fc-list 2>/dev/null | grep -qi "Liberation Serif" || falta+=(fonts-liberation)
  command -v rclone >/dev/null 2>&1 || falta+=(rclone)

  if [ "${#falta[@]}" -gt 0 ]; then
    local sudo=""
    [ "$(id -u)" -eq 0 ] || sudo="sudo"
    echo "instalando: ${falta[*]}"
    $sudo env DEBIAN_FRONTEND=noninteractive apt-get update -q
    $sudo env DEBIAN_FRONTEND=noninteractive apt-get install -y -q --no-install-recommends "${falta[@]}"
  fi

  uv sync --locked
}

# O leitor de PDF do comando exames. Fica à parte: se ele falhar, o resto do plantão continua pronto.
VERSAO_PDFJS='process.stdout.write(String(require(process.argv[1]).version || require(process.argv[1]).dependencies["pdfjs-dist"]))'
leitor_de_exames() {
  set -e
  command -v node >/dev/null 2>&1 && command -v npm >/dev/null 2>&1 || { echo "sem Node nesta máquina"; return 1; }
  local quer tem
  quer="$(node -e "$VERSAO_PDFJS" "$PWD/n8n/exames/package.json")"
  tem="$(node -e "$VERSAO_PDFJS" "$PWD/n8n/exames/node_modules/pdfjs-dist/package.json" 2>/dev/null || true)"
  if [ "$quer" != "$tem" ]; then
    echo "instalando o leitor de PDF dos exames (pdfjs-dist $quer)"
    npm ci --omit=optional --no-audit --no-fund --prefix n8n/exames
  fi
}

if (preparar) >"$REGISTRO" 2>&1; then
  echo "Plantão ao Vivo: máquina pronta ($(soffice --version 2>/dev/null | head -1 | cut -d' ' -f1-2), bibliotecas do uv.lock)."
  if (leitor_de_exames) >"$REGISTRO" 2>&1; then
    rm -f "$REGISTRO"
    exit 0
  fi
  echo "Plantão ao Vivo: o leitor de PDF do comando exames NÃO ficou pronto (o resto está). Fim do registro ($REGISTRO):"
  tail -n 8 "$REGISTRO"
  echo "Sem ele só o comando exames para. Para tentar de novo: bash scripts/preparar_nuvem.sh --aqui"
  [ "$MODO" = "--aqui" ] && exit 1
  exit 0
fi

echo "Plantão ao Vivo: o preparo da máquina FALHOU. Fim do registro ($REGISTRO):"
tail -n 15 "$REGISTRO"
echo "Antes de gerar qualquer documento, rode: bash scripts/preparar_nuvem.sh --aqui"
# no gancho da sessão a falha não pode derrubar a sessão: o aviso acima chega ao Claude
[ "$MODO" = "--aqui" ] && exit 1
exit 0
