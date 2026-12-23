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

## O que cada rodada do sync faz

1. **Arquiva**: `000_PLANTÂO_AO_VIVO/` fica só com o plantão vigente (a pasta com a data mais recente no começo do
   nome, `DD-MM-AA-…`). As anteriores vão para `Plantao-ao-vivo-historico/` quando já estão 12 h sem mexida. É um
   move dentro do OneDrive: nada é apagado. Pasta sem data no começo do nome não é tocada. Se o histórico do OneDrive
   não puder ser lido, nada é arquivado naquela rodada do sync, para não gravar por cima do que já está guardado.
2. **Desce**: `000_PLANTÂO_AO_VIVO/<plantão>/` → `~/Downloads/DOCS-E-RASCUNHOS-PLANTOES/<plantão>/`. Cópia, nunca
   espelho: o que sumir da nuvem não some do PC. `--update`: arquivo mais novo no PC não é sobrescrito.
3. **Páginas**: PDF escaneado (sem camada de texto) ganha as páginas em JPEG em `<plantão>/paginas-jpg/` (controles
   em cor, 200 dpi; o resto em cinza, 180 dpi). É por elas que o Claude lê o material: o PDF de 20 MB não passa pela
   ponte de arquivos (timeout em 22/11/2026). Detalhes em "As páginas", abaixo.
4. **Sobe**: `<plantão>/outputs/` do PC → a mesma pasta no OneDrive, esteja ela no vigente ou no histórico. Pasta que
   não existe em nenhum dos dois não é criada. `paginas-jpg/` não sobe.

Log: `~/.local/state/plantao-sync.log`. Duas rodadas do sync nunca se sobrepõem (trava em
`$XDG_RUNTIME_DIR`, ou `/tmp`).

## As páginas

- **Todas da versão atual, ou nenhuma.** As páginas são geradas à parte e só entram em `paginas-jpg/` quando o PDF
  inteiro deu certo. Cada uma leva dentro uma marca (comentário do JPEG, não aparece na imagem) com o PDF de que saiu,
  a data dele e o total de páginas. PDF trocado (data diferente) ou com página faltando tem todas refeitas na rodada do
  sync seguinte; PDF trocado por um que não abre, ou por um com texto, fica sem nenhuma.
- **Nomes**: `controle.pdf` dá `controle-1.jpg`, `controle-2.jpg`… (`controle-01.jpg` quando passa de 9 páginas). PDF
  em subpasta leva o nome dela na frente (`diurno-inputs/controle.pdf` dá `diurno-inputs--controle-1.jpg`), e a
  extensão em maiúsculas fica no nome (`LAB.PDF` dá `LAB.PDF-1.jpg`). Dois PDFs que dariam o mesmo nome (`a/b.pdf` e
  `a--b.pdf`): só um ganha páginas, e o outro sai em `FALHA páginas`.
- **O que o sync apaga**: só página com a marca dele, do PDF que está refazendo (ou de um que saiu da pasta e tinha o
  mesmo nome de página) e a pasta provisória dele, `paginas-jpg/.gerando-…`, que sobra com páginas parciais se o sync
  for morto no meio da geração (computador desligado): sai na rodada do sync seguinte. Qualquer outro arquivo fica. A
  exceção é a troca: arquivo sem marca com o nome exato de uma página que o sync vai gravar é substituído por ela. Não
  pôr ali, à mão, imagem com nome de página.
- **Páginas da versão antiga do sync** não têm marca: na primeira rodada do sync depois da instalação, as de nome igual
  são substituídas. As que sobram (PDF que encolheu, que não abre ou que está em subpasta) não são apagadas, porque não
  dá para saber se foram postas à mão: saem em `AVISO páginas`. Não ler essas.

## Como ler o resultado

A **última linha** da tela diz se a rodada do sync ficou completa. Uma falha não para o resto: o que não depende dela
continua.

| Última linha | Código | O que fazer |
|---|---|---|
| `sync: rodada completa` | 0 | Nada: o material desceu e a entrega subiu. Com `, N aviso(s)` no fim, ler as linhas `AVISO`. |
| `sync: rodada INCOMPLETA, N falha(s)` | 1 | Ver a etapa em cada linha `FALHA` (abaixo). |
| `sync: NÃO rodou, outra rodada em andamento` | 0 | Nada desceu nem subiu por esta chamada: esperar e rodar de novo. |
| `sync: simulação completa, nada foi copiado` | 0 | Só com `--dry-run`; com falha, `sync: simulação INCOMPLETA, N falha(s)` e código 1. A simulação não gera páginas: PDF que não abre e poppler ausente só aparecem na rodada do sync de verdade. |
| nenhuma linha `sync: …` | qualquer | O script instalado é o antigo, e o código 0 dele não prova a cópia. Rodar com `-v` e procurar `ERRO`. Não é motivo para segurar a entrega. |

