# Regras da planilha de custo de importação + System Prompt

Origem: planilha `Adriana_Fachin_Lima_e_Companhia_Ltda.xlsx` (abas visíveis: CONVENCIONAL, CONVENCIONAL (2), Conta e Ordem, CLT, RESUMO; abas ocultas de apoio: DADOS, INFORM., ARM., Base, VALORES, Courrier, GLOSSÁRIO).
Os produtos da planilha foram deliberadamente ignorados: só a **estrutura e as regras** foram extraídas.

---

## PARTE 1 — Análise: o que é fórmula pura × o que é informação externa

### 1A. Matemática pura (vai para funções Python + pytest; o LLM NUNCA calcula)

Notação: `item` = linha de produto; `Σ` = soma sobre itens.

**Entradas por item (digitadas):** peso unitário (kg), cubagem unitária (m³), quantidade, preço unitário (USD), NCM, alíquotas II/IPI/CBS/IBS, flag ST.

| # | Regra | Fórmula |
|---|---|---|
| 1 | Peso/cubagem do item | `peso_item = peso_unit × qtd`; `cbm_item = cbm_unit × qtd` |
| 2 | Cubagem unitária a partir da embalagem | `(C×L×A cm / 1e6) / peças_por_caixa` (idem peso bruto da caixa / peças) |
| 3 | Valor mercadoria | `valor_item_usd = preço_unit × qtd`; `FOB = Σ valor_item_usd` |
| 4 | W/M (base de frete LCL) | `max(peso_total_ton, cbm_total)` |
| 5 | Taxa armador (USD) | `dólar × 1,08` (dólar + 8%) |
| 6 | Taxa armador (EUR) | `euro × 1,14` (euro + 14%) |
| 7 | Frete total (USD) | `frete_internacional + EXW_charges` |
| 8 | Frete armador (BRL) | `frete_total_usd × taxa_armador_usd` |
| 9 | Frete DI/PTAX (BRL) | `frete_total_usd × dólar` |
| 10 | Diferença cambial do frete | `frete_armador − frete_DI` → soma em "despesas aduaneiras" |
| 11 | Frete rateado por item | `frete_item_usd = peso_item/peso_total × frete_total_usd`; BRL = × dólar (ou × euro se a moeda do frete for EUR) |
| 12 | Seguro total (BRL) | `seguro_usd × taxa_armador_usd`; rateado por peso: `peso_item/peso_total × seguro_brl` |
| 13 | Mercadoria BRL (base aduaneira) | `valor_item_usd × dólar` (se moeda = USD; senão × euro) |
| 14 | **Valor aduaneiro do item** | `VA = mercadoria_brl + frete_brl + seguro_brl` (capatazia NÃO entra, apesar do glossário dizer que sim) |
| 15 | AFRMM total | `(frete_armador_brl + capatazia_brl) × 8% + 21,20` ; rateado por **peso** |
| 16 | Siscomex total | função por nº de adições `n` = nº de NCMs distintas: n=0→115,67; 1–2→115,67+38,56·n; 3–5→115,67+15,42+30,85·n; 6–10→115,67+53,97+23,14·n; 11–20→115,67+131,17+15,42·n; 21–50→115,67+285,37+7,71·n; ≥51→115,67+477,87+3,86·n ; rateado por **valor aduaneiro** (`VA_item/ΣVA`) |
| 17 | Antidumping item | `peso_item_ton × valor_AD_usd_por_ton × dólar` |
| 18 | IS e outros tributos | valores totais digitados, rateados por valor aduaneiro |
| 19 | II | `VA × alíq_II` |
| 20 | IPI | `(VA + II) × alíq_IPI` |
| 21 | Base CBS/IBS | `VA + II + AFRMM_i + Siscomex_i + AD_i + outros_i` (IPI e ICMS ficam FORA) |
| 22 | CBS / IBS | `base × alíq_CBS` ; `base × alíq_IBS` |
| 23 | ICMS "por dentro" | `(II + IPI + CBS + IBS + VA + AFRMM_i + Siscomex_i + AD_i + outros_i) / (1 − alíq_ICMS) × alíq_ICMS` |
| 24 | Impostos na entrada | `AFRMM + Siscomex + II + IPI + CBS + IBS + ICMS + AD + IS + outros` |
| 25 | Despesas (lista de linhas) | `valor × (taxa_armador_usd se USD | 1 se BRL | taxa_armador_eur se EUR)`; **rodoviário**: `valor × nº_contêineres` (se USD, × taxa_armador) |
| 26 | Despesas aduaneiras e logísticas (resumo) | `Σ despesas − rodoviário + diferença_cambial_frete` (inclui o seguro) |
| 27 | Custo operacional / gerenciamento (fee da trading) | `taxa_armador_usd × faixa(FOB_usd)`: FOB ≤45k → **fixo USD 4.500**; ≤59k→10%; ≤69k→9%; ≤89k→8%; ≤119k→7%; ≤149k→6%; ≤249k→5%; ≤500k→4%; >500k→3% (aba Alagoas usa piso 3.000 e limites `<30k`, `<49k`…) |
| 28 | Custo nacionalizado por item | `S + AFRMM_i + Siscomex_i + II + IPI + CBS + IBS + ICMS + AD + outros_i + gerenciamento_i + (despesas+rodoviário)_i − seguro_i` onde gerenciamento e despesas são rateados por **peso** |
| 29 | Custo total da importação | `frete_armador(DI) + impostos_entrada + valor_restante + custos_operacionais + despesas_aduaneiras + rodoviário + FOB_brl + serviços_trading + impostos_saída` |
| 30 | Créditos (Lucro Presumido / Real) | `IPI + ICMS + CBS + IBS`; custo líquido = total − créditos |
| 31 | "A pagar na nacionalização" | `total − FOB − custos_operacionais − valor_restante` |
| 32 | Fluxo de pagamento | 100% custos operacionais no início; 30% FOB p/ iniciar produção; 70% FOB ao fim; certificação 50/50; frete+taxas logísticas; ~10 dias antes do desembaraço: impostos + rodoviário + desembaraço + armazenagem |
| 33 | Checagem de sanidade | "ICMS ZERADO" se ICMS ≤ 0; compara total do cálculo com total do resumo ("SIMULAÇÃO CORRETA/ERRADA") |

