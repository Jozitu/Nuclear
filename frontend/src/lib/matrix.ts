import type { Linha, Matriz } from "@/lib/api";

export type Celula = { linha: Linha; melhor: boolean };

export function montar(m: Matriz) {
  const fornecedores = [...new Set([...m.propostas.map((p) => p.fornecedor), ...m.linhas.map((l) => l.fornecedor)])];
  const porItem = new Map<string, Linha[]>();
  const semPar: Linha[] = [];
  for (const l of m.linhas) {
    if (!l.item_requisitado_id) { semPar.push(l); continue; }
    porItem.set(l.item_requisitado_id, [...(porItem.get(l.item_requisitado_id) ?? []), l]);
  }
  const linhasItem = m.itens.map((item) => {
    const ls = porItem.get(item.id) ?? [];
    const resumo = m.resumo?.find((r) => r.item_id === item.id);
    const menor = ls.length ? Math.min(...ls.map((l) => l.custo_total_landed_brl)) : null;
    const celulas: Record<string, Celula | undefined> = {};
    for (const f of fornecedores) {
      const doF = ls.filter((l) => l.fornecedor === f).sort((a, b) => a.custo_total_landed_brl - b.custo_total_landed_brl)[0];
      if (doF) celulas[f] = { linha: doF, melhor: resumo?.melhor_linha_id ? resumo.melhor_linha_id === doF.id && ls.length > 1 : doF.custo_total_landed_brl === menor && ls.length > 1 };
    }
    const incoterms = new Set(ls.map((l) => l.incoterm_original));
    return { item, celulas, incotermDivergente: resumo?.alerta_incoterm ?? incoterms.size > 1, incoterms: [...incoterms] };
  });
  const rf = (f: string) => m.fornecedores?.find((x) => x.fornecedor === f);
  const totais = Object.fromEntries(
    fornecedores.map((f) => [f, rf(f)?.total_brl ?? linhasItem.reduce((s, r) => s + (r.celulas[f]?.linha.custo_total_landed_brl ?? 0), 0)]),
  );
  const cobertura = Object.fromEntries(fornecedores.map((f) => [f, rf(f)?.itens_cobertos ?? linhasItem.filter((r) => r.celulas[f]).length]));
  const revisao = Object.fromEntries(fornecedores.map((f) => [f, rf(f)?.linhas_revisao ?? 0]));
  return { fornecedores, linhasItem, semPar, totais, cobertura, revisao };
}
