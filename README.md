# plantao-ao-vivo

Material do plantão de UTI entra; saem a evolução do dia e a ficha-cola em Word, prontas para o prontuário e para a
impressora. Também sai a nota de admissão do leito novo.

## O que entra e o que sai

| Entra | Sai |
|---|---|
| Evolução ou admissão anterior (`.docx` ou `.txt`) | Evolução do dia, completa, em Word |
| Folhas de controle e prescrições (PDF escaneado) | Ficha-cola em Word e PDF, 1 folha por leito |
| Laboratório, do Banco de Resultados ou de laudo em PDF | Rascunho do chat: alertas, "Conferir" e conduta |

Nomes dos arquivos e aparência: `docs/formato-entrega.md`. Texto clínico: `docs/BRIEFING.md`.

## Pipeline

```
material => JSON do plantão => validação => motor => Word => conferência
```

1. **Extração.** `gerador/preparar.py` arruma a pasta de entrada; `gerador/evolucao_anterior.py` lê os blocos fixos da
   evolução ou da admissão anterior; `skills/ler-exames-pelo-chrome` e `skills/ler-exames-pelo-n8n` trazem o
   laboratório. O Claude lê as folhas e a prescrição (`skills/ler-folha-de-controle`).
2. **Contrato.** O Claude monta o JSON com os números crus. Campos: `gerador/schema-plantao.md`; esquema:
   `gerador/contrato/plantao.schema.json`. `gerador/validar.py` recusa o que está fora.
3. **Motor** (`gerador/motor/`): máximo e mínimo, contagem de limiar, balanço pela soma das células, dias, dose das
   bombas, débito urinário, CLCR, checagens de segurança e o texto da evolução.
4. **Produtos.** `gerador/gerar_docx.py` gera a evolução e a ficha-cola, confere as duas e escreve
   `saida/mensagem.md`. `gerador/gerar_admissao.py` gera a admissão.

## Comandos

```
python3 gerador/preparar.py entrada/ --saida saida/preparo           # arruma a entrada
python3 gerador/evolucao_anterior.py anterior.docx                   # blocos fixos, em JSON
python3 gerador/labs_72h.py --valores labs-site.json --json          # série de 72 h da ficha-cola
python3 gerador/validar.py plantao.json                              # só valida
python3 gerador/gerar_docx.py plantao.json --saida saida/            # evolução + ficha-cola
python3 gerador/gerar_admissao.py nota.txt saida/                    # admissão
python3 gerador/motor/evolucao.py --demo                             # exemplo do motor, no terminal
python3 gerador/conferir_real.py <pasta do plantão>                  # confere contra as evoluções reais
python3 -m unittest discover -s tests                                # testes
```

Para experimentar: `python3 gerador/gerar_docx.py gerador/exemplo/plantao-exemplo.json --saida saida/`. Código de
saída 0 = pronto; os outros estão em `docs/formato-entrega.md`.

## Onde fica cada coisa

| Assunto | Arquivo |
|---|---|
| Como o Claude roda o plantão | `CLAUDE.md` e `skills/plantao/SKILL.md` |
| Texto da evolução e da admissão | `docs/BRIEFING.md` |
| Word, nomes de arquivo e ficha-cola | `docs/formato-entrega.md` |
| Campos do JSON | `gerador/schema-plantao.md` |
| Decisões, com data | `docs/DECISOES.md` |
| O que está em aberto | `docs/PENDENTE.md` |
| Instruções do projeto no claude.ai | `docs/instrucoes-projeto.md` |
| Mapa dos arquivos | `PROJECT_ANATOMY.md` |

As skills ficam em `skills/<nome>/`, com link em `.claude/skills/<nome>` para o Claude Code carregar.

## Requisitos

- Python 3.10 ou mais novo e `pip install -r gerador/requirements.txt`.
- LibreOffice (`soffice`) e poppler-utils (`pdfinfo`, `pdftoppm`, `pdftotext`) para o ajuste da ficha-cola, a
  conferência e o preparo.
- Testes: `pip install jsonschema`; node 18 ou mais novo para o leitor de exames; node com playwright para a página
  `extracao-web`. O teste sem a ferramenta dele é pulado.

Os arquivos de cada plantão (`entrada/`, `saida/`, JSON e Word) ficam fora do repositório, pelo `.gitignore`. O exemplo
versionado é fictício; as amostras de `skills/ler-folha-de-controle/references/amostras/` são folhas reais de 2026,
guardadas como referência de layout.
