import { useEffect, useState } from "react";
import Link from "next/link";
import Layout from "@/components/Layout";
import EventCard from "@/components/EventCard";
import { Loading, Message } from "@/components/States";
import { listEvents, type EventSummary } from "@/services/api";

type LoadState =
  | { kind: "loading" }
  | { kind: "error"; message: string }
  | { kind: "ready"; events: EventSummary[] };

export default function Home() {
  const [state, setState] = useState<LoadState>({ kind: "loading" });

  useEffect(() => {
    let active = true;
    listEvents()
      .then((data) => active && setState({ kind: "ready", events: data.items }))
      .catch(
        (error: Error) =>
          active && setState({ kind: "error", message: error.message }),
      );
    return () => {
      active = false;
    };
  }, []);

  return (
    <Layout>
      <section className="hero">
        <div className="container hero__inner">
          <div className="hero__content">
            <span className="eyebrow">Entradas oficiales · BÁSICOS</span>
            <h1 className="hero__title">
              Viví nuestros eventos{" "}
              <span className="text-gradient">en vivo</span>
            </h1>
            <p className="hero__lead">
              Elegí tu evento, comprá en minutos con Mercado Pago y recibí tu
              entrada con QR por email.
            </p>
            <div className="hero__actions">
              <a href="#eventos" className="btn btn--primary btn--lg">
                Ver eventos
              </a>
              <Link href="/ticket" className="btn btn--ghost btn--lg">
                Buscar mi entrada
              </Link>
            </div>
            <ul className="hero__steps" aria-label="Cómo comprar">
              <li>
                <strong>1</strong> Elegí el evento
              </li>
              <li>
                <strong>2</strong> Pagá con Mercado Pago
              </li>
              <li>
                <strong>3</strong> Recibí tu QR por email
              </li>
            </ul>
          </div>

          <div className="hero__visual" aria-hidden="true">
            <div className="hero-ticket">
              <div className="hero-ticket__top">
                <span className="hero-ticket__brand">BÁSICOS</span>
                <span className="hero-ticket__tag">ENTRADA</span>
              </div>
              <div className="hero-ticket__body">
                <span className="hero-ticket__label">Acceso oficial</span>
                <span className="hero-ticket__title">Admit One</span>
                <span className="hero-ticket__meta">
                  MÚSICA EN VIVO · QR DIGITAL
                </span>
              </div>
              <div className="hero-ticket__perf" />
              <div className="hero-ticket__stub">
                <span className="hero-ticket__qr" />
                <span className="hero-ticket__code">BASICOS · 001</span>
              </div>
            </div>
          </div>
        </div>
      </section>

      <section id="eventos" className="section">
        <div className="container">
          <div className="section__header">
            <div>
              <span className="eyebrow">Cartelera</span>
              <h2 className="section__title">Próximos eventos</h2>
            </div>
            {state.kind === "ready" && state.events.length > 0 && (
              <span className="section__count">
                {state.events.length}{" "}
                {state.events.length === 1 ? "evento" : "eventos"}
              </span>
            )}
          </div>

          {state.kind === "loading" && <Loading label="Cargando eventos..." />}

          {state.kind === "error" && (
            <Message
              tone="error"
              title="No pudimos cargar los eventos"
              message={state.message}
            >
              <button
                type="button"
                className="btn btn--primary"
                onClick={() => window.location.reload()}
              >
                Reintentar
              </button>
            </Message>
          )}

          {state.kind === "ready" && state.events.length === 0 && (
            <Message
              title="Todavía no hay eventos publicados"
              message="Volvé pronto: estamos preparando nuevas fechas."
            />
          )}

          {state.kind === "ready" && state.events.length > 0 && (
            <div className="event-grid">
              {state.events.map((event) => (
                <EventCard key={event.slug} event={event} />
              ))}
            </div>
          )}
        </div>
      </section>
    </Layout>
  );
}
