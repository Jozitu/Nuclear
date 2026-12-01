import Link from "next/link";
import type { ReactNode } from "react";

export function Shell({ title, back, children, actions }: { title: string; back?: { href: string; label: string }; children: ReactNode; actions?: ReactNode }) {
  return (
    <main className="mx-auto w-full max-w-6xl p-6">
      <header className="mb-6 flex flex-wrap items-center justify-between gap-3">
        <div>
          {back && <Link href={back.href} className="text-sm text-blue-600 hover:underline">← {back.label}</Link>}
          <h1 className="text-2xl font-semibold">{title}</h1>
        </div>
        <div className="flex gap-2">{actions}</div>
      </header>
      {children}
    </main>
  );
}

export const inputCls = "w-full rounded border border-zinc-300 bg-white px-3 py-2 text-sm text-zinc-900 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-100";
export const btnCls = "rounded bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-50";
export const btnGhost = "rounded border border-zinc-300 px-4 py-2 text-sm hover:bg-zinc-100 dark:border-zinc-700 dark:hover:bg-zinc-800";

export function Field({ label, children }: { label: string; children: ReactNode }) {
  return (
    <label className="block text-sm">
      <span className="mb-1 block text-zinc-600 dark:text-zinc-400">{label}</span>
      {children}
    </label>
  );
}

export function Card({ title, children }: { title?: string; children: ReactNode }) {
  return (
    <section className="rounded-lg border border-zinc-200 p-4 dark:border-zinc-800">
      {title && <h2 className="mb-3 font-medium">{title}</h2>}
      {children}
    </section>
  );
}

export function ErrorBox({ msg }: { msg: string | null }) {
  return msg ? <p role="alert" className="mb-3 rounded bg-red-50 p-3 text-sm text-red-700 dark:bg-red-950 dark:text-red-300">{msg}</p> : null;
}
