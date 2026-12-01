"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { api, type Projeto, type ProjetoCreate } from "@/lib/api";
import { Badge, Card, Empty, ErrorBox, Field, Shell, btnCls, btnDanger, btnGhost, inputCls } from "@/components/ui";

const MODAL_LABEL: Record<string, string> = { maritimo: "Marítimo", aereo: "Aéreo", rodoviario: "Rodoviário" };
const fx = (n: number | null | undefined) => (n ? n.toLocaleString("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 4 }) : "—");

export default function Home() {
  const router = useRouter();
  const [projetos, setProjetos] = useState<Projeto[] | null>(null);
  const [erro, setErro] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    api.listProjects().then(setProjetos).catch((e) => { setProjetos([]); setErro(`API indisponível: ${e.message}`); });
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
        modal: String(f.get("modal")) as ProjetoCreate["modal"],
      });
      router.push(`/projects/${p.id}`);
    } catch (e) {
      setErro((e as Error).message);
      setBusy(false);
    }
  }

  async function excluir(p: Projeto) {
    if (!window.confirm(`Excluir o projeto "${p.nome}" e todas as suas cotações?`)) return;
    setErro(null);
    try {
      await api.deleteProject(p.id);
      setProjetos((ps) => (ps ?? []).filter((x) => x.id !== p.id));
    } catch (e) { setErro((e as Error).message); }
  }

  return (
    <Shell title="Projetos de cotação" subtitle="Compare propostas multi-moeda e Incoterm com Landed Cost auditável.">
      <ErrorBox msg={erro} />
      <div className="grid items-start gap-6 lg:grid-cols-[22rem_1fr]">
        <Card title="Novo projeto" description="Defina o contexto de importação; ajuste o restante depois.">
          <form onSubmit={criar} className="space-y-3">
            <Field label="Nome"><input name="nome" required className={inputCls} placeholder="Ex.: Rolamentos Q1" /></Field>
            <div className="grid grid-cols-2 gap-3">
              <Field label="Câmbio USD→BRL"><input name="cambio" type="number" step="0.0001" min="0.0001" defaultValue="5.5" required className={inputCls} /></Field>
              <Field label="UF destino"><input name="uf" maxLength={2} defaultValue="SP" required className={`${inputCls} uppercase`} /></Field>
            </div>
            <Field label="Modal">
              <select name="modal" className={inputCls} defaultValue="maritimo">
                <option value="maritimo">Marítimo</option>
                <option value="aereo">Aéreo</option>
                <option value="rodoviario">Rodoviário</option>
              </select>
            </Field>
            <button disabled={busy} className={`${btnCls} w-full`}>{busy ? "Criando…" : "Criar e continuar →"}</button>
          </form>
        </Card>

        <Card title="Projetos" aside={projetos && <Badge>{projetos.length}</Badge>}>
          {projetos === null ? (
            <p className="text-sm text-muted">Carregando…</p>
          ) : projetos.length === 0 ? (
            <Empty>Nenhum projeto ainda. Crie o primeiro ao lado.</Empty>
          ) : (
            <ul className="space-y-2">
              {projetos.map((p) => (
                <li key={p.id} className="flex flex-wrap items-center justify-between gap-3 rounded-md border border-line bg-bg/50 px-4 py-3 transition-colors hover:border-line-strong hover:bg-surface-2">
                  <div className="min-w-0">
                    <Link href={`/projects/${p.id}`} className="block truncate font-semibold hover:text-accent hover:underline">{p.nome}</Link>
                    <div className="mt-1 flex flex-wrap items-center gap-1.5">
                      <Badge tone="info">UF {p.uf_destino}</Badge>
                      <Badge>{MODAL_LABEL[p.modal] ?? p.modal}</Badge>
                      <span className="num text-xs text-muted">USD {fx(p.taxa_cambio_usd_brl)} · EUR {fx(p.taxa_cambio_eur_brl)} · CNY {fx(p.taxa_cambio_cny_brl)}</span>
                    </div>
                  </div>
                  <div className="flex items-center gap-2">
                    <Link className={`${btnGhost} !px-3 !py-1.5`} href={`/projects/${p.id}`}>Cotações</Link>
                    <Link className={`${btnCls} !px-3 !py-1.5`} href={`/projects/${p.id}/matrix`}>Matriz</Link>
                    <button onClick={() => excluir(p)} aria-label={`Excluir projeto ${p.nome}`} className={btnDanger}>Excluir</button>
                  </div>
                </li>
              ))}
            </ul>
          )}
        </Card>
      </div>
    </Shell>
  );
}
