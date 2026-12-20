import { useEffect, useRef, type ReactNode } from "react";
import { X } from "lucide-react";
import type { Analysis } from "../types";

export const dateLabel = (iso: string, year = false) =>
  new Date(iso + "T00:00:00Z").toLocaleDateString("en-US", {
    month: "short",
    day: "numeric",
    year: year ? "numeric" : undefined,
    timeZone: "UTC",
  });

export function term(analysis: Analysis, kind: string) {
  const active = analysis.terms.filter(
    (t) => t.kind === kind && !["rejected", "superseded"].includes(t.state),
  );
  return active.find((t) => t.state === "confirmed") || active[0];
}
export const money = (n: number) => "$" + n.toLocaleString("en-US");

export function BrandIcon({ brand }: { brand: string }) {
  const marks: Record<string, ReactNode> = {
    Northline: <path d="M2 25 14 5l4.5 7.5L11 25H2Zm12 0 7-12 8 12H14Z" />,
    Atlas: (
      <g fill="none" stroke="currentColor" strokeWidth="2.1">
        <circle cx="16" cy="16" r="11" />
        <ellipse cx="16" cy="16" rx="5" ry="11" transform="rotate(35 16 16)" />
        <path d="m7 10 18 12" />
      </g>
    ),
    Ember: <path d="M15 3c1 8-10 9-9 17 1 10 18 13 20-1 0-4-2-6-5-10 0 4-2 5-3 6 1-5 0-8-3-12Z" />,
    Lumen: <path d="M16 1c2 10 5 13 15 15-10 2-13 5-15 15C14 21 11 18 1 16 11 14 14 11 16 1Z" />,
    Forma: <path d="M5 5h22a7 7 0 0 1-7 7H5zm0 9h15a7 7 0 0 1-7 7H5zm0 9h7l-7 6z" />,
    Fieldwork: <path d="M5 27V5h22v6H12v3h11v6H12v7z" />,
  };
  if (!Object.prototype.hasOwnProperty.call(marks, brand))
    return (
      <span aria-hidden="true" className="brand-icon custom">
        {brand.slice(0, 2).toUpperCase()}
      </span>
    );
  return (
    <span aria-hidden="true" className={"brand-icon " + brand}>
      <svg viewBox="0 0 32 32" fill="currentColor">
        {marks[brand]}
      </svg>
    </span>
  );
}

export function Modal({
  title,
  children,
  close,
}: {
  title: string;
  children: ReactNode;
  close: () => void;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const el = ref.current!;
    el.showModal();
    return () => el.close();
  }, []);
  return (
    <dialog
      aria-label={title}
      ref={ref}
      onCancel={close}
      onClick={(e) => {
        if (e.target === e.currentTarget) close();
      }}
    >
      <div className="modal-body">
        <div className="row spread">
          <h2>{title}</h2>
          <button className="icon-btn" aria-label="Close" onClick={close}>
            <X />
          </button>
        </div>
        {children}
      </div>
    </dialog>
  );
}
