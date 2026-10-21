import { useEffect, useState } from "react";
import Link from "next/link";
import { getTicket, TicketData } from "@/services/api";

const STATUS_LABEL: Record<string, string> = {
  active: "Válida",
  used: "Ya utilizada",
  cancelled: "Cancelada",
};

const STAMP_CLASS: Record<string, string> = {
  active: "rw-ticket__stamp--active",
  used: "rw-ticket__stamp--used",
  cancelled: "rw-ticket__stamp--cancelled",
};

function formatDate(value: string): string {
  const [y, m, d] = value.split("-");
  if (!y || !m || !d) return value;
  return `${d}/${m}/${y}`;
}

function formatTime(value: string): string {
  return value.slice(0, 5);
}

export default function TicketView({ token }: { token: string }) {
  const [ticket, setTicket] = useState<TicketData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    setLoading(true);
    getTicket(token)
      .then((data) => {
        if (active) setTicket(data);
      })
      .catch((err) => {
        if (active)
          setError(err instanceof Error ? err.message : "Ticket no encontrado");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [token]);

  if (loading) {
    return (
      <div className="min-h-screen px-4 py-10 sm:py-16">
        <main className="mx-auto w-full max-w-md text-center">
          <p className="mb-5 text-lg font-semibold text-[var(--ink-soft)]">
            Cargando tu entrada...
          </p>
          <div className="mx-auto h-12 w-12 animate-spin rounded-full border-4 border-[var(--gold)] border-t-[var(--purple)]" />
        </main>
      </div>
    );
  }

  if (error || !ticket) {
    return (
      <div className="min-h-screen px-4 py-10 sm:py-16">
        <main className="mx-auto w-full max-w-md text-center">
          <div className="rw-panel px-6 py-10">
            <h1 className="rw-display mb-3 text-3xl text-[var(--ink)]">
              Ticket no encontrado
            </h1>
            <p className="mb-6 text-[var(--ink-soft)]">
              {error || "El ticket no existe o el enlace es incorrecto."}
            </p>
            <Link href="/" className="rw-button">
              Volver al festival
            </Link>
          </div>
        </main>
      </div>
    );
  }

  const stampClass = STAMP_CLASS[ticket.status] ?? "";

  return (
    <div className="min-h-screen px-4 py-10 sm:py-16">
      <main className="mx-auto w-full max-w-xl">
        <p className="rw-eyebrow text-center">Entrada digital</p>

        <article className="rw-ticket mt-4">
          <div className="rw-ticket__body">
            <h1 className="rw-display rw-ticket__event">{ticket.event.name}</h1>
            <span className={`rw-ticket__stamp ${stampClass}`}>
              {STATUS_LABEL[ticket.status] ?? ticket.status}
            </span>

            <div className="rw-ticket__grid">
              <div>
                <p className="rw-ticket__label">Fecha</p>
                <p className="rw-ticket__value">
                  {formatDate(ticket.event.date)}
                </p>
              </div>
              <div>
                <p className="rw-ticket__label">Hora</p>
                <p className="rw-ticket__value">
                  {formatTime(ticket.event.time)}
                </p>
              </div>
              <div>
                <p className="rw-ticket__label">Lugar</p>
                <p className="rw-ticket__value">{ticket.event.location}</p>
              </div>
              <div>
                <p className="rw-ticket__label">Precio</p>
                <p className="rw-ticket__value">
                  ARS {ticket.event.price.toLocaleString("es-AR")}
                </p>
              </div>
            </div>

            <div className="rw-ticket__buyer">
              <p className="rw-ticket__buyer-name">
                {ticket.buyer_name} {ticket.buyer_lastname}
              </p>
              <p className="rw-ticket__buyer-email">{ticket.buyer_email}</p>
              <p className="rw-ticket__id">Identificador: {ticket.id}</p>
            </div>
          </div>

          <div className="rw-ticket__perf" />

          <div className="rw-ticket__stub">
            <div className="rw-ticket__qr">
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img
                src={ticket.qr_code_url}
                alt="QR de la entrada"
                width={256}
                height={256}
                className="h-64 w-64 max-w-full"
              />
            </div>
            <p className="rw-ticket__hint">
              Escaneá este QR en la entrada del evento
            </p>
          </div>
        </article>

        <div className="mt-8 text-center">
          <Link href="/" className="rw-link">
            Volver al festival
          </Link>
        </div>
      </main>
    </div>
  );
}
