import { useEffect, useState } from "react";
import { useRouter } from "next/router";
import Layout from "@/components/Layout";
import PurchaseForm from "@/components/PurchaseForm";
import FestivalEventPage from "@/components/FestivalEventPage";
import EventStatusNotice from "@/components/EventStatusNotice";
import { CalendarIcon, ClockIcon, PinIcon } from "@/components/Icons";
import { Loading, Message } from "@/components/States";
import { getEvent, type EventDetail } from "@/services/api";
import { canBuyTickets, closedSalesMessage } from "@/lib/eventStatus";
import { eventPresentation } from "@/lib/eventPresentation";
import { availabilityBadge, formatDate, formatMoney, formatTime } from "@/lib/format";

type LoadState =
  | { kind: "loading" }
  | { kind: "not_found" }
  | { kind: "error"; message: string }
  | { kind: "ready"; event: EventDetail };

export default function EventPage() {
  const router = useRouter();
  const slug = typeof router.query.slug === "string" ? router.query.slug : null;
  const [state, setState] = useState<LoadState>({ kind: "loading" });

  useEffect(() => {
    if (!slug) return;
    let active = true;
    setState({ kind: "loading" });
    getEvent(slug)
      .then((event) => active && setState(event ? { kind: "ready", event } : { kind: "not_found" }))
      .catch((error: Error) => active && setState({ kind: "error", message: error.message }));
    return () => {
      active = false;
    };
  }, [slug]);

  if (state.kind !== "ready") {
    return (
      <Layout title="Evento">
        <div className="container section">
          {state.kind === "loading" && <Loading label="Cargando evento..." />}
          {state.kind === "not_found" && (
            <Message
              title="Evento no encontrado"
              message="El evento no existe o todavía no está publicado."
              action={{ href: "/", label: "Ver todos los eventos" }}
            />
          )}
          {state.kind === "error" && (
            <Message tone="error" title="No pudimos cargar el evento" message={state.message} action={{ href: "/", label: "Volver al inicio" }} />
          )}
        </div>
      </Layout>
    );
  }

  const { event } = state;
  const presentation = eventPresentation(event);

  if (presentation.isFestival) {
    return (
      <Layout title={presentation.name}>
        <FestivalEventPage event={event} presentation={presentation} />
      </Layout>
    );
  }

  const badge = availabilityBadge(event);
  const canBuy = canBuyTickets(event);
  const venueLine = [event.venue.address, event.venue.city].filter(Boolean).join(", ");
  const lead = presentation.shortDescription ?? event.short_description;

  return (
    <Layout title={presentation.name}>
      <section
        className="event-hero"
        style={event.hero_image_url ? { backgroundImage: `url("${event.hero_image_url}")` } : undefined}
      >
        <div className="container event-hero__inner">
          <span className={`badge badge--${badge.tone}`}>{badge.label}</span>
          <h1 className="event-hero__title">{presentation.name}</h1>
          {lead && <p className="event-hero__lead">{lead}</p>}
        </div>
      </section>

      <div className="container event-layout">
        <div className="event-layout__main">
          <EventStatusNotice event={event} />

          <div className="facts">
            <div className="fact">
              <span className="fact__icon" aria-hidden="true">
                <CalendarIcon />
              </span>
              <div>
                <span className="fact__label">Fecha</span>
                <span className="fact__value first-cap">{formatDate(event.event_date)}</span>
              </div>
            </div>
            <div className="fact">
              <span className="fact__icon" aria-hidden="true">
                <ClockIcon />
              </span>
              <div>
                <span className="fact__label">Horario</span>
                <span className="fact__value">{formatTime(event.start_time)}</span>
              </div>
            </div>
            <div className="fact">
              <span className="fact__icon" aria-hidden="true">
                <PinIcon />
              </span>
              <div>
                <span className="fact__label">Lugar</span>
                <span className="fact__value">{event.venue.name ?? "A confirmar"}</span>
                {venueLine && <span className="fact__sub">{venueLine}</span>}
              </div>
            </div>
          </div>

          {event.description && (
            <article className="card prose">
              <h2>Sobre el evento</h2>
              {event.description.split(/\n{2,}/).map((paragraph, index) => (
                <p key={index}>{paragraph}</p>
              ))}
            </article>
          )}

          {event.terms_text && (
            <details className="card terms">
              <summary>Términos y condiciones</summary>
              <p>{event.terms_text}</p>
            </details>
          )}
        </div>

        <aside className="event-layout__aside" id="comprar">
          <div className="card buy-card">
            <div className="buy-card__header">
              <span className="buy-card__label">Entrada general</span>
              <span className="buy-card__price">{formatMoney(event.price, event.currency)}</span>
              {canBuy && event.available !== null && event.available <= 20 && (
                <span className="buy-card__stock">¡Quedan solo {event.available}!</span>
              )}
            </div>
            {canBuy ? (
              <PurchaseForm event={event} />
            ) : (
              <div className="alert alert--info">{closedSalesMessage(event)}</div>
            )}
          </div>
        </aside>
      </div>
    </Layout>
  );
}
