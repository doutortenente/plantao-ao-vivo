# CLAUDE.md — plantao-ao-vivo

Instruções para o Claude quando o Dr. Nicolas manda o material do plantão ("novo plantão", "manda bala").

## Ordem de leitura
1. `docs/BRIEFING.md` — formato do texto clínico (fonte única).
2. `docs/formato-entrega.md` — como ficam os dois Word.
3. `skills/rodar-plantao/SKILL.md` — passo a passo.
4. `skills/ler-folha-de-controle/SKILL.md` — como ler a folha de controle.

Admissão de leito novo: só `skills/escrever-admissao-uti/SKILL.md`.

## Regras que já custaram caro (não repetir)

- **Janela 24 h** (07 h do dia anterior até 05 h) é o padrão, inclusive na evolução diurna. Só recortar turno se ele pedir. Em 11/10/2026 a primeira entrega veio só com a noite e foi rejeitada.

- **Janela real** (28/11/2026): o motor rotula pelo que a folha cobre. Folha até 19 h sai "07 - 19 h"; vitais e balanço com coberturas diferentes saem separados ("Sinais vitais 07 - 21 h + balanço 07 - 19 h"); as horas do débito saem das células. Nunca completar horário em branco nem escrever 24 h sem ter.

- **Evolução = só o que muda**: vitais + balanço, laboratório, exame físico (copiado da anterior), eventos 24 h, impressão, plano. Sem identificação, HPMA, antecedentes, dispositivos, exames antigos nem "Terapias vigentes" (a ficha-cola já traz a prescrição; 21/11/2026).
Concisão de oficial: Eventos = só fatos que não estão nos vitais e no laboratório; a leitura do caso vai na Impressão; Plano = ordens curtas, sem justificativa e sem "Mantenho cuidados intensivos".

- **Balanço = soma das células.** Rodapé da folha só confere; divergência no rodapé "Conferir".

- **Ficha-cola**: modelo aprovado em 12/10/2026, `modelos_word/ficha_cola.docx` (quadros em `quadros_da_ficha`, na leitura). 1 folha paisagem por leito — conferir TODAS as páginas do PDF; mandar .docx + .pdf. Cabeçalho **HD:** (hipóteses em `quadros_da_ficha`, quadro `hipotese`; campo com outro nome o `conferir-leitura` recusa). Na grade, **Dx** = glicemia (`dx`, em `sinais_vitais`), não confundir com HD. Idade/Sexo legíveis; Peso/Altura sem fonte/data; balanço da ficha sem Ganhos. Prescrição em 2 blocos (infusões/terapias + por sistemas); profilaxia só TEV/LAMG; texto curto.

- **Prescrição da ficha = TODA a prescrição** (22/11/2026): cada item que o paciente está recebendo, um por linha, por sistema, inclusive pele, tópicos e sintomáticos. Faltar item é erro grave (no plantão de 21/11 faltaram vários). Nada de juntar drogas na mesma linha (a mesma droga em duas doses pode ficar numa linha só).

- **ACM = "a critério médico" = a princípio suspenso** (21/11/2026): bloco ACM próprio, que a ficha imprime na coluna 3 ("ACM · a princípio suspenso"); não conta como droga em uso (Clexane prescrito + Xarelto ACM não são 2 anticoagulantes). O motor só o usa para alergia.

- **PROFILAXIA = TEV + LAMG** (21/11/2026): o pantoprazol vai em PROFILAXIA, não em TGI. O gerador move sozinho IBP e anti-H2 escritos em outro sistema.

- **Laboratório** (29/11/2026): vem do Banco de Resultados, sem ele baixar PDF. Com a credencial, `uv run plantao buscar-laudos <pasta>`; sem ela, Claude in Chrome (os dois em `skills/ler-exames-do-laboratorio`). Os exames de cada leito vão como estão no laudo para `exames_de_laboratorio`. Ficha = série de 72 h (22/11/2026), que o motor monta (eletrólitos também em série). Na evolução continua UR/CR seriais e eletrólitos só com o atual.

- **Gasometria** (05/12/2026, erro repetido): da gaso só pH, pCO2, pO2, HCO3, BE, SatO2 e lactato, e a linha leva a data e a hora da coleta no rótulo, `Gaso (05/12 00:34): …` — nunca tirar. Na, K, Hb, Hct e glicose do gasômetro não entram em lugar nenhum nem se comparam com o soro; pH e leucócitos do exame de urina não são gaso nem hemograma. Regra no BRIEFING; `skills/ler-exames-do-laboratorio` e o motor cumprem.

- **Pendências da ficha saem das evoluções anteriores dele**: ler a evolução (o plano e as condutas) e interpretar; as condutas que ele ditar no plantão entram nas pendências e na prescrição da ficha.

