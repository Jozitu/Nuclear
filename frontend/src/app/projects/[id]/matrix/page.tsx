"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useMemo, useState } from "react";
import { api, brl, type Linha, type Matriz } from "@/lib/api";
import { montar } from "@/lib/matrix";
import { ErrorBox, Shell, btnCls } from "@/components/ui";

export default function MatrizPage() {
  const { id } = useParams<{ id: string }>();
  const [m, setM] = useState<Matriz | null>(null);
  const [erro, setErro] = useState<string | null>(null);
  const [sel, setSel] = useState<Linha | null>(null);

  useEffect(() => { api.matrix(id).then(setM).catch((e) => setErro(e.message)); }, [id]);
  const d = useMemo(() => (m ? montar(m) : null), [m]);
  const proposta = sel && m?.propostas.find((p) => p.id === sel.proposta_id);

  return (
    <Shell
      title={m ? `Matriz Comparativa — ${m.projeto.nome}` : "Matriz Comparativa"}
      back={{ href: `/projects/${id}`, label: "Upload e parâmetros" }}
      actions={<Link href={`/projects/${id}/export`} className={btnCls}>Exportar .xlsx →</Link>}
    >
      <ErrorBox msg={erro} />
      {d && m && (
        <>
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
                  {d.linhasItem.map(({ item, celulas, incotermDivergente, incoterms }) => (
                    <tr key={item.id} className="border-t border-zinc-200 align-top dark:border-zinc-800">
                      <td className="p-3">
                        <div className="font-medium">{item.codigo_sku}</div>
                        <div className="text-zinc-500">{item.descricao} · {item.quantidade} {item.unidade}</div>
                        {incotermDivergente && (
                          <div className="mt-1 inline-block rounded bg-amber-100 px-2 py-0.5 text-xs text-amber-800">⚠ Incoterms divergentes: {incoterms.join(" / ")}</div>
                        )}
                      </td>
                      {d.fornecedores.map((f) => {
                        const c = celulas[f];
                        return (
                          <td key={f} className={`p-3 ${c?.melhor ? "bg-green-50 dark:bg-green-950" : ""}`}>
                            {c ? (
                              <button onClick={() => setSel(c.linha)} className="text-left hover:underline" aria-label={`Auditar ${f} ${item.codigo_sku}`}>
                                <div className="font-semibold">{brl(c.linha.custo_total_landed_brl)}{c.melhor && " ✓ menor TCO"}</div>
                                <div className="text-xs text-zinc-500">{brl(c.linha.custo_unitario_landed_brl)}/un · {c.linha.incoterm_original}</div>
                                {c.linha.alerta_divergencia && <div className="text-xs text-amber-700">⚠ {c.linha.alerta_divergencia}</div>}
                                {c.linha.confianca_pareamento < 0.8 && <div className="text-xs text-red-600">Revisar pareamento ({Math.round(c.linha.confianca_pareamento * 100)}%)</div>}
                              </button>
                            ) : <span className="text-zinc-400">—</span>}
                          </td>
                        );
                      })}
                    </tr>
                  ))}
                </tbody>
                <tfoot className="border-t-2 border-zinc-300 bg-zinc-50 font-semibold dark:border-zinc-700 dark:bg-zinc-900">
                  <tr>
                    <td className="p-3">Total (itens cotados)</td>
                    {d.fornecedores.map((f) => <td key={f} className="p-3">{brl(d.totais[f])}<div className="text-xs font-normal text-zinc-500">{d.cobertura[f]}/{m.itens.length} itens</div></td>)}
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
                  <li key={l.id}><button onClick={() => setSel(l)} className="w-full p-3 text-left hover:bg-zinc-50 dark:hover:bg-zinc-900">{l.fornecedor} — {l.descricao_original} · {brl(l.custo_total_landed_brl)}</button></li>
                ))}
              </ul>
            </section>
          )}
        </>
      )}

      {sel && (
        <aside role="dialog" aria-label="Origem do dado" className="fixed inset-y-0 right-0 z-10 w-full max-w-md overflow-y-auto border-l border-zinc-200 bg-white p-5 shadow-xl dark:border-zinc-800 dark:bg-zinc-950">
          <div className="mb-4 flex items-start justify-between">
            <h2 className="text-lg font-semibold">Origem do dado</h2>
            <button onClick={() => setSel(null)} aria-label="Fechar" className="text-xl leading-none">×</button>
          </div>
          <dl className="space-y-2 text-sm">
            {([
              ["Fornecedor", sel.fornecedor],
              ["Descrição original", sel.descricao_original],
              ["Origem (página/célula)", sel.origem_referencia],
              ["Part number", sel.part_number ?? "—"],
              ["NCM", sel.ncm ?? "—"],
              ["Preço original", `${sel.preco_unitario_original} ${sel.moeda_original} (${sel.incoterm_original})`],
              ["Qtd / un.", `${sel.quantidade} ${sel.unidade_normalizada}`],
              ["Frete rateado", brl(sel.frete_rateado_brl)],
              ["Seguro rateado", brl(sel.seguro_rateado_brl)],
              ["Tributos", brl(sel.tributos_brl)],
              ["Landed unitário", brl(sel.custo_unitario_landed_brl)],
              ["Landed total", brl(sel.custo_total_landed_brl)],
              ["Confiança do pareamento", `${Math.round(sel.confianca_pareamento * 100)}%`],
            ] as [string, string][]).map(([k, v]) => (
              <div key={k} className="flex justify-between gap-4 border-b border-zinc-100 pb-1 dark:border-zinc-800"><dt className="text-zinc-500">{k}</dt><dd className="text-right">{v}</dd></div>
            ))}
          </dl>
          {sel.alerta_divergencia && <p className="mt-3 rounded bg-amber-50 p-3 text-sm text-amber-800">⚠ {sel.alerta_divergencia}</p>}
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