Cada falha sai como `FALHA <etapa>: <pasta ou arquivo>: <motivo>`, com ou sem `-v`, e fica no log como `ERRO`:

| Linha | O que quer dizer | O que fazer |
|---|---|---|
| `FALHA listar` | Não leu uma pasta do OneDrive. Se foi o vigente (ou falta o rclone), nada desceu nem subiu. Se foi o histórico do OneDrive, nada foi arquivado, e o resto seguiu. | Rodar de novo; persistindo, avisar no chat. |
| `FALHA descer` | O material daquela pasta pode não estar inteiro no computador. | Rodar de novo; persistindo, dizer no chat o que faltou. Não extrair como se estivesse completo. |
| `FALHA páginas` | O PDF escaneado ficou sem nenhuma página, nem as que o sync tinha gerado da versão anterior; ou outro PDF dá o mesmo nome de página. Se o alvo for `paginas-jpg/.gerando-…`, sobrou uma pasta provisória que não pôde ser apagada: não ler as páginas dela. | Dizer no chat qual PDF não foi lido. **Não segura a entrega.** |
| `FALHA arquivar` | Um plantão anterior continua no vigente. | Só arrumação. **Não segura a entrega.** |
| `FALHA subir` | A entrega não chegou inteira ao OneDrive; continua em `<plantão>/outputs/` no computador. | Rodar de novo; persistindo, avisar no chat e mandar os arquivos por lá. |
| `FALHA rodada` | Erro não previsto: a rodada do sync parou ali. O log tem o detalhe. | Não contar com nada que não apareça como feito no log; avisar no chat. |

`AVISO` não muda o código:

- `AVISO subir`: os `outputs/` daquela pasta não subiram, porque ela não foi achada no OneDrive (o sync não cria
  pasta), ou porque ela está fora do vigente e o histórico do OneDrive não pôde ser lido. Se for a do plantão, tratar
  como `FALHA subir`.
- `AVISO descer`: pasta do vigente sem data no começo do nome, ou nenhuma pasta com data; não desceu. Se for a do
  plantão, pedir no chat o nome `DD-MM-AA-…`.
- `AVISO páginas`: arquivos de `paginas-jpg/` com nome de página que o sync não gerou (versão antiga dele, ou postos à
  mão). Não ler como página do PDF; conferidos, apagar à mão. O aviso se repete enquanto estiverem lá.
- `AVISO arquivar`: a pasta já existe no histórico do OneDrive e ficou no vigente.
- `AVISO log`: o log não gravou; a rodada do sync seguiu.

## Instalar (no Tijolão)

Só depois do merge na `main`. O clone do computador (`~/src/plantao-ao-vivo`) tem mudanças locais: estes comandos
buscam a `main` e tiram dela só o script, sem trocar de branch nem mexer nos arquivos do clone.

```bash
git -C ~/src/plantao-ao-vivo fetch origin main
novo=$(mktemp)
git -C ~/src/plantao-ao-vivo show origin/main:sync/plantao_sync.py > "$novo" &&
  install -m 755 "$novo" ~/.local/bin/plantao_sync.py
```

**Conferir a versão instalada**: as duas somas têm de ser iguais.

```bash
sha256sum ~/.local/bin/plantao_sync.py
git -C ~/src/plantao-ao-vivo show origin/main:sync/plantao_sync.py | sha256sum
```

A soma que começa com `19c036bd8c1c` é a do script de 22/11/2026: esse sai com código 0 mesmo quando a cópia falha.

**Simulação que prova**: `python3 ~/.local/bin/plantao_sync.py --dry-run -v` não copia, não move nem apaga nada, e a
última linha tem de ser `sync: simulação completa, nada foi copiado`. Ela prova o script e o acesso ao OneDrive, não o
poppler: conferir à parte com `which pdftotext pdftoppm`. Depois, `tail ~/.local/state/plantao-sync.log` mostra o que
cada rodada do sync fez.

## Configuração

Variáveis de ambiente, com os padrões entre parênteses: `RCLONE` (`~/.local/bin/rclone`), `PLANTAO_REMOTO`
(`onedrive:000_PLANTÂO_AO_VIVO`), `PLANTAO_HISTORICO` (`onedrive:Plantao-ao-vivo-historico`), `PLANTAO_LOCAL`
(`~/Downloads/DOCS-E-RASCUNHOS-PLANTOES`), `PLANTAO_LOG`.

Substitui a etapa 2 do `docs/PLANO-N8N.md` (`rclone rcd` + n8n): o mesmo trabalho, sem servidor e sem timer.
