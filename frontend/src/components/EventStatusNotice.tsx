import { useId } from "react";
import RefundRequestForm from "@/components/RefundRequestForm";
import { CANCELLED_REFUND_MESSAGE, occurrenceNotice } from "@/lib/eventStatus";
import type { EventDetail } from "@/services/api";

type NoticeEvent = Pick<
  EventDetail,
  "slug" | "sales_status" | "occurrence_status" | "refund_requests_open" | "event_date" | "start_time"
>;

/**
 * Public notice for a cancelled, suspended or postponed event. While the backend reports
 * `refund_requests_open`, everybody sees the "Pedir devolución" button (S2, A3). A
 * cancelled event never shows the button: its buyers are refunded automatically (S1).
 */
export default function EventStatusNotice({
  event,
  variant = "default",
}: {
  event: NoticeEvent;
  variant?: "default" | "festival";
}) {
  const headingId = useId();
  const cancelled = event.sales_status === "cancelled";
  const occurrence = cancelled ? null : occurrenceNotice(event);
  const refundsOpen = !cancelled && event.refund_requests_open === true;

  if (!cancelled && !occurrence && !refundsOpen) return null;

  const title = cancelled ? "Evento cancelado" : occurrence?.title ?? "Devoluciones habilitadas";
  const text = cancelled ? CANCELLED_REFUND_MESSAGE : occurrence?.text;
  const classes = [
    "event-status-notice",
    variant === "festival" ? "event-status-notice--festival" : "",
    cancelled ? "event-status-notice--cancelled" : "",
  ]
    .filter(Boolean)
    .join(" ");

  return (
    <section className={classes} aria-labelledby={headingId}>
      <p className="event-status-notice__eyebrow">Aviso importante</p>
      <h2 id={headingId} className="event-status-notice__title">
        {title}
      </h2>
      {text && <p className="event-status-notice__text">{text}</p>}
      {refundsOpen && (
        <>
          <p className="event-status-notice__text">
            Si compraste entradas y preferís que te devolvamos el dinero, pedilo con el email que usaste en la compra.
          </p>
          <RefundRequestForm slug={event.slug} variant={variant} />
        </>
      )}
    </section>
  );
}