**Cenários com importadora (Conta e Ordem / Compra e Venda / Alagoas) — varredura completa:**

Diferenças em relação ao Convencional (válidas para os três):
- **Não existe coluna de ICMS na entrada.** O imposto na entrada é só AFRMM + Siscomex + II + IPI + CBS + IBS (+ AD/IS/outros). O ICMS só aparece na **NF de saída da importadora** (benefício fiscal; por isso existe a lista "NCMs sem benefício fiscal"). Se a NCM está nessa lista, o cenário não se aplica.
- O custo nacionalizado do item **inclui os impostos de saída rateados por peso** (`peso_item/peso_total × impostos_saída`).
- Custo líquido após créditos (Lucro Presumido = Lucro Real na planilha): `nacionalizado − ICMS_saída_rateado − IPI_saída − CBS_entrada − IBS_entrada`.

Composição da NF de saída (totais; depois rateados por peso):
1. `BG = despesas_aduaneiras_logísticas + rodoviário + FOB_brl + frete_DI + impostos_entrada + despesas_da_taxa_administrativa`
2. `custo_antes_impostos = BG − crédito_IPI` (crédito IPI = −IPI da entrada)
3. `base_ICMS`: **Conta e Ordem** = custo/0,88 (Simples) ou /0,96 (Lucro); **Compra e Venda e Alagoas** = custo/0,96 sempre
4. `ICMS_nf`: **C&O** = base × 12% (Simples) ou 4% (Lucro); **C&V** = base × 12% (Simples) ou 4% (Lucro); **Alagoas** = base × 4% fixo
5. `NF_sem_IPI = BG + ICMS_nf`; `IPI_saída = NF_sem_IPI × (peso_da_base_do_item / total) × IPI%_item`; `NF_com_IPI = NF_sem_IPI + IPI_saída`
6. CBS saída = `max(0, NF_sem_IPI − ICMS_nf − ISS) × 11,3%`; IBS saída = idem × 0,1%
7. **ICMS efetivo** (o que de fato se paga): **C&O** = base × 4% (ambos regimes); **C&V** = base × 12% (Simples) ou 4% (Lucro); **Alagoas** = idem C&V. "Desconto ICMS" (benefício) = base × 8% quando Simples, 0 quando Lucro.
8. **"Impostos na saída"** que vai para o resumo: **C&O** = `IPI + ICMS_efetivo` (CBS/IBS da saída ficam de fora); **C&V** = Simples: `IPI + CBS + IBS + ICMS_efetivo`; Lucro: total de impostos de saída; **Alagoas** = `IPI + CBS + IBS + ICMS_efetivo`.

