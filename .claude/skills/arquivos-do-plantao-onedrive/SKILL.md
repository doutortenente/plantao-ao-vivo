---
name: arquivos-do-plantao-onedrive
description: >
  Baixa do OneDrive o material do plantão e sobe a entrega de volta, pelo conector Composio one_drive. Use no começo de
  todo plantão ("novo plantão", "manda bala", "subi o material", "está no OneDrive"), depois de gerar os documentos,
  quando o Dr. Nicolas pedir um arquivo de plantão antigo, e para arquivar plantão antigo. Nunca apaga nem
  sobrescreve arquivo no OneDrive.
---

# Arquivos do plantão no OneDrive

## Onde fica cada coisa

| Pasta no OneDrive | O que tem |
|---|---|
| `000_PLANTÂO_AO_VIVO/<plantão>/` | Plantão vigente. O nome começa pela data: `DD-MM-AA-utiN-not`, `DD-MM-AA-utiN-diurno`. |
| `<plantão>/inputs/` | Material que ele subiu. Às vezes há a subpasta do turno seguinte, com `inputs/` e `outputs/` dela. |
| `<plantão>/outputs/` | A entrega. |
| `Plantao-ao-vivo-historico/` | Plantões anteriores. |

O nome da pasta é esse mesmo, com `Â` em `PLANTÂO`: copiar como está. Material solto na pasta do plantão, fora de
`inputs/`, também conta. Pasta sem data no começo do nome: perguntar a ele o que é, uma vez.

## Ferramentas

Tudo pelo Composio, conector `one_drive`, na conta dele. Achar a ferramenta com `COMPOSIO_SEARCH_TOOLS` (listar pasta,
baixar arquivo, subir arquivo, mover item) e usar os parâmetros que ela mostrar, sem adivinhar nome nem campo. Para ler e
baixar já há a receita salva
`one-drive-ler-e-baixar-os-arquivos-de-um-plantao-000-plantao-ao-vivo-70bd11bf76dc`: carregar com `COMPOSIO_USE_SKILL` e
seguir. Sem conexão ativa: mandar a ele o link de conexão, uma vez, e parar.

Nada roda sozinho: não há timer, e estes passos só acontecem quando o Claude os faz.

## 1. Baixar o material

1. Listar `000_PLANTÂO_AO_VIVO/`. O vigente é o de data mais recente no nome. Mais de um possível: vale o que ele citou.
2. Listar o plantão e as subpastas até o fim (seguir a paginação).
3. Baixar para uma pasta local **fora do repositório**, com a mesma estrutura:
   `<pasta local>/<plantão>/inputs/`, `<pasta local>/<plantão>/outputs/`.
4. Conferir cada arquivo: tamanho local igual ao da listagem. Diferente ou faltando: baixar de novo; persistindo, dizer no
   chat o que faltou e não ler como se estivesse completo.
5. Gerar as páginas dos PDF escaneados e o inventário, uma vez por pasta com material:
   `uv run plantao organizar-material <pasta local>/<plantão>/inputs --saida <pasta local>/<plantão>/preparo`.
   Ler as folhas pelas imagens, não pelo PDF de 20 MB.

Arquivo com o mesmo nome e data mais nova no OneDrive: ele trocou o material. Baixar com outro nome ao lado do antigo e
dizer no chat; a versão antiga pode ser a entrada certa.

## 2. Subir a entrega

1. Só depois de `uv run plantao gerar` sair com 0 e de todas as páginas terem sido olhadas.
2. Vão os `.docx` da evolução e da ficha-cola, o `.pdf` da ficha-cola, a planilha de exames e, se houver, a admissão. Não
   sobem: JSON do plantão, `mensagem.md`, imagens, `preparo/` e `historico/`.
3. Destino: `<plantão>/outputs/`, a do turno certo. Se `outputs/` não existe, criar dentro da pasta do plantão. Não criar
   pasta de plantão nova.
4. Subir sempre com `conflict_behavior: fail`. Nome que já existe não é sobrescrito, nem com a versão melhor.
5. Arquivo refeito ganha sufixo antes da extensão: `-v2`, depois `-v3` (olhar na listagem qual é o próximo). Todos os
   arquivos refeitos na mesma rodada, com o mesmo número.
6. Listar `outputs/` de novo e conferir nome e tamanho. Só então dizer que subiu. Falhou: tentar de novo; persistindo,
   avisar no chat e mandar os arquivos por lá.

## 3. Arquivar plantão antigo

A cada rodada desta skill (regra dele de 22/11/2026). `000_PLANTÂO_AO_VIVO/` fica só com o plantão vigente; os anteriores
com 12 h sem mexida vão para `Plantao-ao-vivo-historico/`.

1. Listar os plantões anteriores com a data da última mudança e dizer no chat, numa linha, quais vão ser movidos.
2. Conferir que não existe pasta com o mesmo nome em `Plantao-ao-vivo-historico/`. Se existir, parar e dizer.
3. **Mover** a pasta inteira. Nunca copiar e apagar.
4. Listar o histórico e conferir que a pasta está lá, com o mesmo número de arquivos.

## Regras

- Nunca apagar arquivo ou pasta no OneDrive. Se ele pedir para apagar, mostrar o que sairia e esperar "prosseguir".
- Nunca sobrescrever, renomear ou editar o que ele subiu.
- O material e a entrega têm dado de paciente: nada entra no repositório nem vai para outro serviço.
