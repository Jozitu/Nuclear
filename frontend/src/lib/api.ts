import type { components } from "@/types/api";

export type Projeto = components["schemas"]["CotacaoProjeto"];
type ProjetoCreateFull = components["schemas"]["CotacaoProjetoCreate"];
export type ProjetoCreate = Partial<ProjetoCreateFull> & Pick<ProjetoCreateFull, "nome" | "uf_destino" | "taxa_cambio_usd_brl">;
export type ProjetoUpdate = components["schemas"]["CotacaoProjetoUpdate"];
export type Item = components["schemas"]["ItemRequisitado"];
export type ItemCreate = components["schemas"]["ItemRequisitadoCreate"];
export type Proposta = components["schemas"]["PropostaBruta"];
export type PropostaDetalhe = components["schemas"]["PropostaDetalhe"];
export type Linha = components["schemas"]["LinhaNormalizada"];
export type LinhaUpdate = components["schemas"]["LinhaUpdate"];
export type Matriz = components["schemas"]["ProjectMatrixResponse"];
export type UploadResp = components["schemas"]["QuoteUploadResponse"];
export type Ncm = components["schemas"]["NcmAliquota"];
export type NcmUpsert = components["schemas"]["NcmAliquotaUpsert"];

export const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

async function req<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_URL}${path}`, init);
  if (!res.ok) {
    let msg = `${res.status} ${res.statusText}`;
    try {
      const body = await res.json();
      if (typeof body.detail === "string") msg = body.detail;
      else if (Array.isArray(body.detail)) msg = body.detail.map((d: { msg: string }) => d.msg).join("; ");
    } catch {}
    throw new Error(msg);
  }
  if (res.status === 204) return undefined as T;
  return res.json() as Promise<T>;
}

const json = (method: string, body: unknown): RequestInit => ({
  method,
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(body),
});

export const api = {
  listProjects: () => req<Projeto[]>("/projects"),
  getProject: (id: string) => req<Projeto>(`/projects/${id}`),
  createProject: (b: ProjetoCreate) => req<Projeto>("/projects", json("POST", b)),
  updateProject: (id: string, b: ProjetoUpdate) => req<Projeto>(`/projects/${id}`, json("PATCH", b)),
  deleteProject: (id: string) => req<void>(`/projects/${id}`, { method: "DELETE" }),
  addItem: (id: string, b: ItemCreate) => req<Item>(`/projects/${id}/items`, json("POST", b)),
  deleteItem: (id: string, itemId: string) => req<void>(`/projects/${id}/items/${itemId}`, { method: "DELETE" }),
  uploadQuote: (id: string, form: FormData) =>
    req<UploadResp>(`/projects/${id}/quotes/upload`, { method: "POST", body: form }),
  getQuoteDetail: (id: string, propostaId: string) => req<PropostaDetalhe>(`/projects/${id}/quotes/${propostaId}`),
  reprocessQuote: (id: string, propostaId: string) =>
    req<UploadResp>(`/projects/${id}/quotes/${propostaId}/reprocess`, { method: "POST" }),
  deleteQuote: (id: string, propostaId: string) =>
    req<void>(`/projects/${id}/quotes/${propostaId}`, { method: "DELETE" }),
  updateLine: (id: string, linhaId: string, b: LinhaUpdate) =>
    req<Linha>(`/projects/${id}/lines/${linhaId}`, json("PATCH", b)),
  matrix: (id: string) => req<Matriz>(`/projects/${id}/matrix`),
  listNcm: () => req<Ncm[]>("/ncm"),
  upsertNcm: (codigo: string, b: NcmUpsert) => req<Ncm>(`/ncm/${codigo}`, json("PUT", b)),
};

export const brl = (n: number) =>
  n.toLocaleString("pt-BR", { style: "currency", currency: "BRL" });