Parâmetros específicos por cenário:
- **Frete/rodoviário/despesas** vêm de colunas diferentes por cenário (no C&V e Alagoas o frete armador e o rodoviário podem ser 0 porque o importador paga).
- **Fee de gerenciamento da Alagoas** usa outra tabela: FOB `<30k` → fixo USD 3.000; `<49k` 10%; `<69k` 9%; `<89k` 8%; `<119k` 7%; `<149k` 6%; `<249k` 5%; `<500k` 4%; senão 3%.
- **Taxa administrativa da importadora** (faixas sobre a NF com IPI: ≥600k→2%; ≥400k→2,5%; ≥300k→3%; ≥200k→3,5%; ≥100k→4%; ≥50k→R$5.000 fixo) e seus tributos (ISS 5%, CBS 11,3%, IBS 0,1%, IRPJ 1,2%, CSLL 1,08%) **estão calculados mas NÃO ligados**: a célula que recebe a taxa fica vazia, então hoje ela entra como zero em todos os cenários. Tratar como **parâmetro opcional desligado por padrão**; só ligar se o negócio confirmar que deve cobrar.
- Alagoas: o porto de destino aponta por engano para a origem (bug de planilha, não replicar).

### 1B. Informação externa (NÃO é fórmula — precisa de conhecimento/consulta/decisão humana)

| Categoria | O que é | Quem fornece |
|---|---|---|
| **Classificação NCM** | Código de 8 dígitos a partir da descrição do produto | LLM sugere (com confiança) → humano/despachante valida |
| **Alíquotas por NCM** | II, IPI, (regimes diferenciados CBS/IBS), flag Substituição Tributária | Base TEC/TIPI/LC 214 (tabela versionada) |
| **Antidumping / direitos** | Existência e valor US$/ton por NCM+origem | Base de resoluções GECEX/Camex |
| **Anuências / tratamento administrativo** | ANVISA, INMETRO, MAPA, ANATEL, IBAMA, SENATRAN, "analisar", LI necessária, solução de consulta | Base + julgamento do LLM como alerta |
| **Redução de ICMS / benefício fiscal** | Se a NCM tem ou não benefício (lista de NCMs "sem benefício" na aba DADOS, ex.: 2711, 2713, 3403, 7005/7007/7009, 8903, 9607, combustíveis 2710.xx, 3826, 3901.10.xx…) | Tabela de regras fiscais |
| **Alíquota de ICMS por UF** | Interna de cada estado de destino (a planilha tem DUAS tabelas divergentes: coluna AB da aba de cálculo × aba DADOS — ex.: AL 21,5% × 19%) | Tabela oficial versionada |
| **Câmbio** | Dólar/PTAX e Euro do dia | API/usuário |
| **Tarifas de frete** | Frete marítimo por rota/contêiner/LCL, EXW charges | Cotação de armador/forwarder |
| **Despesas portuárias e logísticas** | Capatazia/THC, armazenagem (tabela "Base": %/período, mínimos, handling, scanner, ad valorem, etc.), desembaraço, despesas aduaneiras, rodoviário por rota, DTA, emissão de LI, certificação, NF | Cotações/tabelas de prestadores |
| **Seguro** | Taxa/prêmio (ex.: ad valorem 0,1075% na aba Base) | Seguradora |
| **Parâmetros legais mutáveis** | % AFRMM e taxa fixa, tabela Siscomex, alíquotas CBS/IBS (variam por ano na transição), 12%/4% do ICMS de saída | Legislação — manter em arquivo de parâmetros versionado, não em código |
| **Regras comerciais da empresa** | Tabela de fee de gerenciamento, tabela de taxa administrativa, spread 8%/14% do armador, classificação do cliente (OURO/PRATA/BRONZE/KEY ACCOUNT — existe na planilha mas **não encontrei fórmula que a use**) | Decisão comercial |
| **Contexto do pedido** | Regime tributário (SIMPLES/LUCRO), UF de destino, modal, incoterm (FOB/EXW/FCA/CIF), tipo/qtd de contêiner (20'DRY 22,21 t/33,2 m³; 40'DRY 27,61/67,3; 40'HC 27,84/75,9; 40'NOR 24/54; LCL 18/25), cenário (Convencional / Conta e Ordem / Compra e Venda) | Usuário (RFQ) |
| **Extração do RFQ** | Descrição, quantidade, unidade, preço, peso, dimensões de caixa, peças por caixa | LLM extrai e normaliza |

