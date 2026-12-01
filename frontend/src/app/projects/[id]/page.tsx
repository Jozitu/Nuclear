"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { api, brl, type Matriz, type Projeto, type ProjetoUpdate } from "@/lib/api";
import { Badge, Card, Empty, ErrorBox, Field, Notice, Shell, btnCls, btnDanger, btnGhost, btnLink, inputCls, type Tone } from "@/components/ui";

const INCOTERMS = ["EXW", "FCA", "FOB", "CFR", "CIF", "CPT", "CIP", "DAP", "DDP"];
const MODAIS = ["maritimo", "aereo", "rodoviario"];
const MOEDAS = ["USD", "EUR", "CNY", "BRL"];

const numOrNull = (v: FormDataEntryValue | null) => {
  const s = String(v ?? "").trim().replace(",", ".");
  return s === "" ? null : Number(s);
};

const STATUS_TONE: Record<string, Tone> = { extraida: "ok", erro: "danger", recebida: "neutral" };

function ParametrosCard({ projeto, onSaved, onError }: { projeto: Projeto; onSaved: (msg: string) => void; onError: (msg: string) => void }) {
  const [busy, setBusy] = useState(false);

  async function salvar(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const f = new FormData(e.currentTarget);
    const seguroPct = numOrNull(f.get("seguro"));
    const body: ProjetoUpdate = {
      nome: String(f.get("nome") ?? "").trim() || undefined,
      uf_destino: String(f.get("uf") ?? "").trim().toUpperCase() || undefined,
      modal: (String(f.get("modal")) as ProjetoUpdate["modal"]) || undefined,
      taxa_cambio_usd_brl: numOrNull(f.get("usd")) ?? undefined,
      taxa_cambio_eur_brl: numOrNull(f.get("eur")) ?? undefined,
      taxa_cambio_cny_brl: numOrNull(f.get("cny")) ?? undefined,
      seguro_pct_padrao: seguroPct === null ? undefined : seguroPct / 100,
      despesas_aduaneiras_brl: numOrNull(f.get("despesas")) ?? undefined,
    };
    setBusy(true);
    try {
      await api.updateProject(projeto.id, body);
      onSaved("Parâmetros atualizados; o projeto foi recalculado.");
    } catch (err) { onError((err as Error).message); }
    setBusy(false);
  }

  return (
    <Card title="Parâmetros do projeto" description="Alterações recalculam o Landed Cost de todas as propostas.">
      <form onSubmit={salvar} className="grid gap-x-4 gap-y-3 sm:grid-cols-2 lg:grid-cols-4">
        <div className="sm:col-span-2"><Field label="Nome"><input name="nome" required maxLength={200} defaultValue={projeto.nome} className={inputCls} /></Field></div>
        <Field label="UF de destino"><input name="uf" required maxLength={2} minLength={2} defaultValue={projeto.uf_destino} className={`${inputCls} uppercase`} /></Field>
        <Field label="Modal">
          <select name="modal" defaultValue={projeto.modal} className={inputCls}>{MODAIS.map((t) => <option key={t}>{t}</option>)}</select>
        </Field>
        <Field label="Câmbio USD→BRL"><input name="usd" type="number" step="any" min="0" required defaultValue={projeto.taxa_cambio_usd_brl} className={inputCls} /></Field>
        <Field label="Câmbio EUR→BRL"><input name="eur" type="number" step="any" min="0" defaultValue={projeto.taxa_cambio_eur_brl} className={inputCls} /></Field>
        <Field label="Câmbio CNY→BRL"><input name="cny" type="number" step="any" min="0" defaultValue={projeto.taxa_cambio_cny_brl} className={inputCls} /></Field>
        <Field label="Seguro padrão (%)"><input name="seguro" type="number" step="any" min="0" max="100" defaultValue={+(projeto.seguro_pct_padrao * 100).toFixed(4)} className={inputCls} /></Field>
        <div className="sm:col-span-2"><Field label="Despesas aduaneiras (R$)"><input name="despesas" type="number" step="any" min="0" defaultValue={projeto.despesas_aduaneiras_brl} className={inputCls} /></Field></div>
        <div className="flex items-end sm:col-span-2">
          <button disabled={busy} className={`${btnCls} w-full sm:w-auto`}>{busy ? "Salvando…" : "Salvar parâmetros"}</button>
        </div>
      </form>
    </Card>
  );
}

