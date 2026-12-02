import type { EventDetail } from "@/services/api";

type SalesEvent = Pick<EventDetail, "sales_status" | "sold_out">;

export function closedSalesMessage(event: SalesEvent): string {
  if (event.sales_status === "on_sale" && event.sold_out)
    return "Las entradas para este evento están agotadas.";
  if (event.sales_status === "scheduled")
    return "La venta todavía no comenzó. Volvé pronto.";
  if (event.sales_status === "paused")
    return "La venta está pausada momentáneamente.";
  if (event.sales_status === "cancelled") return "Este evento fue cancelado.";
  return "La venta de entradas para este evento está cerrada.";
}