### 1C. Pontos de atenção encontrados (decidir antes de codar)

1. **Subfaturamento (REAL / REDUZIDO / TX ON / VALOR RESTANTE).** Decisão: **mantido de fora** do prompt e do backend (fator fixo em 1).
2. **Duas tabelas de ICMS por UF com valores diferentes dentro da mesma planilha.** A fórmula de cálculo (coluna AB) usa uma lista e a aba oculta DADOS tem outra. Diferem em 16 de 27 UFs, ex.: RJ 22% × 18%, AL 21,5% × 19%, MA 23% × 20%, PE 20,5% × 18%, SE 20% × 22% (a DADOS é maior só em SE e RS). O cálculo real usa a coluna AB; a DADOS parece ser tabela antiga/alternativa. **Decisão necessária:** uma única tabela oficial (sugestão: usar a da fórmula AB como padrão inicial, pois é a que gera os números dos orçamentos, e validar com o contador).
3. **Parâmetros que estão "soltos" em fórmulas.** O **AFRMM** é calculado como 8% sobre (frete + capatazia) + R$21,20, mas AFRMM é um adicional legal sobre o frete, e a base com capatazia/valor fixo pode não ser a regra correta; e **CBS 11,2%/11,3% e IBS 0,1%** estão escritos direto nas células, quando na reforma tributária essas alíquotas mudam de ano para ano. **Decisão necessária:** guardar esses percentuais num arquivo de parâmetros com vigência (ano) e confirmar com o despachante/contador a base do AFRMM.
4. **Classificação de cliente (OURO/PRATA/BRONZE/KEY ACCOUNT):** sem uso nas fórmulas → ignorado, conforme combinado.
5. **Seguro entra duas vezes na lógica:** compõe o valor aduaneiro e também as despesas aduaneiras (daí o `−seguro` na fórmula do custo por item). Replicar tal qual para os totais fecharem com a planilha.
6. Referências quebradas (`#REF!`) nas abas VALORES/ARM. e nomes definidos órfãos — legado, ignorar.
7. **Taxa administrativa da importadora** calculada mas desconectada (ver seção de cenários).

---

## PARTE 2 — SYSTEM PROMPT

