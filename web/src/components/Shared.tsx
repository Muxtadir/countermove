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
    Sora: <path d="M16 16C-3 14 9-5 16 10c7-15 19 4 0 6 19 2 7 21 0 6-7 15-19-4 0-6Z" />,
    Brio: (
      <path
        d="M5 5h12c9 0 10 8 5 11 8 3 5 12-3 12H5Zm7 5v4h5a2 2 0 0 0 0-4Zm0 9v4h6a2 2 0 0 0 0-4Z"
        fillRule="evenodd"
      />
    ),
    Talo: (
      <g fill="none" stroke="currentColor" strokeWidth="3">
        <circle cx="16" cy="16" r="11" />
        <path d="M16 27V16Q16 8 5 16M16 16Q18 9 26 13" />
      </g>
    ),
    Rove: <path d="M3 25 14 6h7L10 25Zm11 0 10-17 5 8-6 9Z" />,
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

const portraits = [
  "Maya Ortiz",
  "Noah Kim",
  "Sofia Patel",
  "Jules Carter",
  "Elle Morgan",
  "Theo Jameson",
  "Liv Meyer",
  "Iris Chen",
  "Manager",
];
export function Avatar({ name }: { name: string }) {
  const i = portraits.indexOf(name);
  if (i < 0)
    return (
      <span className="initials" aria-hidden="true">
        {name
          .split(/\s+/)
          .map((s) => s[0])
          .slice(0, 2)
          .join("")}
      </span>
    );
  return (
    <span
      className="avatar"
      aria-hidden="true"
      style={{ backgroundPosition: (i % 3) * 50 + "% " + Math.floor(i / 3) * 50 + "%" }}
    />
  );
}
