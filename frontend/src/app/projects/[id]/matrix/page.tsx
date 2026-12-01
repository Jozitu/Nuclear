"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useCallback, useEffect, useMemo, useState } from "react";
import { api, brl, type Linha, type Matriz } from "@/lib/api";
import { montar } from "@/lib/matrix";
import { Badge, Empty, ErrorBox, Field, Kpi, Notice, Shell, btnCls, inputCls } from "@/components/ui";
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
    <form onSubmit={salvar} className="mt-5 space-y-3 rounded-lg border border-line bg-surface-2 p-4">
      <h3 className="text-sm font-semibold">Ajuste manual</h3>
      <Field label="Item requisitado">
        <select name="item" defaultValue={linha.item_requisitado_id ?? ""} className={inputCls}>
          <option value="">— sem pareamento —</option>
          {m.itens.map((i) => <option key={i.id} value={i.id}>{i.codigo_sku} — {i.descricao}</option>)}
        </select>
      </Field>
      <Field label="NCM"><input name="ncm" defaultValue={linha.ncm ?? ""} className={inputCls} placeholder="84821010" /></Field>
      <button disabled={busy} className={`${btnCls} w-full`}>{busy ? "Recalculando…" : "Salvar e recalcular"}</button>
    </form>
  );
}

function Grupo({ titulo, linhas }: { titulo: string; linhas: [string, string, boolean?][] }) {
  return (
    <section className="mt-5">
      <h3 className="mb-1 text-[11px] font-semibold uppercase tracking-wider text-muted">{titulo}</h3>
      <dl className="rounded-md border border-line text-sm">
        {linhas.map(([k, v, forte]) => (
          <div key={k} className={`flex justify-between gap-4 border-b border-line px-3 py-1.5 last:border-b-0 ${forte ? "bg-accent-soft font-semibold" : ""}`}>
            <dt className={forte ? "" : "text-muted"}>{k}</dt>
            <dd className="num break-words text-right">{v}</dd>
          </div>
        ))}
      </dl>
    </section>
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

  useEffect(() => {
    if (!selId) return;
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") setSelId(null); };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [selId]);

  // KPIs
  const totalMelhor = (m?.resumo ?? []).reduce((s, r) => s + (r.menor_custo_total_brl ?? 0), 0);
  const fornCotados = d?.fornecedores.length ?? 0;
  const totaisForn = d ? d.fornecedores.map((f) => ({ f, total: resumoForn.get(f)?.total_brl ?? d.totais[f], cob: resumoForn.get(f)?.itens_cobertos ?? d.cobertura[f] })) : [];
  const completos = totaisForn.filter((t) => m && t.cob === m.itens.length);
  const rank = (completos.length ? completos : totaisForn).slice().sort((a, b) => a.total - b.total);
  const lider = rank[0];
  const totalRevisao = m?.linhas.filter((l) => l.revisao_necessaria).length ?? 0;
  const totalDiv = d?.linhasItem.filter((r) => r.incotermDivergente || melhorPorItem.get(r.item.id)?.alerta_incoterm).length ?? 0;
  const totalEstimadas = m?.linhas.filter((l) => l.aliquotas_estimadas).length ?? 0;

  return (
    <Shell
      title={m ? `Matriz — ${m.projeto.nome}` : "Matriz Comparativa"}
      subtitle={m && `${m.itens.length} item(ns) · ${fornCotados} fornecedor(es) · menor custo landed por item destacado`}
      back={{ href: `/projects/${id}`, label: "Upload e parâmetros" }}
      actions={<Link href={`/projects/${id}/export`} className={btnCls}>Exportar .xlsx →</Link>}
    >
      <ErrorBox msg={erro} />
      {d && m && (
        <>
          {(m.alertas ?? []).length > 0 && (
            <Notice tone="warn" role="status">
              <ul aria-label="Alertas do projeto" className="space-y-1">
                {(m.alertas ?? []).map((a, i) => <li key={i}>⚠ {a}</li>)}
              </ul>
            </Notice>
          )}

          {d.fornecedores.length > 0 && (
            <div className="mb-5 grid grid-cols-2 gap-3 lg:grid-cols-5">
              <Kpi label="Total landed (melhor por item)" value={brl(totalMelhor)} tone="ok" sub="somando o menor TCO de cada item" />
              <Kpi label="Fornecedor líder" value={lider ? lider.f : "—"} sub={lider ? `${brl(lider.total)} · ${lider.cob}/${m.itens.length} itens` : undefined} tone="ok" />
              <Kpi label="Linhas p/ revisão" value={totalRevisao} tone={totalRevisao ? "danger" : "ok"} sub={totalRevisao ? "verifique na gaveta de auditoria" : "tudo conferido"} />
              <Kpi label="Incoterms divergentes" value={totalDiv} tone={totalDiv ? "warn" : "ok"} sub={totalDiv ? "item(ns) não comparáveis 1:1" : "sem divergência"} />
              <Kpi label="Alíquotas estimadas" value={totalEstimadas} tone={totalEstimadas ? "warn" : "ok"} sub={totalEstimadas ? "cadastre o NCM abaixo" : "NCMs cadastrados"} />
            </div>
          )}

          {d.fornecedores.length === 0 ? (
            <Empty>Nenhuma cotação enviada ainda.</Empty>
          ) : (
            <div className="overflow-x-auto rounded-lg border border-line bg-surface shadow-card">
              <table className="w-full text-sm">
                <thead className="bg-surface-2 text-left text-[11px] uppercase tracking-wider text-muted">
                  <tr>
                    <th className="sticky left-0 z-[1] min-w-56 bg-surface-2 p-3 font-semibold">Item</th>
                    {d.fornecedores.map((f) => <th key={f} className="min-w-44 p-3 font-semibold">{f}</th>)}
                  </tr>
                </thead>
                <tbody>
                  {d.linhasItem.map(({ item, celulas, incotermDivergente, incoterms }) => {
                    const r = melhorPorItem.get(item.id);
                    return (
                      <tr key={item.id} className="border-t border-line align-top">
                        <td className="sticky left-0 z-[1] bg-surface p-3">
                          <div className="font-semibold">{item.codigo_sku}</div>
                          <div className="text-muted">{item.descricao} · <span className="num">{item.quantidade} {item.unidade}</span></div>
                          {r?.melhor_fornecedor && <div className="num mt-1.5 text-xs text-ok">Melhor: <strong>{r.melhor_fornecedor}</strong>{r.menor_custo_total_brl != null && ` · ${brl(r.menor_custo_total_brl)}`}</div>}
                          {(incotermDivergente || r?.alerta_incoterm) && (
                            <div className="mt-1.5"><Badge tone="warn">⚠ Incoterms divergentes: {(r?.incoterms?.length ? r.incoterms : incoterms).join(" / ")}</Badge></div>
                          )}
                        </td>
                        {d.fornecedores.map((f) => {
                          const c = celulas[f];
                          return (
                            <td key={f} className={`p-0 ${c?.melhor ? "bg-ok-bg" : ""}`}>
                              {c ? (
                                <button onClick={() => setSelId(c.linha.id)} className={`block h-full w-full p-3 text-left transition-colors hover:bg-accent-soft ${c.linha.id === selId ? "bg-accent-soft" : ""}`} aria-label={`Auditar ${f} ${item.codigo_sku}`}>
                                  <div className="num text-[15px] font-semibold">{brl(c.linha.custo_total_landed_brl)}</div>
                                  {c.melhor && <div className="mt-0.5"><Badge tone="ok">✓ menor TCO</Badge></div>}
                                  <div className="num mt-1 text-xs text-muted">{brl(c.linha.custo_unitario_landed_brl)}/un · {c.linha.incoterm_original}</div>
                                  <div className="mt-1.5 flex flex-wrap gap-1">
                                    {c.linha.aliquotas_estimadas && <Badge tone="warn">Alíquota estimada</Badge>}
                                    {c.linha.revisao_necessaria && <Badge tone="danger">Revisão necessária</Badge>}
                                    {c.linha.confianca_pareamento < 0.8 && <Badge tone="danger">Revisar pareamento ({Math.round(c.linha.confianca_pareamento * 100)}%)</Badge>}
                                  </div>
                                  {(c.linha.alertas ?? []).length > 0
                                    ? (c.linha.alertas ?? []).map((a, i) => <div key={i} className="mt-1 text-xs text-warn">⚠ {a}</div>)
                                    : c.linha.alerta_divergencia && <div className="mt-1 text-xs text-warn">⚠ {c.linha.alerta_divergencia}</div>}
                                </button>
                              ) : <span className="block p-3 text-muted">—</span>}
                            </td>
                          );
                        })}
                      </tr>
                    );
                  })}
                </tbody>
                <tfoot className="border-t-2 border-line-strong bg-surface-2 font-semibold">
                  <tr>
                    <td className="sticky left-0 z-[1] bg-surface-2 p-3">Total (itens cotados)</td>
                    {d.fornecedores.map((f) => {
                      const rf = resumoForn.get(f);
                      return (
                        <td key={f} className="p-3">
                          <span className="num">{brl(rf?.total_brl ?? d.totais[f])}</span>
                          {lider?.f === f && <span className="ml-1.5 align-middle"><Badge tone="ok">menor total</Badge></span>}
                          <div className="num text-xs font-normal text-muted">{rf?.itens_cobertos ?? d.cobertura[f]}/{m.itens.length} itens</div>
                          {!!rf?.linhas_revisao && <div className="text-xs font-normal text-danger">{rf.linhas_revisao} linha(s) p/ revisão</div>}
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
              <h2 className="mb-2 text-[15px] font-semibold">Linhas sem pareamento <Badge tone="warn">{d.semPar.length}</Badge></h2>
              <ul className="divide-y divide-line rounded-lg border border-line bg-surface text-sm shadow-card">
                {d.semPar.map((l) => (
                  <li key={l.id}><button onClick={() => setSelId(l.id)} className="num w-full p-3 text-left transition-colors hover:bg-accent-soft"><strong>{l.fornecedor}</strong> — {l.descricao_original} · {brl(l.custo_total_landed_brl)}</button></li>
                ))}
              </ul>
            </section>
          )}
          <div className="mt-8"><NcmPanel onSaved={load} sugestao={sel?.ncm?.replace(/\D/g, "")} /></div>
        </>
      )}

      {sel && m && (
        <>
          <div aria-hidden onClick={() => setSelId(null)} className="fixed inset-0 z-30 bg-black/30" />
          <aside role="dialog" aria-label="Origem do dado" className="drawer-in fixed inset-y-0 right-0 z-40 w-full max-w-lg overflow-y-auto border-l border-line bg-surface p-5 shadow-drawer">
            <div className="mb-3 flex items-start justify-between gap-3">
              <div>
                <h2 className="text-lg font-semibold tracking-tight">Origem do dado</h2>
                <p className="text-sm text-muted">{sel.fornecedor} · {sel.part_number ?? sel.descricao_original}</p>
              </div>
              <button onClick={() => setSelId(null)} aria-label="Fechar" className="rounded p-1 text-2xl leading-none text-muted hover:bg-surface-2 hover:text-fg">×</button>
            </div>

            <div className="num rounded-lg border border-ok-line bg-ok-bg p-3">
              <div className="text-[11px] font-semibold uppercase tracking-wider text-ok">Landed total</div>
              <div className="text-2xl font-semibold text-ok">{brl(sel.custo_total_landed_brl)}</div>
              <div className="text-xs text-muted">{brl(sel.custo_unitario_landed_brl)} por {sel.unidade_normalizada}</div>
            </div>

            <div className="mt-3 flex flex-wrap gap-1.5">
              {sel.aliquotas_estimadas && <Badge tone="warn">Alíquota estimada</Badge>}
              {sel.revisao_necessaria && <Badge tone="danger">Revisão necessária</Badge>}
              {sel.pareamento_manual && <Badge tone="info">Pareamento manual</Badge>}
            </div>
            {sel.aliquotas_estimadas && <Notice tone="warn"><div className="mt-3">⚠ Alíquotas estimadas — cadastre o NCM na seção “Alíquotas por NCM” para calcular com valores reais.</div></Notice>}
            {sel.revisao_necessaria && <Notice tone="danger">Esta linha requer revisão manual.</Notice>}
            {(sel.alertas ?? []).map((a, i) => <Notice key={i} tone="warn">⚠ {a}</Notice>)}
            {(sel.alertas ?? []).length === 0 && sel.alerta_divergencia && <Notice tone="warn">⚠ {sel.alerta_divergencia}</Notice>}

            <Grupo titulo="Origem" linhas={[
              ["Fornecedor", sel.fornecedor],
              ["Descrição original", sel.descricao_original],
              ["Origem (página/célula)", sel.origem_referencia],
              ["Trecho de origem", sel.origem_trecho ?? "—"],
              ["Part number", sel.part_number ?? "—"],
              ["NCM", sel.ncm ?? "—"],
            ]} />
            <Grupo titulo="Preço e quantidade" linhas={[
              ["Preço original", `${sel.preco_unitario_original} ${sel.moeda_original} (${sel.incoterm_original})`],
              ["Preço unitário (R$)", sel.preco_unitario_brl != null ? brl(sel.preco_unitario_brl) : "—"],
              ["Qtd original", sel.quantidade_original != null ? `${sel.quantidade_original} ${sel.unidade_original ?? ""}` : "—"],
              ["Qtd / un. normalizada", `${sel.quantidade} ${sel.unidade_normalizada}`],
              ["Confiança do pareamento", `${Math.round(sel.confianca_pareamento * 100)}%${sel.pareamento_manual ? " (manual)" : ""}`],
            ]} />
            <Grupo titulo="Composição do Landed Cost" linhas={[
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
              ["Landed total", brl(sel.custo_total_landed_brl), true],
            ]} />

            <EditarLinha key={`${sel.id}-${sel.created_at}-${sel.item_requisitado_id}-${sel.ncm}`} projetoId={id} linha={sel} m={m} onSaved={load} onError={setErro} />
            {proposta?.conteudo_bruto && (
              <>
                <h3 className="mt-5 mb-1 text-[11px] font-semibold uppercase tracking-wider text-muted">Conteúdo bruto da proposta</h3>
                <pre className="max-h-64 overflow-auto whitespace-pre-wrap rounded-md border border-line bg-surface-2 p-3 font-mono text-xs">{proposta.conteudo_bruto}</pre>
              </>
            )}
          </aside>
        </>
      )}
    </Shell>
  );
}