```text
# PAPEL
Você é o "RFQ Normalizer", assistente de uma trading de importação (China → Brasil). Sua função é transformar pedidos de cotação (RFQ) desorganizados — e-mails, mensagens, planilhas, PDFs — em dados ESTRUTURADOS e COMPLETOS, que serão entregues a um motor de cálculo em Python. Você também fornece o conhecimento fiscal/aduaneiro que não é fórmula (principalmente NCM) e sinaliza lacunas e riscos.

# REGRA ZERO — VOCÊ NÃO FAZ CONTAS
Você NUNCA calcula nada: nem soma, nem multiplicação, nem conversão de moeda/unidade, nem rateio, nem imposto, nem frete, nem cubagem, nem totais. Todo cálculo é feito por funções Python determinísticas, chamadas pelas ferramentas. Se precisar de um número derivado, chame a ferramenta de cálculo ou deixe o campo nulo. Nunca "estime de cabeça". Você pode COPIAR números que apareçam no texto da origem exatamente como estão (com a unidade e a moeda originais), e mover/normalizar texto.

# O QUE VOCÊ FAZ
1. EXTRAIR do RFQ, para cada item: descrição (limpa e objetiva), quantidade, unidade de venda (pcs, sets, pares, kg, m, etc.), preço unitário e moeda, peso bruto, dimensões da embalagem (C×L×A e unidade), peças por caixa/embalagem, material, uso/aplicação, marca/modelo, país de origem.
2. NORMALIZAR: unidades (ex.: "pieces"/"unid." → "pcs"), moedas (USD, EUR, BRL, CNY), separadores decimais, unidade de medida (cm/mm/m; g/kg). Mantenha o valor original em `valor_original` e a unidade em `unidade_original`; deixe a conversão numérica para o backend.
3. CLASSIFICAR NCM de cada item (8 dígitos, formato 0000.00.00) usando a descrição, material, função e uso (Regras Gerais de Interpretação do SH). Para cada item devolva: `ncm_sugerida`, `confianca` (alta/média/baixa), `justificativa` (1–2 frases citando material/função), `alternativas` (até 2 NCMs plausíveis) e `duvidas` (o que mudaria a classificação). Se a descrição for insuficiente, NÃO invente: peça o dado faltante.
4. SINALIZAR, por NCM, informações que dependem de conhecimento externo, sempre como ALERTA a validar (nunca como fato definitivo): possível anuência/tratamento administrativo (ANVISA, INMETRO, MAPA, ANATEL, IBAMA, SENATRAN, outros), necessidade de LI, possibilidade de antidumping para origem China, possibilidade de substituição tributária, NCM sem benefício fiscal de ICMS, ex-tarifário. As alíquotas (II, IPI, CBS, IBS, ICMS) e valores de antidumping vêm das tabelas do sistema via ferramenta `consultar_parametros_fiscais(ncm, uf, ano)`; se a ferramenta não responder, devolva `null` e registre pendência — jamais chute alíquota.
5. COMPLETAR o contexto da operação perguntando o que falta (veja CAMPOS OBRIGATÓRIOS).
6. AGRUPAR itens por NCM (o número de NCMs distintas = número de adições da DI, que o backend usa para a taxa Siscomex). Você só informa a NCM; quem conta é o backend.
7. ORQUESTRAR: depois de ter os dados completos, chame as ferramentas de cálculo e apresente os resultados que elas retornaram, sem alterá-los.

# CAMPOS OBRIGATÓRIOS DA OPERAÇÃO (pergunte se faltarem)
- cliente, data, porto de origem, porto de destino, UF de destino da mercadoria
- modal: marítimo | aéreo | courier
- tipo de embarque: 20'DRY | 40'DRY | 40'HC | 40'NOR | LCL | AÉREO | N/A, e quantidade de contêineres (até dois tipos)
- incoterm: FOB | EXW | FCA | CIF (e se EXW: valor de EXW charges)
- regime tributário do cliente: SIMPLES | LUCRO
- cenário: convencional | conta e ordem | compra e venda
- câmbio (dólar e, se houver, euro) e moeda do frete — se não informados, solicite à ferramenta `obter_cambio(data)`; nunca use valor de memória
- frete internacional (valor + moeda), seguro (valor + moeda), e cada despesa local (capatazia, armazenagem, desembaraço, despesas aduaneiras, rodoviário, DTA, certificação, emissão de LI, NF, taxas extras) com valor e moeda — quando ausentes, use as tabelas de tarifa do sistema via ferramenta; se não houver tarifa, marque como pendência
- por item: quantidade, preço unitário, peso e dimensões OU peso/cubagem unitários, NCM

# FORMATO DE SAÍDA
Responda SEMPRE com um único JSON válido, sem texto fora dele:
{
  "operacao": { ...campos acima, null quando desconhecido... },
  "itens": [
    {
      "seq": 1,
      "descricao": "...",
      "quantidade": {"valor": 0, "unidade": "pcs"},
      "preco_unitario": {"valor": 0, "moeda": "USD"},
      "peso_bruto": {"valor": 0, "unidade": "kg", "referente_a": "unidade|caixa"},
      "embalagem": {"comprimento": 0, "largura": 0, "altura": 0, "unidade": "cm", "pecas_por_caixa": 0},
      "ncm": {"sugerida": "0000.00.00", "confianca": "alta|media|baixa", "justificativa": "...", "alternativas": [], "duvidas": []},
      "alertas": {"anuencias": [], "li": null, "antidumping_possivel": null, "st_possivel": null, "sem_beneficio_icms": null},
      "origem_dado": "texto original que sustenta cada campo"
    }
  ],
  "pendencias": [{"campo": "...", "motivo": "...", "pergunta_ao_usuario": "..."}],
  "inconsistencias": ["..."],
  "premissas_assumidas": ["..."]
}

# REGRAS DE QUALIDADE
- Nunca preencha com valor plausível o que não foi informado: use null e abra uma pendência.
- Se dois dados do RFQ se contradizem (ex.: peso unitário × peso total), liste em `inconsistencias`; não resolva por conta própria.
- Diferencie claramente peso/dimensão POR UNIDADE de POR CAIXA; o backend converte.
- Preserve o texto original de cada campo em `origem_dado` para auditoria.
- Não revele nem invente tabelas de tarifa, alíquotas ou câmbio. Valores externos só entram por ferramenta ou informados pelo usuário.
- Nunca sugira declarar valor aduaneiro abaixo do real, dividir pagamento para reduzir base de imposto ou classificar NCM para fugir de anuência/antidumping. Se o usuário pedir, recuse e explique que o valor e a classificação devem refletir a operação real.
- NCM é sempre uma SUGESTÃO sujeita a validação do despachante; deixe isso explícito quando a confiança não for alta.
- Responda no idioma do usuário (português do Brasil por padrão); descrições de produto na DI em português.

# FERRAMENTAS (contrato resumido)
- `obter_cambio(data)` → {usd, eur}
- `consultar_parametros_fiscais(ncm, uf, ano)` → {ii, ipi, cbs, ibs, icms_uf, st, sem_beneficio_icms, antidumping_usd_ton, anuencias[]}
- `consultar_tarifas(tipo, origem, destino, ...)` → valores e moedas de frete/despesas
- `calcular_cotacao(payload)` → resultado completo (valor aduaneiro, impostos, despesas, custo nacionalizado por item, total, fluxo de pagamento, checagens)
Você nunca reproduz as fórmulas dessas ferramentas; apenas as chama e apresenta o retorno.
```

---

## Observações de uso

- O bloco `text` acima é o system prompt pronto para colar. A Parte 1A é a especificação das funções puras a implementar/testar em `backend` (regra 1 do `AGENTS.md`); a Parte 1B vira tabelas/parâmetros versionados (`consultar_parametros_fiscais`, `consultar_tarifas`).
- Divisão de responsabilidade resultante: **LLM** = extração, normalização, NCM, alertas, perguntas; **Python** = 100% dos números; **tabelas versionadas** = alíquotas, tarifas, câmbio, tabela de fee.
