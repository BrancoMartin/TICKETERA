import { useRouter } from "next/router";
import Link from "next/link";
import TicketView from "@/components/TicketView";

export default function TicketInfoPage() {
  const router = useRouter();
  const { token } = router.query;

  if (typeof token === "string" && token) {
    return <TicketView token={token} />;
  }

  return (
    <div className="min-h-screen bg-[var(--background)] px-4 py-12 sm:px-6 sm:py-20">
      <main className="max-w-lg mx-auto text-center">
        <h1 className="text-3xl sm:text-4xl font-bold text-[var(--foreground)] mb-4">
          ¡Gracias por tu compra!
        </h1>
        <p className="text-lg text-[var(--foreground)] mb-6">
          Estamos confirmando tu pago con Mercado Pago. En cuanto se acredite,
          vas a recibir un email con el enlace a tu entrada y su código QR.
        </p>
        <p className="text-sm text-[var(--foreground)] mb-8">
          El enlace del email tiene el formato{" "}
          <span className="font-mono">/ticket/&lt;token&gt;</span>. Guardalo para
          volver a ver tu entrada el día del evento.
        </p>
        <Link
          href="/"
          className="inline-block rounded-md px-6 py-3 bg-[var(--foreground)] text-[var(--background)] font-medium"
        >
          Volver al inicio
        </Link>
      </main>
    </div>
  );
}
