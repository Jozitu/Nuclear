"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useCallback, useEffect, useMemo, useState } from "react";
import { api, brl, type Linha, type Matriz } from "@/lib/api";
import { montar } from "@/lib/matrix";
import { ErrorBox, Field, Shell, btnCls, inputCls } from "@/components/ui";
import { NcmPanel } from "@/components/NcmPanel";

function EditarLinha({ projetoId, linha, m, onSaved, onError }: { projetoId: string; linha: Linha; m: Matriz; onSaved: () => void; onError: (msg: string) => void }) {
  const [busy, setBusy] = useState(false);

  async function salvar(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const f = new FormData(e.currentTarget);
    const item = String(f.get("item")) || null;
    const ncm = String(f.get("ncm") ?? "").trim();
    const body: { item_requisitado_id?: string | null; ncm?: string } = {};
    if (item !== (linha.item_requisitado_id ?? null)) body.item_requisitado_id = item;
    if (ncm && ncm !== (linha.ncm ?? "")) body.ncm = ncm;
    if (Object.keys(body).length === 0) return;
    setBusy(true);
    try {
      await api.updateLine(projetoId, linha.id, body);
      onSaved();
    } catch (err) { onError((err as Error).message); }
    setBusy(false);
  }

  return (
    <form onSubmit={salvar} className="mt-5 space-y-3 rounded border border-zinc-200 p-3 dark:border-zinc-800">
      <h3 className="text-sm font-medium">Ajuste manual</h3>
      <Field label="Item requisitado">
        <select name="item" defaultValue={linha.item_requisitado_id ?? ""} className={inputCls}>
          <option value="">— sem pareamento —</option>
          {m.itens.map((i) => <option key={i.id} value={i.id}>{i.codigo_sku} — {i.descricao}</option>)}
        </select>
      </Field>
      <Field label="NCM"><input name="ncm" defaultValue={linha.ncm ?? ""} className={inputCls} placeholder="84821010" /></Field>
      <button disabled={busy} className={btnCls}>{busy ? "Recalculando…" : "Salvar e recalcular"}</button>
    </form>
  );
}

