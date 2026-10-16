import { useEffect, useState } from "react";
import Link from "next/link";
import { getTicket, TicketData } from "@/services/api";

const STATUS_LABEL: Record<string, string> = {
  active: "Válida",
  used: "Ya utilizada",
  cancelled: "Cancelada",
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
      <div className="min-h-screen bg-[var(--background)] px-4 py-12 sm:px-6 sm:py-20">
        <main className="max-w-md mx-auto text-center">
          <p className="text-lg text-[var(--foreground)] mb-4">
            Cargando entrada...
          </p>
          <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-[var(--foreground)] mx-auto" />
        </main>
      </div>
    );
  }

  if (error || !ticket) {
    return (
      <div className="min-h-screen bg-[var(--background)] px-4 py-12 sm:px-6 sm:py-20">
        <main className="max-w-md mx-auto text-center">
          <h2 className="text-2xl font-bold text-[var(--foreground)] mb-4">
            Ticket no encontrado
          </h2>
          <p className="text-[var(--foreground)] mb-6">
            {error || "El ticket no existe o el enlace es incorrecto."}
          </p>
          <Link
            href="/"
            className="inline-block text-[var(--foreground)] hover:underline"
          >
            Volver al festival
          </Link>
        </main>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-[var(--background)] px-4 py-12 sm:px-6 sm:py-20">
      <main className="max-w-2xl mx-auto text-center">
        <h1 className="text-3xl sm:text-4xl font-bold text-[var(--foreground)] mb-2">
          {ticket.event.name}
        </h1>
        <p className="text-sm uppercase tracking-wide text-[var(--foreground)] mb-8">
          {STATUS_LABEL[ticket.status] ?? ticket.status}
        </p>

        <div className="grid max-w-md mx-auto gap-4 mb-8 sm:grid-cols-2 sm:mx-0">
          <div>
            <p className="text-sm text-[var(--foreground)] mb-1">Fecha</p>
            <p className="text-xl font-bold">{formatDate(ticket.event.date)}</p>
          </div>
          <div>
            <p className="text-sm text-[var(--foreground)] mb-1">Hora</p>
            <p className="text-xl font-bold">{formatTime(ticket.event.time)}</p>
          </div>
          <div>
            <p className="text-sm text-[var(--foreground)] mb-1">Lugar</p>
            <p className="text-xl font-bold">{ticket.event.location}</p>
          </div>
          <div>
            <p className="text-sm text-[var(--foreground)] mb-1">Precio</p>
            <p className="text-xl font-bold">
              ARS {ticket.event.price.toLocaleString("es-AR")}
            </p>
          </div>
        </div>

        <div className="mb-8">
          <h2 className="text-xl font-medium text-[var(--foreground)] mb-2">
            {ticket.buyer_name} {ticket.buyer_lastname}
          </h2>
          <p className="text-sm text-[var(--foreground)]">{ticket.buyer_email}</p>
          <p className="text-xs text-[var(--foreground)] mt-2 break-all">
            Identificador: {ticket.id}
          </p>
        </div>

        <div className="bg-white border rounded-md p-4 inline-block">
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img
            src={ticket.qr_code_url}
            alt="QR de la entrada"
            width={256}
            height={256}
            className="w-64 h-64"
          />
        </div>

        <p className="text-center text-[var(--foreground)] mt-8">
          Escaneá este QR en la entrada del evento
        </p>
      </main>
    </div>
  );
}
