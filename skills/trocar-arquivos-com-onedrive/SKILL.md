---
name: trocar-arquivos-com-onedrive
description: Use quando for preciso baixar do OneDrive o material ou as entregas de um plantão, subir para lá os arquivos gerados ou a leitura, mover plantão antigo para o histórico, ou quando faltar a pasta PASTA_DOS_PLANTOES para os testes.
---

# Trocar arquivos com o OneDrive

O material do plantão mora em `000_PLANTÂO_AO_VIVO/<plantão>/`, no OneDrive do Dr. Nicolas. O caminho é o conector Composio (skill `using-composio`, se estiver instalada). Baixar é livre. **Subir só arquivo novo, nunca por cima. Mover só com o "prosseguir" dele.**

| No OneDrive | Aqui |
|---|---|
| `<plantão>/inputs/` | `P/inputs/` |
| `<plantão>/outputs/` | baixar para a pasta de saída `S`; subir da `S` só a rodada entregue |
| `<plantão>/leitura/` | `P/leitura/` |
| `<plantão>/<plantão do turno seguinte>/` | outra pasta `P`, com o mesmo desenho |

`P` = `~/plantao-ao-vivo-dados/plantoes/<plantão>/`. `S` = `~/plantao-ao-vivo-dados/saidas/<AAAA-MM-DD-utiN-turno>/`.

## Baixar

Listar e pedir o link de cada arquivo em `COMPOSIO_REMOTE_WORKBENCH`. A resposta crua traz o e-mail da conta: silenciar a saída e imprimir só o que se usa.

```python
import contextlib, io

def onedrive(ferramenta, **campos):
    with contextlib.redirect_stdout(io.StringIO()):
        resposta, erro = run_composio_tool(ferramenta, campos)
    if erro:
        raise RuntimeError(erro)
    return resposta["data"]

def listar(caminho):
    itens, pagina = [], {}
    while True:
        dados = onedrive("ONE_DRIVE_LIST_FOLDER_CHILDREN", folder_path=caminho, use_me_drive=True, top=200, **pagina)
        itens += dados["value"]
        if not dados.get("next_page_token"):
            return itens
        pagina = {"page_token": dados["next_page_token"]}

for item in listar("/000_PLANTÂO_AO_VIVO/<plantão>/inputs"):
    if "folder" in item:
        print("PASTA", item["name"])
        continue
    baixado = onedrive("ONE_DRIVE_DOWNLOAD_FILE", item_id=item["id"], file_name=item["name"])
    print(item["name"], item["size"], baixado["content"]["s3url"])
```

O link vale 1 hora. Baixar nesta máquina, um por arquivo:

```bash
curl -sSfL -o "$P/inputs/<nome>" "<s3url>" && stat -c '%s %n' "$P/inputs/<nome>"
```

**Conferir:** o tamanho é igual ao `size` da lista. Word e Excel trazem também `item["file"]["hashes"]["sha256Hash"]`, para comparar com `sha256sum` (maiúsculas). Tamanho diferente: baixar de novo.

- O circunflexo de `PLANTÂO` faz parte do nome.
- Entrar em toda subpasta que a lista mostrar.
- Baixar para `S` só o que ainda não está lá: `gerar` conta a versão por essa pasta.
- `inputs/` e `outputs/` dele são só leitura aqui também.

## Subir (depois de entregar)

Subir escreve na conta dele. Faz parte da entrega que ele pediu; fora dela, perguntar antes. O que sobe: os `.docx`, o `.pdf` e a planilha da rodada entregue, para `outputs/`; e os arquivos de `P/leitura/`, sem `formularios/`, para `leitura/`.

1. **Olhar o que já existe** com `listar` e tirar da fila o que já está lá.
2. **Pasta que falta:** `ONE_DRIVE_ONEDRIVE_CREATE_FOLDER` com `name`, `parent_folder` (caminho) e `conflict_behavior: "fail"`.
3. **Cada arquivo**, por um dos dois caminhos:

| Onde está o arquivo | Como |
|---|---|
| Já no armazenamento do Composio (tem `s3key`) ou numa URL pública | `ONE_DRIVE_ONEDRIVE_UPLOAD_FILE` com `file` ou `source_url`, `folder` (caminho) e `conflict_behavior: "fail"` |
| Nesta máquina | Sessão de envio do Microsoft Graph, abaixo |

`COMPOSIO_PROXY_EXECUTE`, com `toolkit_slug` `one_drive`, método `POST`, no endereço

`/me/drive/root:/000_PLANTÂO_AO_VIVO/<plantão>/outputs/<arquivo>:/createUploadSession`

e corpo `{"item": {"@microsoft.graph.conflictBehavior": "fail"}}`. A resposta traz `uploadUrl`, que dispensa senha e vale para aquele arquivo só: não guardar nem mostrar. Então, nesta máquina:

```bash
tamanho=$(stat -c %s "$arquivo")
curl -sSf -T "$arquivo" -H "Content-Range: bytes 0-$((tamanho-1))/$tamanho" "$uploadUrl"
```

Vale para arquivo de até 60 MB. 201 é criado; 409 é nome que já existe.

4. **Conferir** com `listar`: nome e tamanho iguais aos daqui.

**`fail` recusou?** O nome já existe lá. Não trocar para `replace` nem para `rename`: o conteúdo novo sai com a versão seguinte do `gerar`. Arquivo de `leitura/` que mudou depois de subir: copiar com o sufixo `-v2` no nome só para o envio.

**Envio que deu erro no meio:** listar antes de repetir. Pode ter chegado.

## Mover o plantão antigo

Em `000_PLANTÂO_AO_VIVO/` fica só o plantão vigente. Os anteriores, com 12 h sem mexida, vão para `Plantao-ao-vivo-historico/`. Nada roda sozinho:

1. Listar as pastas candidatas, com a data da última mexida (`lastModifiedDateTime`).
2. Mostrar a lista e esperar o "prosseguir".
3. `ONE_DRIVE_MOVE_ITEM` com `itemId` e `parentReference: {"id": <id da pasta do histórico>}`, uma por vez. Conferir com `listar`.

Nunca apagar.

## Para os testes

`PASTA_DOS_PLANTOES` é a pasta com os plantões de prova, cada um com `inputs/`, `outputs/` e `leitura/`. Baixar os três com a receita acima. Os nomes estão em `testes/conftest.py`.

## Erros comuns

| Sintoma | Causa |
|---|---|
| Pasta "não existe" | Faltou o circunflexo de `PLANTÂO`, ou é uma subpasta do plantão anterior |
| A lista veio curta | Faltou seguir `next_page_token` |
| `curl` com erro 403 | O link venceu (1 hora). Pedir outro |
| Arquivo com "1" no fim do nome no OneDrive | Subiu com o padrão `rename`. Usar sempre `fail` |
