"use client";

import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import { api, type Matriz } from "@/lib/api";
import { montar } from "@/lib/matrix";
import { Card, Empty, ErrorBox, Kpi, Shell, btnCls } from "@/components/ui";

export default function ExportPage() {
  const { id } = useParams<{ id: string }>();
  const [m, setM] = useState<Matriz | null>(null);
  const [erro, setErro] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => { api.matrix(id).then(setM).catch((e) => setErro(e.message)); }, [id]);

  async function exportar() {
    if (!m) return;
    setBusy(true);
    try {
      const ExcelJS = (await import("exceljs")).default;
      const wb = new ExcelJS.Workbook();
      const ws = wb.addWorksheet("Landed Cost");
      ws.columns = [
        { header: "Fornecedor", width: 22 }, { header: "SKU", width: 14 }, { header: "Descrição", width: 36 },
        { header: "Incoterm", width: 10 }, { header: "Qtd", width: 10 }, { header: "Preço orig.", width: 12 },
        { header: "Moeda", width: 8 }, { header: "Frete BRL", width: 12 }, { header: "Seguro BRL", width: 12 },
        { header: "II BRL", width: 11 }, { header: "IPI BRL", width: 11 }, { header: "PIS/COFINS BRL", width: 14 }, { header: "ICMS BRL", width: 11 }, { header: "Despesas BRL", width: 12 }, { header: "Tributos total BRL", width: 16 }, { header: "Landed unit. BRL", width: 16 }, { header: "Landed total BRL", width: 16 },
        { header: "Origem", width: 24 }, { header: "Alerta", width: 30 },
      ];
      ws.getRow(1).font = { bold: true };
      const skuDe = new Map(m.itens.map((i) => [i.id, i.codigo_sku]));
      m.linhas.forEach((l, idx) => {
        const r = idx + 2;
        ws.addRow([
          l.fornecedor, l.item_requisitado_id ? skuDe.get(l.item_requisitado_id) ?? "" : "(sem pareamento)", l.descricao_original,
          l.incoterm_original, l.quantidade, l.preco_unitario_original, l.moeda_original,
          l.frete_rateado_brl, l.seguro_rateado_brl, l.ii_brl, l.ipi_brl, l.pis_cofins_brl, l.icms_brl, l.despesas_brl, l.tributos_brl, l.custo_unitario_landed_brl,
          { formula: `Q${r}*E${r}`, result: l.custo_total_landed_brl },
          l.origem_referencia, l.alerta_divergencia ?? "",
        ]);
      });
      const fim = m.linhas.length + 1;
      const d = montar(m);
      const rt = fim + 2;
      ws.getCell(`A${rt}`).value = "Total por fornecedor";
      ws.getCell(`A${rt}`).font = { bold: true };
      d.fornecedores.forEach((f, i) => {
        const r = rt + 1 + i;
        ws.getCell(`A${r}`).value = f;
        ws.getCell(`R${r}`).value = { formula: `SUMIF($A$2:$A$${fim},A${r},$R$2:$R$${fim})`, result: d.totais[f] };
      });
      const ultimo = rt + d.fornecedores.length;
      if (d.fornecedores.length) {
        ws.getCell(`A${ultimo + 2}`).value = "Menor TCO total";
        ws.getCell(`R${ultimo + 2}`).value = { formula: `MIN(R${rt + 1}:R${ultimo})` };
      }
      ["F", "H", "I", "J", "K", "L", "M", "N", "O", "P", "Q", "R"].forEach((c) => (ws.getColumn(c).numFmt = "#,##0.00"));
      const buf = await wb.xlsx.writeBuffer();
      const url = URL.createObjectURL(new Blob([buf], { type: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" }));
      const a = document.createElement("a");
      a.href = url;
      a.download = `rfq-${m.projeto.nome.replace(/\W+/g, "-").toLowerCase()}.xlsx`;
      a.click();
      URL.revokeObjectURL(url);
    } catch (e) { setErro((e as Error).message); }
    setBusy(false);
  }

  return (
    <Shell title="Exportação" subtitle={m ? `Projeto ${m.projeto.nome}` : undefined} back={{ href: `/projects/${id}/matrix`, label: "Matriz comparativa" }}>
      <ErrorBox msg={erro} />
      {m && (
        <div className="mb-5 grid grid-cols-2 gap-3 lg:grid-cols-4">
          <Kpi label="Linhas" value={m.linhas.length} />
          <Kpi label="Itens requisitados" value={m.itens.length} />
          <Kpi label="Propostas" value={m.propostas.length} />
          <Kpi label="Fornecedores" value={new Set(m.linhas.map((l) => l.fornecedor)).size} />
        </div>
      )}
      <Card title="Exportar para Excel" description="Planilha .xlsx com fórmulas vivas, pronta para negociar e auditar.">
        <ul className="mb-5 list-inside list-disc space-y-1 text-sm text-muted">
          <li>Todas as linhas normalizadas, com origem e alertas.</li>
          <li>Total por linha (Landed unit. × Qtd), total por fornecedor e menor TCO como fórmulas do Excel.</li>
          <li>Edite quantidades ou custos e tudo recalcula.</li>
        </ul>
        <button onClick={exportar} disabled={!m || m.linhas.length === 0 || busy} className={btnCls}>
          {busy ? "Gerando…" : `⬇ Baixar .xlsx${m ? ` (${m.linhas.length} linhas)` : ""}`}
        </button>
        {m && m.linhas.length === 0 && <div className="mt-4"><Empty>Nenhuma linha para exportar ainda.</Empty></div>}
      </Card>    </Shell>
  );
}