export default function UploadPage() {
  const { id } = useParams<{ id: string }>();
  const [m, setM] = useState<Matriz | null>(null);
  const [erro, setErro] = useState<string | null>(null);
  const [ok, setOk] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [acao, setAcao] = useState<string | null>(null);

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

  async function removerItem(itemId: string, sku: string) {
    if (!window.confirm(`Excluir o item ${sku}? O pareamento automático será refeito.`)) return;
    setErro(null); setOk(null);
    try { await api.deleteItem(id, itemId); setOk(`Item ${sku} excluído.`); load(); }
    catch (e) { setErro((e as Error).message); }
  }

  async function enviar(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = e.currentTarget;
    const fd = new FormData(form);
    if (!(fd.get("file") as File)?.size) fd.delete("file");
    if (!fd.get("raw_text")) fd.delete("raw_text");
    if (!fd.has("file") && !fd.has("raw_text")) { setErro("Envie um arquivo (PDF/XLSX) ou cole o texto da cotação."); return; }
    for (const k of ["frete_internacional", "seguro", "custos_origem"]) {
      const v = String(fd.get(k) ?? "").trim().replace(",", ".");
      if (v === "") fd.delete(k); else fd.set(k, v);
    }
    const desc = numOrNull(fd.get("desconto_global_pct"));
    if (desc === null) fd.delete("desconto_global_pct");
    else if (desc < 0 || desc > 100) { setErro("Desconto global deve estar entre 0 e 100%."); return; }
    else fd.set("desconto_global_pct", String(desc / 100));
    setBusy(true); setErro(null); setOk(null);
    try {
      const r = await api.uploadQuote(id, fd);
      setOk(`${r.mensagem} (${r.linhas_criadas} linhas${r.linhas_revisao ? `, ${r.linhas_revisao} para revisão` : ""})${r.avisos?.length ? ` — ${r.avisos.join("; ")}` : ""}`);
      form.reset();
      load();
    } catch (e) { setErro((e as Error).message); }
    setBusy(false);
  }

  async function reprocessar(pid: string) {
    setAcao(pid); setErro(null); setOk(null);
    try {
      const r = await api.reprocessQuote(id, pid);
      setOk(`${r.mensagem} (${r.linhas_criadas} linhas)`);
      load();
    } catch (e) { setErro((e as Error).message); }
    setAcao(null);
  }

  async function excluir(pid: string, fornecedor: string) {
    if (!window.confirm(`Excluir a proposta de ${fornecedor} e suas linhas?`)) return;
    setAcao(pid); setErro(null); setOk(null);
    try { await api.deleteQuote(id, pid); setOk(`Proposta de ${fornecedor} excluída.`); load(); }
    catch (e) { setErro((e as Error).message); }
    setAcao(null);
  }

  const linhasPorProposta = (pid: string) => m?.linhas.filter((l) => l.proposta_id === pid) ?? [];

  return (
    <Shell
      title={m ? m.projeto.nome : "Upload e Parâmetros"}
      subtitle={m && (
        <span className="num">
          USD {m.projeto.taxa_cambio_usd_brl} · EUR {m.projeto.taxa_cambio_eur_brl} · CNY {m.projeto.taxa_cambio_cny_brl} · UF {m.projeto.uf_destino} · Modal {m.projeto.modal} · {m.propostas.length} proposta(s)
        </span>
      )}
      back={{ href: "/", label: "Projetos" }}
      actions={<Link href={`/projects/${id}/matrix`} className={btnCls}>Ver matriz comparativa →</Link>}
    >
      <ErrorBox msg={erro} />
      {ok && <Notice tone="ok">{ok}</Notice>}
      <div className="grid gap-6 lg:grid-cols-2">
        {m && (
          <div className="lg:col-span-2">
            <ParametrosCard
              key={JSON.stringify(m.projeto)}
              projeto={m.projeto}
              onSaved={(msg) => { setErro(null); setOk(msg); load(); }}
              onError={(msg) => { setOk(null); setErro(msg); }}
            />
          </div>
        )}
        <Card title="1. Itens requisitados" description="O que você precisa comprar; as linhas das cotações são pareadas a estes itens." aside={m && <Badge>{m.itens.length}</Badge>}>
          <form onSubmit={addItem} className="grid grid-cols-2 gap-3">
            <Field label="SKU"><input name="sku" required className={inputCls} /></Field>
            <Field label="Part number"><input name="pn" className={inputCls} /></Field>
            <div className="col-span-2"><Field label="Descrição"><input name="descricao" required className={inputCls} /></Field></div>
            <Field label="NCM"><input name="ncm" className={inputCls} placeholder="8482.10.10" /></Field>
            <div className="grid grid-cols-2 gap-3">
              <Field label="Qtd"><input name="qtd" type="number" step="any" min="0" required className={inputCls} /></Field>
              <Field label="Un."><input name="un" defaultValue="UN" className={inputCls} /></Field>
            </div>
            <button className={`${btnGhost} col-span-2`}>+ Adicionar item</button>
          </form>
          {m && m.itens.length > 0 && (
            <ul className="mt-4 divide-y divide-line rounded-md border border-line text-sm">
              {m.itens.map((i) => (
                <li key={i.id} className="flex items-center justify-between gap-2 px-3 py-2">
                  <span className="min-w-0">
                    <span className="font-semibold">{i.codigo_sku}</span> <span className="text-muted">— {i.descricao}</span>
                    <span className="num ml-1 text-xs text-muted">({i.quantidade} {i.unidade})</span>
                  </span>
                  <button onClick={() => removerItem(i.id, i.codigo_sku)} aria-label={`Excluir item ${i.codigo_sku}`} className={btnDanger}>Excluir</button>
                </li>
              ))}
            </ul>
          )}
        </Card>
        <Card title="2. Enviar cotação de fornecedor" description="PDF, planilha ou texto colado de WhatsApp/e-mail.">
          <form onSubmit={enviar} className="space-y-3">
            <div className="grid grid-cols-3 gap-3">
              <div className="col-span-3 sm:col-span-1"><Field label="Fornecedor"><input name="fornecedor" required className={inputCls} /></Field></div>
              <Field label="Moeda">
                <input name="moeda_original" defaultValue="USD" list="moedas" maxLength={3} className={`${inputCls} uppercase`} />
                <datalist id="moedas">{MOEDAS.map((c) => <option key={c} value={c} />)}</datalist>
              </Field>
              <Field label="Incoterm">
                <select name="incoterm" defaultValue="FOB" className={inputCls}>{INCOTERMS.map((t) => <option key={t}>{t}</option>)}</select>
              </Field>
            </div>
            <fieldset className="rounded-md border border-line p-3">
              <legend className="px-1 text-[11px] font-semibold uppercase tracking-wider text-muted">Custos da cotação (moeda da cotação)</legend>
              <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
                <Field label="Frete internacional"><input name="frete_internacional" type="number" step="any" min="0" className={inputCls} /></Field>
                <Field label="Seguro"><input name="seguro" type="number" step="any" min="0" className={inputCls} /></Field>
                <Field label="Custos de origem"><input name="custos_origem" type="number" step="any" min="0" className={inputCls} /></Field>
                <Field label="Desconto global (%)"><input name="desconto_global_pct" type="number" step="any" min="0" max="100" className={inputCls} /></Field>
              </div>
            </fieldset>
            <Field label="Arquivo (PDF ou .xlsx)"><input name="file" type="file" accept=".pdf,.xlsx,.xls" className={inputCls} /></Field>
            <Field label="…ou texto colado (WhatsApp / e-mail)"><textarea name="raw_text" rows={4} className={inputCls} /></Field>
            <button disabled={busy} className={btnCls}>{busy ? "Processando…" : "Enviar cotação"}</button>
          </form>
        </Card>
        {m && (
          <div className="lg:col-span-2">
            <Card title="3. Propostas enviadas" aside={<Badge>{m.propostas.length}</Badge>}>
              {m.propostas.length === 0 ? (
                <Empty>Nenhuma proposta enviada ainda.</Empty>
              ) : (
                <ul className="space-y-3 text-sm">
                  {m.propostas.map((p) => {
                    const ls = linhasPorProposta(p.id);
                    const revisao = ls.filter((l) => l.revisao_necessaria).length;
                    return (
                      <li key={p.id} className="space-y-2 rounded-md border border-line bg-bg/50 p-3">
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <div className="flex flex-wrap items-center gap-2">
                            <span className="font-semibold">{p.fornecedor}</span>
                            <Badge tone={STATUS_TONE[p.status_extracao] ?? "neutral"}>{p.status_extracao}</Badge>
                            <Badge tone="info">{p.incoterm}</Badge>
                            <Badge>{p.moeda_original}</Badge>
                            {revisao > 0 && <Badge tone="danger">{revisao} p/ revisão</Badge>}
                            <span className="text-xs text-muted">{p.origem_tipo}{p.nome_arquivo ? ` · ${p.nome_arquivo}` : ""} · {ls.length} linha(s)</span>
                          </div>
                          <div className="flex gap-1">
                            <button disabled={acao === p.id} onClick={() => reprocessar(p.id)} className={btnLink}>{acao === p.id ? "…" : "Reprocessar"}</button>
                            <button disabled={acao === p.id} onClick={() => excluir(p.id, p.fornecedor)} className={btnDanger}>Excluir</button>
                          </div>
                        </div>
                        {(p.frete_internacional != null || p.seguro != null || p.custos_origem != null || p.desconto_global_pct > 0) && (
                          <div className="num text-xs text-muted">
                            {p.frete_internacional != null && <>Frete: {p.frete_internacional} · </>}
                            {p.seguro != null && <>Seguro: {p.seguro} · </>}
                            {p.custos_origem != null && <>Custos de origem: {p.custos_origem} · </>}
                            {p.desconto_global_pct > 0 && <>Desconto: {+(p.desconto_global_pct * 100).toFixed(2)}%</>}
                          </div>
                        )}
                        {p.erro_extracao && <p role="alert" className="rounded border border-danger-line bg-danger-bg p-2 text-xs text-danger">{p.erro_extracao}</p>}
                        {(p.avisos ?? []).length > 0 && (
                          <ul className="space-y-0.5 rounded border border-warn-line bg-warn-bg p-2 text-xs text-warn">
                            {(p.avisos ?? []).map((a, i) => <li key={i}>⚠ {a}</li>)}
                          </ul>
                        )}
                      </li>
                    );
                  })}
                </ul>
              )}
              {m.propostas.length > 0 && <p className="num mt-4 text-right text-sm text-muted">Total landed (melhor por item): <strong className="text-fg">{brl((m.resumo ?? []).reduce((s, r) => s + (r.menor_custo_total_brl ?? 0), 0))}</strong></p>}
            </Card>
          </div>
        )}
      </div>
    </Shell>
  );
}
