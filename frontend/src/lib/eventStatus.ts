import type { EventDetail } from "@/services/api";
import { formatDate, formatTime } from "@/lib/format";

type SalesEvent = Pick<EventDetail, "sales_status" | "sold_out"> & Partial<Pick<EventDetail, "occurrence_status">>;

/** The backend refuses purchases of a suspended event even while sales are open. */
export function canBuyTickets(event: SalesEvent): boolean {
  return event.sales_status === "on_sale" && !event.sold_out && event.occurrence_status !== "suspended";
}

export function closedSalesMessage(event: SalesEvent): string {
  if (event.sales_status === "cancelled") return "Este evento fue cancelado.";
  if (event.occurrence_status === "suspended")
    return "La venta está detenida mientras el evento está suspendido.";
  if (event.sales_status === "on_sale" && event.sold_out)
    return "Las entradas para este evento están agotadas.";
  if (event.sales_status === "scheduled")
    return "La venta todavía no comenzó. Volvé pronto.";
  if (event.sales_status === "paused")
    return "La venta está pausada momentáneamente.";
  return "La venta de entradas para este evento está cerrada.";
}

export const CANCELLED_REFUND_MESSAGE =
  "Este evento fue cancelado. Te devolvemos el dinero automáticamente al medio de pago que usaste.";

type OccurrenceEvent = Pick<EventDetail, "occurrence_status" | "event_date" | "start_time">;

/** Short public notice for a suspended or postponed event; null while it is on schedule. */
export function occurrenceNotice(event: OccurrenceEvent): { title: string; text: string } | null {
  if (event.occurrence_status === "suspended") {
    return {
      title: "Evento suspendido",
      text: "El evento está suspendido hasta nuevo aviso.",
    };
  }
  if (event.occurrence_status === "postponed") {
    const text = event.event_date
      ? `El evento se postergó para el ${formatDate(event.event_date)}${
          event.start_time ? `, ${formatTime(event.start_time)}` : ""
        }.`
      : "El evento se postergó: fecha a confirmar.";
    return { title: "Evento postergado", text };
  }
  return null;
}
