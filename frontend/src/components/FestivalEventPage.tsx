import PurchaseForm from "@/components/PurchaseForm";
import EventStatusNotice from "@/components/EventStatusNotice";
import { PeaceIcon } from "@/components/Icons";
import { canBuyTickets, closedSalesMessage } from "@/lib/eventStatus";
import { formatDate, formatMoney, formatTime, formatVenue } from "@/lib/format";
import type { EventPresentation } from "@/lib/eventPresentation";
import type { EventDetail } from "@/services/api";

function numericDate(value: string | null): string {
  if (!value) return "";
  const [year, month, day] = value.split("-");
  return [day, month, year].filter(Boolean).join(" · ");
}

export default function FestivalEventPage({
  event,
  presentation,
}: {
  event: EventDetail;
  presentation: EventPresentation;
}) {
  const canBuy = canBuyTickets(event);
  const cancelled = event.sales_status === "cancelled";
  // A cancelled or suspended event must not invite people to buy.
  const showBuyCta = !cancelled && event.occurrence_status !== "suspended";
  const venue = formatVenue(event.venue);
  const maxPerPurchase = event.max_tickets_per_purchase ?? null;
  const available = event.available;

  const tickerItems = [
    "Paz",
    "Amor",
    "Música",
    presentation.name,
    numericDate(event.event_date),
    event.venue.city ?? event.venue.name ?? "",
  ].filter(Boolean);

  return (
    <div className="festival">
      <div className="festival__ticker" aria-hidden="true">
        <div className="festival__ticker-track">
          {[0, 1].map((dup) => (
            <div className="festival__ticker-group" key={dup}>
              {tickerItems.map((item) => (
                <span className="festival__ticker-item" key={`${dup}-${item}`}>
                  {item}
                  <span className="festival__ticker-dot" />
                </span>
              ))}
            </div>
          ))}
        </div>
      </div>

      <main className="festival__main">
        <section className="festival__hero">
          <div className="festival__burst" aria-hidden="true" />
          <span className="festival__badge">
            <PeaceIcon className="festival__peace" />
          </span>
          <p className="festival__eyebrow">{presentation.eyebrow}</p>
          <h1 className="festival__title">
            <span className="festival__title-line">Festival</span>
            <span className="festival__title-line festival__title-line--accent">
              Wachín
            </span>
          </h1>
          <p className="festival__tagline">{presentation.tagline}</p>
          {showBuyCta && (
            <div className="festival__cta">
              <a href="#comprar" className="festival__button">
                Comprar entrada
              </a>
            </div>
          )}
          <div className="festival__wave" aria-hidden="true" />
        </section>

        <EventStatusNotice event={event} variant="festival" />

        <section className="festival__facts" aria-label="Datos del evento">
          <article className="festival__stub">
            <p className="festival__stub-label">Fecha</p>
            <p className="festival__stub-value first-cap">
              {formatDate(event.event_date, "long")}
            </p>
          </article>
          <article className="festival__stub">
            <p className="festival__stub-label">Hora</p>
            <p className="festival__stub-value">{formatTime(event.start_time)}</p>
          </article>
          <article className="festival__stub">
            <p className="festival__stub-label">Lugar</p>
            <p className="festival__stub-value">{venue}</p>
          </article>
        </section>

        <section className="festival__badges" aria-label="Detalles de la entrada">
          <article className="festival__badge-card festival__badge-card--price">
            <p className="festival__badge-label">Anticipada</p>
            <p className="festival__badge-value">
              {formatMoney(event.price, event.currency)}
            </p>
            <p className="festival__badge-note">por persona</p>
          </article>
          <article className="festival__badge-card">
            <p className="festival__badge-label">Disponibles</p>
            <p className="festival__badge-value">{available ?? "—"}</p>
            <p className="festival__badge-note">entradas</p>
          </article>
          <article className="festival__badge-card">
            <p className="festival__badge-label">Máx. por compra</p>
            <p className="festival__badge-value">{maxPerPurchase ?? "—"}</p>
            <p className="festival__badge-note">entradas</p>
          </article>
        </section>

        {!cancelled && (
          <section className="festival__buy" id="comprar">
            <div className="festival__buy-panel">
              <div className="festival__buy-head">
                <p className="festival__buy-label">Entrada anticipada</p>
                <p className="festival__buy-price">
                  {formatMoney(event.price, event.currency)}
                </p>
                <p className="festival__buy-note">
                  {available !== null ? `${available} disponibles` : "Cupo a confirmar"}
                  {maxPerPurchase !== null ? ` · máximo ${maxPerPurchase} por compra` : ""}
                </p>
              </div>
              {canBuy ? (
                <PurchaseForm event={event} />
              ) : (
                <div className="alert alert--info">{closedSalesMessage(event)}</div>
              )}
            </div>
          </section>
        )}

        {(event.description || event.terms_text) && (
          <section className="festival__notes" aria-label="Información del evento">
            {event.description && (
              <article className="festival__note">
                <h2 className="festival__note-title">Sobre el evento</h2>
                {event.description.split(/\n{2,}/).map((paragraph, index) => (
                  <p key={index}>{paragraph}</p>
                ))}
              </article>
            )}
            {event.terms_text && (
              <details className="festival__note">
                <summary>Términos y condiciones</summary>
                <p>{event.terms_text}</p>
              </details>
            )}
          </section>
        )}

        <p className="festival__cta-note">
          Entrada digital con QR · Sin cuenta, sin vueltas
        </p>
      </main>
    </div>
  );
}
