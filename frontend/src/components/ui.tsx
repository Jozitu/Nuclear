"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import type { ReactNode } from "react";

/* ── Fluxo de etapas ───────────────────────────────────────────── */
function useEtapa() {
  const path = usePathname() ?? "/";
  const m = path.match(/^\/projects\/([^/]+)(?:\/(matrix|export))?/);
  const id = m?.[1] ?? null;
  const atual = !m ? 0 : m[2] === "matrix" ? 2 : m[2] === "export" ? 3 : 1;
  return { id, atual };
}

function Stepper() {
  const { id, atual } = useEtapa();
  const etapas = [
    { label: "Projetos", href: "/" },
    { label: "Upload & Parâmetros", href: id ? `/projects/${id}` : null },
    { label: "Matriz Comparativa", href: id ? `/projects/${id}/matrix` : null },
    { label: "Exportação", href: id ? `/projects/${id}/export` : null },
  ];
  return (
    <nav aria-label="Etapas do fluxo" className="overflow-x-auto">
      <ol className="flex items-center gap-1 whitespace-nowrap">
        {etapas.map((e, i) => {
          const ativo = i === atual;
          const cls = `flex items-center gap-2 rounded-md px-2.5 py-1.5 text-[13px] font-medium transition-colors ${
            ativo
              ? "bg-accent-soft text-accent"
              : e.href
                ? "text-muted hover:bg-surface-2 hover:text-fg"
                : "cursor-not-allowed text-muted/50"
          }`;
          const marca = (
            <span
              aria-hidden
              className={`grid h-5 w-5 place-items-center rounded-full text-[11px] font-semibold ${
                ativo ? "bg-accent text-accent-fg" : i < atual ? "bg-ok text-surface" : "border border-line-strong"
              }`}
            >
              {i < atual ? "✓" : i + 1}
            </span>
          );
          return (
            <li key={e.label} className="flex items-center gap-1">
              {i > 0 && <span aria-hidden className="h-px w-4 bg-line-strong" />}
              {e.href ? (
                <Link href={e.href} aria-current={ativo ? "step" : undefined} className={cls}>{marca}{e.label}</Link>
              ) : (
                <span aria-disabled className={cls}>{marca}{e.label}</span>
              )}
            </li>
          );
        })}
      </ol>
    </nav>
  );
}

export function Shell({ title, subtitle, back, children, actions }: { title: string; subtitle?: ReactNode; back?: { href: string; label: string }; children: ReactNode; actions?: ReactNode }) {
  return (
    <>
      <div className="sticky top-0 z-20 border-b border-line bg-surface/95 backdrop-blur">
        <div className="mx-auto flex w-full max-w-7xl flex-wrap items-center justify-between gap-x-6 gap-y-2 px-6 py-2.5">
          <Link href="/" className="flex items-center gap-2.5 font-semibold tracking-tight">
            <span aria-hidden className="grid h-7 w-7 place-items-center rounded-md bg-accent text-[13px] font-bold text-accent-fg">R</span>
            <span>RFQ Normalizer</span>
            <span className="hidden rounded border border-line px-1.5 py-0.5 text-[10px] font-medium uppercase tracking-wider text-muted sm:inline">Landed Cost</span>
          </Link>
          <Stepper />
        </div>
      </div>
      <main className="mx-auto w-full max-w-7xl flex-1 px-6 py-6">
        <header className="mb-6 flex flex-wrap items-end justify-between gap-3">
          <div className="min-w-0">
            {back && <Link href={back.href} className="mb-1 inline-block text-[13px] font-medium text-accent hover:underline">← {back.label}</Link>}
            <h1 className="truncate text-2xl font-semibold tracking-tight">{title}</h1>
            {subtitle && <div className="mt-1 text-sm text-muted">{subtitle}</div>}
          </div>
          {actions && <div className="flex flex-wrap gap-2">{actions}</div>}
        </header>
        {children}
      </main>
    </>
  );
}

