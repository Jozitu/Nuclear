"use client";

import { useCallback, useEffect, useState } from "react";
import { api, type Ncm } from "@/lib/api";
import { Badge, Card, ErrorBox, Field, Notice, btnCls, btnLink, inputCls } from "@/components/ui";

const pct = (n: number) => `${+(n * 100).toFixed(4)}%`;
const digits = (s: string) => s.replace(/\D/g, "");

export function NcmPanel({ onSaved, sugestao }: { onSaved?: () => void; sugestao?: string | null }) {
  const [lista, setLista] = useState<Ncm[]>([]);
  const [erro, setErro] = useState<string | null>(null);
  const [ok, setOk] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [sel, setSel] = useState<Ncm | null>(null);

  const load = useCallback(() => api.listNcm().then(setLista).catch((e) => setErro(e.message)), []);
  useEffect(() => { load(); }, [load]);

  async function salvar(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = e.currentTarget;
    const f = new FormData(form);
    const codigo = digits(String(f.get("codigo")));
    if (codigo.length !== 8) { setErro("O NCM deve ter 8 dígitos."); return; }
    const p = (k: string) => Number(String(f.get(k)).replace(",", ".")) / 100;
    setBusy(true); setErro(null); setOk(null);
    try {
      await api.upsertNcm(codigo, {
        descricao: String(f.get("descricao") ?? "").trim() || null,
        ii: p("ii"), ipi: p("ipi"), pis: p("pis"), cofins: p("cofins"),
      });
      setOk(`NCM ${codigo} salvo; propostas afetadas foram recalculadas.`);
      setSel(null);
      form.reset();
      load();
      onSaved?.();
    } catch (err) { setErro((err as Error).message); }
    setBusy(false);
  }

  return (
    <Card title="Alíquotas por NCM" description="II, IPI, PIS e COFINS por NCM de 8 dígitos. Ao salvar, as propostas afetadas são recalculadas." aside={lista.length > 0 && <Badge>{lista.length}</Badge>}>
      <ErrorBox msg={erro} />
      {ok && <Notice tone="ok">{ok}</Notice>}
      <form key={sel?.codigo ?? sugestao ?? "novo"} onSubmit={salvar} className="grid grid-cols-2 gap-3 rounded-md border border-line bg-surface-2 p-4 md:grid-cols-6">
        <Field label="NCM (8 dígitos)"><input name="codigo" required defaultValue={sel?.codigo ?? sugestao ?? ""} className={inputCls} placeholder="84821010" /></Field>
        <div className="md:col-span-2"><Field label="Descrição"><input name="descricao" maxLength={300} defaultValue={sel?.descricao ?? ""} className={inputCls} /></Field></div>
        <Field label="II (%)"><input name="ii" type="number" step="any" min="0" max="100" required defaultValue={sel ? +(sel.ii * 100).toFixed(4) : ""} className={inputCls} /></Field>
        <Field label="IPI (%)"><input name="ipi" type="number" step="any" min="0" max="100" required defaultValue={sel ? +(sel.ipi * 100).toFixed(4) : ""} className={inputCls} /></Field>
        <Field label="PIS (%)"><input name="pis" type="number" step="any" min="0" max="100" required defaultValue={sel ? +(sel.pis * 100).toFixed(4) : 2.1} className={inputCls} /></Field>
        <Field label="COFINS (%)"><input name="cofins" type="number" step="any" min="0" max="100" required defaultValue={sel ? +(sel.cofins * 100).toFixed(4) : 9.65} className={inputCls} /></Field>
        <button disabled={busy} className={`${btnCls} col-span-2 md:col-span-6`}>{busy ? "Salvando…" : sel ? "Atualizar alíquotas" : "Cadastrar alíquotas"}</button>
      </form>
      {lista.length > 0 && (
        <div className="mt-4 overflow-x-auto rounded-md border border-line"><table className="w-full text-sm">
          <thead className="bg-surface-2 text-left text-[11px] uppercase tracking-wider text-muted"><tr><th className="p-2.5">NCM</th><th className="p-2.5">Descrição</th><th className="p-2.5 text-right">II</th><th className="p-2.5 text-right">IPI</th><th className="p-2.5 text-right">PIS</th><th className="p-2.5 text-right">COFINS</th><th /></tr></thead>
          <tbody>
            {lista.map((n) => (
              <tr key={n.codigo} className="border-t border-line hover:bg-surface-2">
                <td className="num p-2.5 font-semibold">{n.codigo}</td><td className="p-2.5 text-muted">{n.descricao ?? "—"}</td><td className="num p-2.5 text-right">{pct(n.ii)}</td><td className="num p-2.5 text-right">{pct(n.ipi)}</td><td className="num p-2.5 text-right">{pct(n.pis)}</td><td className="num p-2.5 text-right">{pct(n.cofins)}</td>
                <td className="p-2.5 text-right"><button onClick={() => setSel(n)} className={btnLink} aria-label={`Editar NCM ${n.codigo}`}>Editar</button></td>
              </tr>
            ))}
          </tbody>
        </table></div>
      )}
    </Card>
  );
}
