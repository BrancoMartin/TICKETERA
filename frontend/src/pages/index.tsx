import Link from "next/link";

export default function Home() {
  return (
    <div className="min-h-screen bg-[var(--background)] px-4 py-12 sm:px-6 sm:py-20">
      <main className="max-w-2xl mx-auto text-center">
        <h1 className="text-4xl sm:text-5xl font-bold text-[var(--foreground)] mb-2">
          Festival Wachín
        </h1>
        <p className="text-lg sm:text-xl mb-8">
          EL Festival de tu corazon bebe
        </p>
        <div id="datos">
          <div
            id="FechaHoraLugar"
            className="grid max-w-md mx-auto gap-4 mb-12 sm:grid-cols-2 sm:mx-0"
          >
            <div id="fecha">
              <p className="text-sm mb-1">Fecha</p>
              <p className="text-2xl font-bold">07/11/2026</p>
            </div>
            <div id="hora">
              <p className="text-sm mb-1">Hora</p>
              <p className="text-2xl font-bold">16:00</p>
            </div>
            <div id="lugar">
              <p className="text-sm mb-1">Lugar</p>
              <p className="text-2xl font-bold">Villa Amelia</p>
            </div>
          </div>

          <div
            className="grid grid-cols-2 gap-4 mb-8 sm:grid-cols-4 sm:gap-6"
            id="precio"
          >
            <div>
              <p className="text-sm mb-1">Precio</p>
              <p className="text-2xl font-bold">ARS 7.000</p>
            </div>
            <div>
              <p className="text-sm mb-1">Capacidad</p>
              <p className="text-2xl font-bold">150 personas</p>
            </div>
            <div>
              <p className="text-sm mb-1">Máximo por compra</p>
              <p className="text-2xl font-bold">5 entradas</p>
            </div>
          </div>
        </div>

        <div className="mt-12 sm:mt-16">
          <Link
            href="/checkout"
            className="inline-block rounded-md px-6 py-3 bg-[var(--foreground)] text-[var(--background)] font-medium text-sm sm:text-base hover:bg-opacity-90 focus:outline-none focus:ring-2 focus:opacity-50 focus:ring-[var(--foreground)] focus:ring-offset-2"
          >
            Comprar entrada
          </Link>
        </div>
      </main>
    </div>
  );
}
