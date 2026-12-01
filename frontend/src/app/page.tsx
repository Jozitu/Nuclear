"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { api, type Projeto, type ProjetoCreate } from "@/lib/api";
import { Card, ErrorBox, Field, Shell, btnCls, inputCls } from "@/components/ui";

export default function Home() {
  const router = useRouter();
  const [projetos, setProjetos] = useState<Projeto[]>([]);
  const [erro, setErro] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    api.listProjects().then(setProjetos).catch((e) => setErro(`API indisponível: ${e.message}`));
  }, []);

  async function criar(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const f = new FormData(e.currentTarget);
    setBusy(true);
    setErro(null);
    try {
      const p = await api.createProject({
        nome: String(f.get("nome")),
        moeda_alvo: "BRL",
        uf_destino: String(f.get("uf")),
        taxa_cambio_usd_brl: Number(f.get("cambio")),
        taxa_cambio_eur_brl: Number(f.get("eur")),
        taxa_cambio_cny_brl: Number(f.get("cny")),
        seguro_pct_padrao: Number(f.get("seguro")) / 100,
        despesas_aduaneiras_brl: Number(f.get("despesas")),
        modal: String(f.get("modal")) as ProjetoCreate["modal"],
      });
      router.push(`/projects/${p.id}`);
    } catch (e) {
      setErro((e as Error).message);
      setBusy(false);
    }
  }

  return (
    <Shell title="RFQ Normalizer">
      <ErrorBox msg={erro} />
      <div className="grid gap-6 md:grid-cols-2">
        <Card title="Novo projeto de cotação">
          <form onSubmit={criar} className="space-y-3">
            <Field label="Nome"><input name="nome" required className={inputCls} placeholder="Ex.: Rolamentos Q1" /></Field>
            <div className="grid grid-cols-3 gap-3">
              <Field label="Câmbio USD→BRL"><input name="cambio" type="number" step="0.0001" min="0.0001" defaultValue="5.5" required className={inputCls} /></Field>
              <Field label="UF destino"><input name="uf" maxLength={2} defaultValue="SP" required className={`${inputCls} uppercase`} /></Field>
              <Field label="Modal">
                <select name="modal" className={inputCls} defaultValue="maritimo">
                  <option value="maritimo">Marítimo</option>
                  <option value="aereo">Aéreo</option>
                  <option value="rodoviario">Rodoviário</option>
                </select>
              </Field>
            </div>
            <div className="grid grid-cols-2 gap-3">
              <Field label="Câmbio EUR→BRL"><input name="eur" type="number" step="0.0001" min="0.0001" defaultValue="6" required className={inputCls} /></Field>
              <Field label="Câmbio CNY→BRL"><input name="cny" type="number" step="0.0001" min="0.0001" defaultValue="0.76" required className={inputCls} /></Field>
              <Field label="Seguro padrão (%)"><input name="seguro" type="number" step="0.01" min="0" defaultValue="0.5" required className={inputCls} /></Field>
              <Field label="Despesas aduaneiras (R$)"><input name="despesas" type="number" step="0.01" min="0" defaultValue="0" required className={inputCls} /></Field>
            </div>
            <button disabled={busy} className={btnCls}>Criar e continuar</button>
          </form>
        </Card>
        <Card title="Projetos">
          {projetos.length === 0 ? <p className="text-sm text-zinc-500">Nenhum projeto ainda.</p> : (
            <ul className="divide-y divide-zinc-200 dark:divide-zinc-800">
              {projetos.map((p) => (
                <li key={p.id} className="flex items-center justify-between py-2 text-sm">
                  <span>{p.nome} <span className="text-zinc-500">· {p.uf_destino} · {p.modal}</span></span>
                  <span className="flex gap-3">
                    <Link className="text-blue-600 hover:underline" href={`/projects/${p.id}`}>Cotações</Link>
                    <Link className="text-blue-600 hover:underline" href={`/projects/${p.id}/matrix`}>Matriz</Link>
                  </span>
                </li>
              ))}
            </ul>
          )}
        </Card>
      </div>
    </Shell>
  );
}
