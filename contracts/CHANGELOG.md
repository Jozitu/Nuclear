# Changelog de Contratos — Back-end v0.2

> Para o front-end: após puxar `main`, rode `npm --prefix frontend run sync-api` para regenerar `frontend/src/types/api.ts`.

## Compatibilidade
- Todos os 8 schemas originais (`CotacaoProjeto`, `CotacaoProjetoCreate`, `ItemRequisitado`, `ItemRequisitadoCreate`, `PropostaBruta`, `LinhaNormalizada`, `ProjectMatrixResponse`, `QuoteUploadResponse`) e todas as rotas e `operationId`s anteriores foram **preservados sem remoção nem renomeação**.
- Os campos de `LinhaNormalizada.origem_referencia` e `LinhaNormalizada.origem_trecho` alimentam a gaveta lateral de origem; `LinhaNormalizada.alertas[]` substitui o uso de `alerta_divergencia` (que segue mantido preenchido por retrocompatibilidade).
- `IncotermCode` agora aceita `EXW`, `FCA`, `FOB`, `CFR`, `CPT`, `CIF`, `CIP`, `DAP` e `DDP`.
- `moeda_original` em `POST /projects/{project_id}/quotes/upload` aceita maiúsculas/minúsculas e aliases (`RMB` → `CNY`, `US$` → `USD`, `R$` → `BRL`).

## Rotas Novas
- `PATCH /projects/{project_id}` (`CotacaoProjetoUpdate`): atualiza nome, UF, modal, câmbios (`USD`/`EUR`/`CNY`), seguro padrão e despesas aduaneiras, recalculando o projeto inteiro.
- `DELETE /projects/{project_id}` (`204`).
- `DELETE /projects/{project_id}/items/{item_id}` (`204`): remove item e refaz o pareamento automático.
- `GET /projects/{project_id}/quotes/{proposta_id}` (`PropostaDetalhe`): retorna proposta + suas linhas normalizadas.
- `POST /projects/{project_id}/quotes/{proposta_id}/reprocess` (`QuoteUploadResponse`): reprocessa extração e normalização.
- `DELETE /projects/{project_id}/quotes/{proposta_id}` (`204`): remove proposta, linhas e arquivo salvo.
- `PATCH /projects/{project_id}/lines/{linha_id}` (`LinhaUpdate`): ajusta manualmente `item_requisitado_id` (aceita `null`), `ncm`, quantidade, unidade, preço ou descrição e recalcula a proposta.
- `GET /ncm`, `GET /ncm/{codigo}`, `PUT /ncm/{codigo}` (`NcmAliquota` / `NcmAliquotaUpsert`): consulta e cadastra alíquotas de II, IPI, PIS e COFINS por NCM de 8 dígitos.

## Campos Adicionados
- **`CotacaoProjeto` / `CotacaoProjetoCreate`:** `taxa_cambio_eur_brl`, `taxa_cambio_cny_brl`, `seguro_pct_padrao`, `despesas_aduaneiras_brl`.
- **`POST /projects/{project_id}/quotes/upload` (Form opcional) & `PropostaBruta`:** `frete_internacional`, `seguro`, `custos_origem`, `desconto_global_pct`, `avisos[]`, `erro_extracao`.
- **`QuoteUploadResponse`:** `avisos[]`, `linhas_revisao`.
- **`LinhaNormalizada`:** `quantidade_original`, `unidade_original`, `preco_unitario_brl`, `valor_aduaneiro_brl`, `ii_brl`, `ipi_brl`, `pis_cofins_brl`, `icms_brl`, `despesas_brl`, `afrmm_brl`, `custos_origem_brl`, `origem_trecho`, `revisao_necessaria`, `pareamento_manual`, `aliquotas_estimadas`, `alertas[]`.
- **`ProjectMatrixResponse`:** `resumo[]` (`ResumoItem`), `fornecedores[]` (`ResumoFornecedor`), `alertas[]`.
