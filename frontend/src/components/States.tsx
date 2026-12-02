import Link from "next/link";
import type { ReactNode } from "react";

export function Loading({ label = "Cargando..." }: { label?: string }) {
  return (
    <div className="state" role="status" aria-live="polite">
      <span className="spinner" aria-hidden="true" />
      <p className="state__text">{label}</p>
    </div>
  );
}

interface MessageProps {
  title: string;
  message?: ReactNode;
  tone?: "neutral" | "error" | "success" | "warning";
  action?: { href: string; label: string };
  children?: ReactNode;
}

const ICONS: Record<NonNullable<MessageProps["tone"]>, string> = {
  neutral: "i",
  error: "!",
  success: "✓",
  warning: "…",
};

export function Message({ title, message, tone = "neutral", action, children }: MessageProps) {
  return (
    <div className="card state state--card">
      <span className={`state__icon state__icon--${tone}`} aria-hidden="true">
        {ICONS[tone]}
      </span>
      <h1 className="state__title">{title}</h1>
      {message && <p className="state__text">{message}</p>}
      {children}
      {action && (
        <Link href={action.href} className="btn btn--primary">
          {action.label}
        </Link>
      )}
    </div>
  );
}
