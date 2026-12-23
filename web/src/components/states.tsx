import { CircleX } from "lucide-react";

export const Loading = ({ what }: { what: string }) => (
  <p role="status" className="px-6 py-16 text-center text-muted-foreground">
    Loading {what}…
  </p>
);

export const Failed = ({ children }: { children: React.ReactNode }) => (
  <p role="alert" className="mx-auto flex max-w-3xl items-center gap-2 rounded-xl border border-bad/30 bg-wash-bad px-4 py-3 text-sm text-bad">
    <CircleX aria-hidden className="size-4 shrink-0" />
    <span>{children}</span>
  </p>
);

/** The top of every page: what kind of page it is, one claim, one short paragraph. */
export function PageHead({ note, title, accent, children }: { note: string; title: string; accent: string; children: React.ReactNode }) {
  return (
    <div className="mx-auto flex max-w-6xl flex-col items-center px-6 pt-14 pb-8 text-center">
      <p className="mb-4 rounded-full border bg-card px-3.5 py-1 text-[13px] font-medium text-ink2 shadow-sm">{note}</p>
      <h1 className="max-w-4xl text-4xl leading-tight font-bold tracking-tight text-balance sm:text-5xl">
        {title} <span className="block text-primary">{accent}</span>
      </h1>
      <p className="mt-4 max-w-3xl text-lg text-ink2 text-pretty">{children}</p>
    </div>
  );
}
