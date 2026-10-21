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
    <div className="min-h-screen px-4 py-10 sm:py-16">
      <main className="mx-auto w-full max-w-lg">
        <div className="rw-panel px-6 py-10 text-center">
          <p className="rw-eyebrow">Festival Wachín</p>
          <h1 className="rw-display mt-3 text-3xl text-[var(--ink)] sm:text-4xl">
            ¡Gracias por tu compra!
          </h1>
          <p className="mt-4 text-[var(--ink-soft)]">
            Estamos confirmando tu pago con Mercado Pago. En cuanto se acredite,
            vas a recibir un email con el enlace a tu entrada y su código QR.
          </p>
          <p className="mt-4 text-sm text-[var(--ink-soft)]">
            El enlace del email tiene el formato{" "}
            <span className="font-mono">/ticket/&lt;token&gt;</span>. Guardalo
            para volver a ver tu entrada el día del evento.
          </p>
          <Link href="/" className="rw-button mt-6">
            Volver al inicio
          </Link>
        </div>
      </main>
    </div>
  );
}