/* ── Controles ─────────────────────────────────────────────────── */
export const inputCls = "w-full rounded-md border border-line-strong bg-surface px-3 py-2 text-sm text-fg shadow-sm transition-colors hover:border-muted focus:border-accent disabled:opacity-50";
const btnBase = "inline-flex items-center justify-center gap-1.5 rounded-md px-4 py-2 text-sm font-medium transition-colors disabled:cursor-not-allowed disabled:opacity-50";
export const btnCls = `${btnBase} bg-accent text-accent-fg shadow-sm hover:bg-accent-hover`;
export const btnGhost = `${btnBase} border border-line-strong bg-surface text-fg hover:bg-surface-2`;
export const btnDanger = "rounded px-2 py-1 text-xs font-medium text-danger hover:bg-danger-bg disabled:opacity-50";
export const btnLink = "rounded px-2 py-1 text-xs font-medium text-accent hover:bg-accent-soft disabled:opacity-50";

export function Field({ label, hint, children }: { label: string; hint?: string; children: ReactNode }) {
  return (
    <label className="block text-sm">
      <span className="mb-1 block text-[13px] font-medium text-muted">{label}</span>
      {children}
      {hint && <span className="mt-1 block text-xs text-muted">{hint}</span>}
    </label>
  );
}

export function Card({ title, description, aside, children }: { title?: string; description?: string; aside?: ReactNode; children: ReactNode }) {
  return (
    <section className="rounded-lg border border-line bg-surface p-5 shadow-card">
      {(title || aside) && (
        <div className="mb-4 flex items-start justify-between gap-3">
          <div>
            {title && <h2 className="text-[15px] font-semibold tracking-tight">{title}</h2>}
            {description && <p className="mt-0.5 text-[13px] text-muted">{description}</p>}
          </div>
          {aside}
        </div>
      )}
      {children}
    </section>
  );
}

/* ── Badges / avisos semânticos ────────────────────────────────── */
export type Tone = "ok" | "warn" | "danger" | "info" | "neutral";

const TONE_CLS: Record<Tone, string> = {
  ok: "border-ok-line bg-ok-bg text-ok",
  warn: "border-warn-line bg-warn-bg text-warn",
  danger: "border-danger-line bg-danger-bg text-danger",
  info: "border-info-line bg-info-bg text-info",
  neutral: "border-line bg-surface-2 text-muted",
};

export function Badge({ tone = "neutral", children, title }: { tone?: Tone; children: ReactNode; title?: string }) {
  return <span title={title} className={`inline-flex items-center gap-1 rounded border px-1.5 py-0.5 text-[11px] font-semibold leading-tight ${TONE_CLS[tone]}`}>{children}</span>;
}

export function Notice({ tone = "info", children, role }: { tone?: Tone; children: ReactNode; role?: string }) {
  return <div role={role} className={`mb-4 rounded-md border px-3 py-2.5 text-sm ${TONE_CLS[tone]}`}>{children}</div>;
}

export function ErrorBox({ msg }: { msg: string | null }) {
  return msg ? <Notice tone="danger" role="alert">{msg}</Notice> : null;
}

export function Kpi({ label, value, sub, tone }: { label: string; value: ReactNode; sub?: ReactNode; tone?: Tone }) {
  const bar = tone === "ok" ? "bg-ok" : tone === "warn" ? "bg-warn" : tone === "danger" ? "bg-danger" : "bg-accent";
  return (
    <div className="relative overflow-hidden rounded-lg border border-line bg-surface p-4 shadow-card">
      <span aria-hidden className={`absolute inset-y-0 left-0 w-1 ${bar}`} />
      <div className="text-[11px] font-semibold uppercase tracking-wider text-muted">{label}</div>
      <div className="num mt-1 text-xl font-semibold tracking-tight">{value}</div>
      {sub && <div className="mt-0.5 text-xs text-muted">{sub}</div>}
    </div>
  );
}

export function Empty({ children }: { children: ReactNode }) {
  return <p className="rounded-md border border-dashed border-line-strong px-4 py-6 text-center text-sm text-muted">{children}</p>;
}
