import type { components } from "@/types/api";

export type Projeto = components["schemas"]["CotacaoProjeto"];
export type ProjetoCreate = components["schemas"]["CotacaoProjetoCreate"];
export type Item = components["schemas"]["ItemRequisitado"];
export type ItemCreate = components["schemas"]["ItemRequisitadoCreate"];
export type Proposta = components["schemas"]["PropostaBruta"];
export type Linha = components["schemas"]["LinhaNormalizada"];
export type Matriz = components["schemas"]["ProjectMatrixResponse"];
export type ProjetoUpdate = components["schemas"]["CotacaoProjetoUpdate"];
export type LinhaUpdate = components["schemas"]["LinhaUpdate"];
export type UploadResp = components["schemas"]["QuoteUploadResponse"];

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
  addItem: (id: string, b: ItemCreate) => req<Item>(`/projects/${id}/items`, json("POST", b)),
  uploadQuote: (id: string, form: FormData) =>
    req<UploadResp>(`/projects/${id}/quotes/upload`, { method: "POST", body: form }),
  patchLine: (id: string, lineId: string, b: LinhaUpdate) => req<Linha>(`/projects/${id}/lines/${lineId}`, json("PATCH", b)),
  patchProject: (id: string, b: ProjetoUpdate) => req<Projeto>(`/projects/${id}`, json("PATCH", b)),
  deleteItem: (id: string, itemId: string) => req<void>(`/projects/${id}/items/${itemId}`, { method: "DELETE" }),
  deleteQuote: (id: string, qid: string) => req<void>(`/projects/${id}/quotes/${qid}`, { method: "DELETE" }),
  reprocessQuote: (id: string, qid: string) => req<UploadResp>(`/projects/${id}/quotes/${qid}/reprocess`, { method: "POST" }),
  matrix: (id: string) => req<Matriz>(`/projects/${id}/matrix`),
};

export const brl = (n: number | null | undefined) =>
  (n ?? 0).toLocaleString("pt-BR", { style: "currency", currency: "BRL" });
