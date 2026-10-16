import { useRouter } from "next/router";
import Link from "next/link";
import TicketView from "@/components/TicketView";

export default function TicketByTokenPage() {
  const router = useRouter();
  const { token } = router.query;

  if (!router.isReady) {
    return (
      <div className="min-h-screen bg-[var(--background)] px-4 py-12">
        <main className="max-w-md mx-auto text-center">
          <p className="text-lg text-[var(--foreground)]">Cargando entrada...</p>
        </main>
      </div>
    );
  }

  if (typeof token !== "string" || !token) {
    return (
      <div className="min-h-screen bg-[var(--background)] px-4 py-12">
        <main className="max-w-md mx-auto text-center">
          <h2 className="text-2xl font-bold text-[var(--foreground)] mb-4">
            Enlace inválido
          </h2>
          <Link href="/" className="text-[var(--foreground)] hover:underline">
            Volver al festival
          </Link>
        </main>
      </div>
    );
  }

  return <TicketView token={token} />;
}
