import { Suspense } from "react";

export default function ProjectLayout({ children }: { children: React.ReactNode }) {
  return <Suspense fallback={<p className="p-6 text-sm text-zinc-500">Carregando…</p>}>{children}</Suspense>;
}