export default function MatrizPage() {
  const { id } = useParams<{ id: string }>();
  const [m, setM] = useState<Matriz | null>(null);
  const [erro, setErro] = useState<string | null>(null);
  const [selId, setSelId] = useState<string | null>(null);

  const load = useCallback(() => api.matrix(id).then((r) => { setErro(null); setM(r); }).catch((e) => setErro(e.message)), [id]);
  useEffect(() => { load(); }, [load]);
  const d = useMemo(() => (m ? montar(m) : null), [m]);
  const sel = (selId && m?.linhas.find((l) => l.id === selId)) || null;
  const proposta = sel && m?.propostas.find((p) => p.id === sel.proposta_id);
  const melhorPorItem = new Map((m?.resumo ?? []).map((r) => [r.item_id, r]));
  const resumoForn = new Map((m?.fornecedores ?? []).map((f) => [f.fornecedor, f]));

  return (
    <Shell
      title={m ? `Matriz Comparativa — ${m.projeto.nome}` : "Matriz Comparativa"}
      back={{ href: `/projects/${id}`, label: "Upload e parâmetros" }}
      actions={<Link href={`/projects/${id}/export`} className={btnCls}>Exportar .xlsx →</Link>}
    >
      <ErrorBox msg={erro} />
      {d && m && (
        <>
          {(m.alertas ?? []).length > 0 && (
            <ul role="status" aria-label="Alertas do projeto" className="mb-4 space-y-1 rounded bg-amber-50 p-3 text-sm text-amber-800 dark:bg-amber-950 dark:text-amber-300">
              {(m.alertas ?? []).map((a, i) => <li key={i}>⚠ {a}</li>)}
            </ul>
          )}
          {d.fornecedores.length === 0 ? (
            <p className="text-sm text-zinc-500">Nenhuma cotação enviada ainda.</p>
          ) : (
            <div className="overflow-x-auto rounded-lg border border-zinc-200 dark:border-zinc-800">
              <table className="w-full text-sm">
                <thead className="bg-zinc-50 text-left dark:bg-zinc-900">
                  <tr>
                    <th className="p-3">Item</th>
                    {d.fornecedores.map((f) => <th key={f} className="p-3">{f}</th>)}
                  </tr>
                </thead>
                <tbody>
                  {d.linhasItem.map(({ item, celulas, incotermDivergente, incoterms }) => {
                    const r = melhorPorItem.get(item.id);
                    return (
                      <tr key={item.id} className="border-t border-zinc-200 align-top dark:border-zinc-800">
                        <td className="p-3">
                          <div className="font-medium">{item.codigo_sku}</div>
                          <div className="text-zinc-500">{item.descricao} · {item.quantidade} {item.unidade}</div>
                          {r?.melhor_fornecedor && <div className="mt-1 text-xs text-green-700 dark:text-green-400">Melhor: {r.melhor_fornecedor}{r.menor_custo_total_brl != null && ` · ${brl(r.menor_custo_total_brl)}`}</div>}
                          {(incotermDivergente || r?.alerta_incoterm) && (
                            <div className="mt-1 inline-block rounded bg-amber-100 px-2 py-0.5 text-xs text-amber-800">⚠ Incoterms divergentes: {(r?.incoterms?.length ? r.incoterms : incoterms).join(" / ")}</div>
                          )}
                        </td>
                        {d.fornecedores.map((f) => {
                          const c = celulas[f];
                          return (
                            <td key={f} className={`p-3 ${c?.melhor ? "bg-green-50 dark:bg-green-950" : ""}`}>
                              {c ? (
                                <button onClick={() => setSelId(c.linha.id)} className="text-left hover:underline" aria-label={`Auditar ${f} ${item.codigo_sku}`}>
                                  <div className="font-semibold">{brl(c.linha.custo_total_landed_brl)}{c.melhor && " ✓ menor TCO"}</div>
                                  <div className="text-xs text-zinc-500">{brl(c.linha.custo_unitario_landed_brl)}/un · {c.linha.incoterm_original}</div>
                                  {(c.linha.alertas ?? []).length > 0
                                    ? (c.linha.alertas ?? []).map((a, i) => <div key={i} className="text-xs text-amber-700">⚠ {a}</div>)
                                    : c.linha.alerta_divergencia && <div className="text-xs text-amber-700">⚠ {c.linha.alerta_divergencia}</div>}
                                  {c.linha.revisao_necessaria && <div className="text-xs text-red-600">Revisão necessária</div>}
                                  {c.linha.confianca_pareamento < 0.8 && <div className="text-xs text-red-600">Revisar pareamento ({Math.round(c.linha.confianca_pareamento * 100)}%)</div>}
                                </button>
                              ) : <span className="text-zinc-400">—</span>}
                            </td>
                          );
                        })}
                      </tr>
                    );
                  })}
                </tbody>
                <tfoot className="border-t-2 border-zinc-300 bg-zinc-50 font-semibold dark:border-zinc-700 dark:bg-zinc-900">
                  <tr>
                    <td className="p-3">Total (itens cotados)</td>
                    {d.fornecedores.map((f) => {
                      const rf = resumoForn.get(f);
                      return (
                        <td key={f} className="p-3">
                          {brl(rf?.total_brl ?? d.totais[f])}
                          <div className="text-xs font-normal text-zinc-500">{rf?.itens_cobertos ?? d.cobertura[f]}/{m.itens.length} itens</div>
                          {!!rf?.linhas_revisao && <div className="text-xs font-normal text-red-600">{rf.linhas_revisao} linha(s) p/ revisão</div>}
                        </td>
                      );
                    })}
                  </tr>
                </tfoot>
              </table>
            </div>
          )}
          {d.semPar.length > 0 && (
            <section className="mt-6">
              <h2 className="mb-2 font-medium">Linhas sem pareamento ({d.semPar.length})</h2>
              <ul className="divide-y divide-zinc-200 rounded-lg border border-zinc-200 text-sm dark:divide-zinc-800 dark:border-zinc-800">
                {d.semPar.map((l) => (
                  <li key={l.id}><button onClick={() => setSelId(l.id)} className="w-full p-3 text-left hover:bg-zinc-50 dark:hover:bg-zinc-900">{l.fornecedor} — {l.descricao_original} · {brl(l.custo_total_landed_brl)}</button></li>
                ))}
              </ul>
            </section>
          )}
          <div className="mt-8"><NcmPanel onSaved={load} sugestao={sel?.ncm?.replace(/\D/g, "")} /></div>
        </>
      )}

      {sel && m && (
        <aside role="dialog" aria-label="Origem do dado" className="fixed inset-y-0 right-0 z-10 w-full max-w-md overflow-y-auto border-l border-zinc-200 bg-white p-5 shadow-xl dark:border-zinc-800 dark:bg-zinc-950">
          <div className="mb-4 flex items-start justify-between">
            <h2 className="text-lg font-semibold">Origem do dado</h2>
            <button onClick={() => setSelId(null)} aria-label="Fechar" className="text-xl leading-none">×</button>
          </div>
          <dl className="space-y-2 text-sm">
            {([
              ["Fornecedor", sel.fornecedor],
              ["Descrição original", sel.descricao_original],
              ["Origem (página/célula)", sel.origem_referencia],
              ["Trecho de origem", sel.origem_trecho ?? "—"],
              ["Part number", sel.part_number ?? "—"],
              ["NCM", sel.ncm ?? "—"],
              ["Preço original", `${sel.preco_unitario_original} ${sel.moeda_original} (${sel.incoterm_original})`],
              ["Preço unitário (R$)", sel.preco_unitario_brl != null ? brl(sel.preco_unitario_brl) : "—"],
              ["Qtd original", sel.quantidade_original != null ? `${sel.quantidade_original} ${sel.unidade_original ?? ""}` : "—"],
              ["Qtd / un. normalizada", `${sel.quantidade} ${sel.unidade_normalizada}`],
              ["Custos de origem", brl(sel.custos_origem_brl)],
              ["Frete rateado", brl(sel.frete_rateado_brl)],
              ["Seguro rateado", brl(sel.seguro_rateado_brl)],
              ["Valor aduaneiro", brl(sel.valor_aduaneiro_brl)],
              ["II", brl(sel.ii_brl)],
              ["IPI", brl(sel.ipi_brl)],
              ["PIS/COFINS", brl(sel.pis_cofins_brl)],
              ["ICMS", brl(sel.icms_brl)],
              ["AFRMM", brl(sel.afrmm_brl)],
              ["Despesas aduaneiras", brl(sel.despesas_brl)],
              ["Tributos (total)", brl(sel.tributos_brl)],
              ["Landed unitário", brl(sel.custo_unitario_landed_brl)],
              ["Landed total", brl(sel.custo_total_landed_brl)],
              ["Confiança do pareamento", `${Math.round(sel.confianca_pareamento * 100)}%${sel.pareamento_manual ? " (manual)" : ""}`],
            ] as [string, string][]).map(([k, v]) => (
              <div key={k} className="flex justify-between gap-4 border-b border-zinc-100 pb-1 dark:border-zinc-800"><dt className="text-zinc-500">{k}</dt><dd className="text-right">{v}</dd></div>
            ))}
          </dl>
          {sel.aliquotas_estimadas && <p className="mt-3 rounded bg-amber-50 p-3 text-sm text-amber-800">⚠ Alíquotas estimadas — cadastre o NCM na seção “Alíquotas por NCM” para calcular com valores reais.</p>}
          {sel.revisao_necessaria && <p className="mt-3 rounded bg-red-50 p-3 text-sm text-red-700 dark:bg-red-950 dark:text-red-300">Esta linha requer revisão manual.</p>}
          {(sel.alertas ?? []).map((a, i) => <p key={i} className="mt-3 rounded bg-amber-50 p-3 text-sm text-amber-800">⚠ {a}</p>)}
          {(sel.alertas ?? []).length === 0 && sel.alerta_divergencia && <p className="mt-3 rounded bg-amber-50 p-3 text-sm text-amber-800">⚠ {sel.alerta_divergencia}</p>}
          <EditarLinha key={`${sel.id}-${sel.created_at}-${sel.item_requisitado_id}-${sel.ncm}`} projetoId={id} linha={sel} m={m} onSaved={load} onError={setErro} />
          {proposta?.conteudo_bruto && (
            <>
              <h3 className="mt-5 mb-1 text-sm font-medium">Conteúdo bruto da proposta</h3>
              <pre className="max-h-64 overflow-auto whitespace-pre-wrap rounded bg-zinc-100 p-3 text-xs dark:bg-zinc-900">{proposta.conteudo_bruto}</pre>
            </>
          )}
        </aside>
      )}
    </Shell>
  );
}

