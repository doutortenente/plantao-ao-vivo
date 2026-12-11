# sync — pasta do plantão sincronizada com o OneDrive (rclone, Tijolão)

Pedido de 22/11/2026: o material que o Dr. sobe no OneDrive chega ao Tijolão, e a entrega volta para o OneDrive, sem
ele fazer nada. A pasta do plantão no OneDrive é sempre uma subpasta de `000_PLANTÂO_AO_VIVO/`.

## Quando roda

Só quando o Claude chama, no Tijolão (Desktop Commander):

```bash
python3 ~/.local/bin/plantao_sync.py -v
```

- no começo do plantão, antes de ler o material: desce e gera as páginas;
- depois de pôr a entrega em `<plantão>/outputs/`: sobe.

**Sem timer.** Ele não quer nada rodando a cada 2 minutos: o timer do systemd instalado na manhã de 22/11/2026 saiu
no mesmo dia, a pedido dele.

## O que cada rodada faz

1. **Arquiva**: `000_PLANTÂO_AO_VIVO/` fica só com o plantão vigente (a pasta com a data mais recente no começo do
   nome, `DD-MM-AA-…`). As anteriores vão para `Plantao-ao-vivo-historico/` quando já estão 12 h sem mexida. É um
   move dentro do OneDrive: nada é apagado. Pasta sem data no começo do nome não é tocada.
2. **Desce**: `000_PLANTÂO_AO_VIVO/<plantão>/` → `~/Downloads/DOCS-E-RASCUNHOS-PLANTOES/<plantão>/`. Cópia, nunca
   espelho: o que sumir da nuvem não some do PC. `--update`: arquivo mais novo no PC não é sobrescrito.
3. **Páginas**: PDF escaneado (sem camada de texto) ganha as páginas em JPEG em `<plantão>/paginas-jpg/` (controles
   em cor, 200 dpi; o resto em cinza, 180 dpi). É por elas que o Claude lê o material: o PDF de 20 MB não passa pela
   ponte de arquivos (timeout em 22/11/2026).
4. **Sobe**: `<plantão>/outputs/` do PC → a mesma pasta no OneDrive, esteja ela no vigente ou no histórico. Pasta que
   não existe em nenhum dos dois não é criada. `paginas-jpg/` não sobe.
5. **Banco** (11/12/2026): o arquivo do banco dos plantões (`~/Downloads/DOCS-E-RASCUNHOS-PLANTOES/banco/plantao.duckdb`)
   e a cópia dele em `Plantao-ao-vivo-historico/banco/` ficam iguais: vale o mais novo dos dois, nas duas direções.
   Só esse arquivo é copiado. Banco aberto para escrita (existe um `plantao.duckdb.wal` ao lado) não é copiado nessa
   rodada. Erro neste passo vai para o log e não muda o resultado dos outros quatro.

Log: `~/.local/state/plantao-sync.log`. Duas rodadas nunca se sobrepõem (trava em `$XDG_RUNTIME_DIR`, ou `/tmp`).

## Instalar (no Tijolão)

```bash
install -m 755 src/plantao_ao_vivo/entrega/plantao_sync.py ~/.local/bin/plantao_sync.py
```

Conferir: `python3 ~/.local/bin/plantao_sync.py --dry-run -v` mostra o que faria; `tail ~/.local/state/plantao-sync.log`
mostra o que fez.

## Configuração

Variáveis de ambiente, com os padrões entre parênteses: `RCLONE` (`~/.local/bin/rclone`; sem esse arquivo, o
`rclone` que estiver no PATH, que é o caso da sessão na nuvem), `PLANTAO_REMOTO`
(`onedrive:000_PLANTÂO_AO_VIVO`), `PLANTAO_HISTORICO` (`onedrive:Plantao-ao-vivo-historico`), `PLANTAO_LOCAL`
(`~/Downloads/DOCS-E-RASCUNHOS-PLANTOES`), `PLANTAO_LOG`, `PLANTAO_BANCO` (o arquivo do banco no PC; padrão
`<PLANTAO_LOCAL>/banco/plantao.duckdb`) e `PLANTAO_BANCO_REMOTO` (a pasta dele no OneDrive; padrão
`<PLANTAO_HISTORICO>/banco`).

Fora do Tijolão (sessão na nuvem): o `scripts/preparar_nuvem.sh` instala o rclone, mas a entrada no OneDrive não
vai junto, porque é dele. Sem ela o script para no primeiro passo com o erro do rclone (saída 1) e só escreve o log. O que
falta para ligar está em `docs/PENDENTE.md`, seção 11.

Substitui a etapa 2 do `docs/PLANO-N8N.md` (`rclone rcd` + n8n): o mesmo trabalho, sem servidor e sem timer.
