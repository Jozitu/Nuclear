"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { api, type Matriz } from "@/lib/api";
import { Card, ErrorBox, Field, Shell, btnCls, btnGhost, inputCls } from "@/components/ui";

const INCOTERMS = ["EXW", "FCA", "FOB", "CFR", "CIF", "CPT", "CIP", "DAP", "DDP"];

export default function UploadPage() {
  const { id } = useParams<{ id: string }>();
  const [m, setM] = useState<Matriz | null>(null);
  const [erro, setErro] = useState<string | null>(null);
  const [ok, setOk] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [avisos, setAvisos] = useState<string[]>([]);

  const load = useCallback(() => api.matrix(id).then(setM).catch((e) => setErro(e.message)), [id]);
  useEffect(() => { load(); }, [load]);

  async function addItem(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = e.currentTarget;
    const f = new FormData(form);
    setErro(null);
    try {
      await api.addItem(id, {
        codigo_sku: String(f.get("sku")),
        descricao: String(f.get("descricao")),
        part_number: String(f.get("pn") || "") || null,
        ncm: String(f.get("ncm") || "") || null,
        quantidade: Number(f.get("qtd")),
        unidade: String(f.get("un")),
      });
      form.reset();
      load();
    } catch (e) { setErro((e as Error).message); }
  }

  async function enviar(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = e.currentTarget;
    const fd = new FormData(form);
    for (const k of ["frete_internacional", "seguro", "custos_origem"]) if (!fd.get(k)) fd.delete(k);
    fd.set("desconto_global_pct", String(Number(fd.get("desconto_pct") || 0) / 100));
    fd.delete("desconto_pct");
    if (!(fd.get("file") as File)?.size) fd.delete("file");
    if (!fd.get("raw_text")) fd.delete("raw_text");
    if (!fd.has("file") && !fd.has("raw_text")) { setErro("Envie um arquivo (PDF/XLSX) ou cole o texto da cotação."); return; }
    setBusy(true); setErro(null); setOk(null);
    try {
      const r = await api.uploadQuote(id, fd);
      setOk(`${r.mensagem} (${r.linhas_criadas} linhas${r.linhas_revisao ? `, ${r.linhas_revisao} para revisão` : ""})`);
      setAvisos(r.avisos ?? []);
      form.reset();
      load();
    } catch (e) { setErro((e as Error).message); }
    setBusy(false);
  }

  return (
    <Shell
      title={m ? `Upload e Parâmetros — ${m.projeto.nome}` : "Upload e Parâmetros"}
      back={{ href: "/", label: "Projetos" }}
      actions={<Link href={`/projects/${id}/matrix`} className={btnCls}>Ver matriz comparativa →</Link>}
    >
      <ErrorBox msg={erro} />
      {ok && <p className="mb-3 rounded bg-green-50 p-3 text-sm text-green-700 dark:bg-green-950 dark:text-green-300">{ok}</p>}
      {avisos.length > 0 && (
        <ul className="mb-3 list-disc rounded bg-amber-50 p-3 pl-7 text-sm text-amber-800">{avisos.map((a, i) => <li key={i}>{a}</li>)}</ul>
      )}
      {m && (
        <p className="mb-4 text-sm text-zinc-600 dark:text-zinc-400">
          Câmbio {m.projeto.taxa_cambio_usd_brl} · UF {m.projeto.uf_destino} · Modal {m.projeto.modal} · {m.propostas.length} proposta(s)
        </p>
      )}
      <div className="grid gap-6 md:grid-cols-2">
        <Card title="1. Itens requisitados">
          <form onSubmit={addItem} className="grid grid-cols-2 gap-3">
            <Field label="SKU"><input name="sku" required className={inputCls} /></Field>
            <Field label="Part number"><input name="pn" className={inputCls} /></Field>
            <div className="col-span-2"><Field label="Descrição"><input name="descricao" required className={inputCls} /></Field></div>
            <Field label="NCM"><input name="ncm" className={inputCls} placeholder="8482.10.10" /></Field>
            <div className="grid grid-cols-2 gap-3">
              <Field label="Qtd"><input name="qtd" type="number" step="any" min="0" required className={inputCls} /></Field>
              <Field label="Un."><input name="un" defaultValue="UN" className={inputCls} /></Field>
            </div>
            <button className={`${btnGhost} col-span-2`}>Adicionar item</button>
          </form>
          {m && m.itens.length > 0 && (
            <ul className="mt-4 divide-y divide-zinc-200 text-sm dark:divide-zinc-800">
              {m.itens.map((i) => (
                <li key={i.id} className="flex justify-between py-1.5">
                  <span>{i.codigo_sku} — {i.descricao} <span className="text-zinc-500">({i.quantidade} {i.unidade})</span></span>
                  <button onClick={() => api.deleteItem(id, i.id).then(load).catch((e) => setErro(e.message))} className="text-red-600 hover:underline" aria-label={`Remover ${i.codigo_sku}`}>remover</button>
                </li>
              ))}
            </ul>
          )}
        </Card>
        <Card title="2. Enviar cotação de fornecedor">
          <form onSubmit={enviar} className="space-y-3">
            <Field label="Fornecedor"><input name="fornecedor" required className={inputCls} /></Field>
            <div className="grid grid-cols-2 gap-3">
              <Field label="Moeda"><input name="moeda_original" defaultValue="USD" maxLength={3} className={`${inputCls} uppercase`} /></Field>
              <Field label="Incoterm">
                <select name="incoterm" defaultValue="FOB" className={inputCls}>{INCOTERMS.map((t) => <option key={t}>{t}</option>)}</select>
              </Field>
            </div>
            <details className="rounded border border-zinc-200 p-3 text-sm dark:border-zinc-800">
              <summary className="cursor-pointer">Custos do rodapé (opcional)</summary>
              <div className="mt-3 grid grid-cols-2 gap-3">
                <Field label="Frete internacional"><input name="frete_internacional" type="number" step="any" min="0" className={inputCls} /></Field>
                <Field label="Seguro"><input name="seguro" type="number" step="any" min="0" className={inputCls} /></Field>
                <Field label="Custos de origem"><input name="custos_origem" type="number" step="any" min="0" className={inputCls} /></Field>
                <Field label="Desconto global (%)"><input name="desconto_pct" type="number" step="any" min="0" max="100" className={inputCls} /></Field>
              </div>
            </details>
            <Field label="Arquivo (PDF ou .xlsx)"><input name="file" type="file" accept=".pdf,.xlsx,.xls" className={inputCls} /></Field>
            <Field label="…ou texto colado (WhatsApp / e-mail)"><textarea name="raw_text" rows={5} className={inputCls} /></Field>
            <button disabled={busy} className={btnCls}>{busy ? "Processando…" : "Enviar cotação"}</button>
          </form>
        </Card>
      </div>
      {m && m.propostas.length > 0 && (
        <div className="mt-6"><Card title="3. Propostas recebidas">
          <ul className="divide-y divide-zinc-200 text-sm dark:divide-zinc-800">
            {m.propostas.map((p) => (
              <li key={p.id} className="flex flex-wrap items-center justify-between gap-2 py-2">
                <span>{p.fornecedor} · {p.incoterm} · {p.moeda_original} <span className={p.erro_extracao ? "text-red-600" : "text-zinc-500"}>· {p.status_extracao}{p.erro_extracao ? ` — ${p.erro_extracao}` : ""}</span></span>
                <span className="flex gap-3">
                  <button className="text-blue-600 hover:underline" onClick={() => api.reprocessQuote(id, p.id).then(load).catch((e) => setErro(e.message))}>reprocessar</button>
                  <button className="text-red-600 hover:underline" onClick={() => api.deleteQuote(id, p.id).then(load).catch((e) => setErro(e.message))}>remover</button>
                </span>
              </li>
            ))}
          </ul>
        </Card></div>
      )}
    </Shell>
  );
}