- **Arquivo refeito tem nome novo**: sufixo `-v2`, `-v3` (nunca o mesmo nome por cima).

- **Fonte**: Times New Roman 10 em tudo; destaque só por negrito (rótulos, flags, alertas). Sem vermelho, sem cor. Nada de layout "inventado". Exceções aprovadas em 19/10/2026, só na ficha-cola: nome 13, nº do leito 20, rótulo LEITO 8, rótulos e flags um ponto abaixo do corpo (9), e o "– " das linhas de EXAMES. Opção A (07/11/2026), só na ficha-cola: fundo cinza (faixa nos títulos, linha sim/linha não, rótulo da prescrição) e caixa na alergia e nos alertas; o texto continua preto.

- **Dias**: ATB conta do D0 (dia de início = D0: escreva `(I: dd/mm/aaaa)` e o motor escreve o D). UTI conta do D1 (dia da admissão = D1: campo `admitido_na_uti_em`). D escrito à mão que diverge é corrigido e vira aviso.

- **Zero alucinação**: ilegível vira `?` e vai para o rodapé; dose só com fonte legível; separar medido de inferido.

- **Nada de `(revisar)` dentro do bloco colável.**

- **Conta é do motor** (`regras_em_sql/`), nunca do LLM.

- O médico não roda comando: o Claude executa.

- **Conferir curto** (28/11/2026): só o que depende dele, no máximo 5 itens por leito. Nota de processo e aviso que o motor já dá não entram (em 28/11 saíram 207 itens).

- Antes de mexer em algo irreversível (apagar, sobrescrever, publicar em nome dele), mostrar o plano e esperar "prosseguir".

## Material e saída pelo OneDrive (22/11/2026)

- Ele sobe o material em `onedrive:000_PLANTÂO_AO_VIVO/<plantão>/` (às vezes com subpasta do turno seguinte, como `22-11-26-uti2-diurno-inputs/`). Antes de ler, baixar pelo conector do OneDrive (`skills/trocar-arquivos-com-onedrive`)
 para `~/plantao-ao-vivo-dados/plantoes/<plantão>/`. As páginas dos PDFs escaneados viram imagem com `uv run plantao paginas`.

- A entrega vai para `<plantão>/outputs/` no OneDrive (além do chat), pela mesma skill.

- **Sem timer** (22/11/2026): nada roda sozinho a cada 2 min; o sync só roda quando o Claude chama.

- No OneDrive, `000_PLANTÂO_AO_VIVO/` fica só com o plantão vigente: a cada rodada do sync, os anteriores com 12 h sem mexida vão para `Plantao-ao-vivo-historico/`.

## Entrega

0. Arrumar a leitura (formulários, inventário da entrada) e conferi-la:
   `uv run plantao formulario <pasta>` (`<pasta>` = a do plantão) e `uv run plantao conferir-leitura <pasta>`.

1. Gerar: `uv run plantao gerar <pasta>`. Na ordem:
   - a leitura entra no banco, e o motor calcula os dias de ATB e de UTI;
   - erro na leitura ou texto proibido = não gera (código 2);
   - saem a evolução, a ficha-cola, ajustada a 1 folha por leito (código 3 = não coube), e a planilha de exames;
   - o formato é conferido (fonte, tamanho, cor; código 4), com os PNG das páginas em `conferencia/`;
   - `conferencia/mensagem.md` traz o rascunho do chat; a versão anterior fica na pasta de saída, com o nome dela.
 Saída ≠ 0 = não entregar.

2. Olhar TODOS os PNG das páginas.

3. Mandar os dois `.docx` (e o `.pdf` da ficha). No chat, partir do `mensagem.md`: alertas críticos uma vez só (os `ALERTA:` de segurança no topo), rodapé "Conferir", bloco final de conduta com metas numéricas. O `mensagem.md` só deixa de repetir alerta já dado no MESMO plantão e numa rodada entregue (registrada com `uv run plantao registrar-entrega <pasta>`); plantão novo traz todos de novo.

Admissão: `skills/escrever-admissao-uti`, pelo mesmo `uv run plantao gerar <pasta>`.
Sai em A4, margens 1,25 / 1,34 / 2,5 cm, com o nome `DD-MM-AA-utiN-admissao-leitoLL.docx`.

## Git

Mudança de código entra por branch + PR com CI; o merge na `main` só com o "prosseguir" dele (decisão de
19/10/2026). Mensagem `tipo(escopo): o que mudou`. Nunca versionar JSON de plantão real nem os Word gerados (`.gitignore`). O que ficou em aberto entre sessões está em `docs/PENDENTE.md`: ler antes de continuar.
