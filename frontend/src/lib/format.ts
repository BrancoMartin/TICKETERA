import type { SalesStatus, Venue } from "@/services/api";

/** "2026-12-12" -> "sábado 12 de diciembre de 2026" (no timezone shift). */
export function formatDate(value: string | null, style: "long" | "short" = "long"): string {
  if (!value) return "Fecha a confirmar";
  const [year, month, day] = value.split("-").map(Number);
  if (!year || !month || !day) return value;
  const date = new Date(Date.UTC(year, month - 1, day));
  return new Intl.DateTimeFormat("es-AR", {
    timeZone: "UTC",
    ...(style === "long"
      ? { weekday: "long", day: "numeric", month: "long", year: "numeric" }
      : { day: "2-digit", month: "short" }),
  }).format(date);
}

export function dateParts(value: string | null): { day: string; month: string } | null {
  if (!value) return null;
  const [year, month, day] = value.split("-").map(Number);
  if (!year || !month || !day) return null;
  const date = new Date(Date.UTC(year, month - 1, day));
  return {
    day: String(day).padStart(2, "0"),
    month: new Intl.DateTimeFormat("es-AR", { timeZone: "UTC", month: "short" })
      .format(date)
      .replace(".", "")
      .toUpperCase(),
  };
}

export function formatTime(value: string | null): string {
  return value ? `${value.slice(0, 5)} h` : "Horario a confirmar";
}

export function formatMoney(value: string | null, currency = "ARS"): string {
  if (value === null) return "Precio a confirmar";
  const amount = Number(value);
  if (Number.isNaN(amount)) return value;
  return new Intl.NumberFormat("es-AR", {
    style: "currency",
    currency,
    maximumFractionDigits: amount % 1 === 0 ? 0 : 2,
  }).format(amount);
}

export function formatVenue(venue: Venue): string {
  return [venue.name, venue.city].filter(Boolean).join(" · ") || "Lugar a confirmar";
}

export const SALES_LABEL: Record<SalesStatus, string> = {
  draft: "Borrador",
  scheduled: "Próximamente",
  on_sale: "En venta",
  paused: "Venta pausada",
  closed: "Venta cerrada",
  cancelled: "Cancelado",
};

/** Public badge for an event, accounting for sold-out stock. */
export function availabilityBadge(event: { sales_status: SalesStatus; sold_out: boolean }): {
  label: string;
  tone: "success" | "warning" | "muted" | "danger";
} {
  if (event.sales_status === "on_sale" && event.sold_out) return { label: "Agotado", tone: "danger" };
  if (event.sales_status === "on_sale") return { label: "En venta", tone: "success" };
  if (event.sales_status === "paused" || event.sales_status === "scheduled") {
    return { label: SALES_LABEL[event.sales_status], tone: "warning" };
  }
  return { label: SALES_LABEL[event.sales_status], tone: "muted" };
}
