import { useRouter } from "next/router";
import Link from "next/link";
import TicketView from "@/components/TicketView";

export default function TicketByTokenPage() {
  const router = useRouter();
  const { token } = router.query;

  if (!router.isReady) {
    return (
      <div className="min-h-screen px-4 py-10 sm:py-16">
        <main className="mx-auto w-full max-w-md text-center">
          <p className="text-lg font-semibold text-[var(--ink-soft)]">
            Cargando tu entrada...
          </p>
        </main>
      </div>
    );
  }

  if (typeof token !== "string" || !token) {
    return (
      <div className="min-h-screen px-4 py-10 sm:py-16">
        <main className="mx-auto w-full max-w-md text-center">
          <div className="rw-panel px-6 py-10">
            <h1 className="rw-display mb-4 text-3xl text-[var(--ink)]">
              Enlace inválido
            </h1>
            <Link href="/" className="rw-link">
              Volver al festival
            </Link>
          </div>
        </main>
      </div>
    );
  }

  return <TicketView token={token} />;
}
