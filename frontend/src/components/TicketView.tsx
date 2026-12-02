import { useEffect, useState } from "react";
import Layout from "@/components/Layout";
import { Loading, Message } from "@/components/States";
import { getTicket, type TicketData, type TicketStatus } from "@/services/api";
import { formatDate, formatTime } from "@/lib/format";
import { eventPresentation } from "@/lib/eventPresentation";

const STATUS: Record<TicketStatus, { label: string; tone: "success" | "muted" | "danger" }> = {
  active: { label: "Válida", tone: "success" },
  used: { label: "Ya utilizada", tone: "muted" },
  cancelled: { label: "Cancelada", tone: "danger" },
};

export default function TicketView({ token }: { token: string }) {
  const [ticket, setTicket] = useState<TicketData | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    setTicket(null);
    setError("");
    getTicket(token)
      .then((data) => active && setTicket(data))
      .catch((err: Error) => active && setError(err.message));
    return () => {
      active = false;
    };
  }, [token]);

  if (!ticket) {
    return (
      <Layout title="Mi entrada">
        <div className="container section section--narrow">
          {error ? (
            <Message
              tone="error"
              title="Entrada no encontrada"
              message="El enlace es incorrecto o la entrada no existe. Usá el enlace del email de confirmación."
              action={{ href: "/", label: "Volver al inicio" }}
            />
          ) : (
            <Loading label="Cargando tu entrada..." />
          )}
        </div>
      </Layout>
    );
  }

  const status = STATUS[ticket.status] ?? { label: ticket.status, tone: "muted" as const };
  const holder = ticket.companion_name ?? `${ticket.buyer_name} ${ticket.buyer_lastname}`;
  const venue = [ticket.event.venue.name, ticket.event.venue.address, ticket.event.venue.city].filter(Boolean).join(", ");
  const presentation = eventPresentation(ticket.event);

  return (
    <Layout title={`Entrada · ${presentation.name}`}>
      <div className="container section section--narrow">
        <article className={`ticket${presentation.isFestival ? " ticket--festival" : ""}`}>
          <header className="ticket__header">
            <span className="eyebrow eyebrow--light">Entrada #{ticket.ticket_sequence}</span>
            <h1 className="ticket__title">{presentation.name}</h1>
            <span className={`badge badge--${status.tone}`}>{status.label}</span>
          </header>

          <div className="ticket__body">
            <dl className="ticket__grid">
              <div>
                <dt>Fecha</dt>
                <dd className="first-cap">{formatDate(ticket.event.event_date)}</dd>
              </div>
              <div>
                <dt>Horario</dt>
                <dd>{formatTime(ticket.event.start_time)}</dd>
              </div>
              <div className="ticket__wide">
                <dt>Lugar</dt>
                <dd>{venue || "A confirmar"}</dd>
              </div>
              <div className="ticket__wide">
                <dt>Titular</dt>
                <dd>{holder}</dd>
              </div>
              <div className="ticket__wide">
                <dt>Comprada por</dt>
                <dd>
                  {ticket.buyer_name} {ticket.buyer_lastname} · {ticket.buyer_email_masked}
                </dd>
              </div>
            </dl>
          </div>

          <div className="ticket__perforation" aria-hidden="true" />

          <div className="ticket__stub">
            {ticket.status === "active" ? (
              <>
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img className="ticket__qr" src={ticket.qr_code_url} alt="Código QR de la entrada" width={240} height={240} />
                <p className="ticket__hint">Mostrá este QR en el ingreso. No lo compartas.</p>
              </>
            ) : (
              <p className="ticket__hint">
                {ticket.status === "used" ? "Esta entrada ya fue utilizada." : "Esta entrada fue cancelada y no es válida."}
              </p>
            )}
          </div>
        </article>

        {ticket.status === "active" && (
          <div className="center mt">
            <button type="button" className="btn btn--ghost" onClick={() => window.print()}>
              Imprimir entrada
            </button>
          </div>
        )}
      </div>
    </Layout>
  );
}
