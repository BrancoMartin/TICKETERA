import Link from "next/link";

function PeaceIcon({ className = "" }: { className?: string }) {
  return (
    <svg
      viewBox="0 0 100 100"
      className={className}
      aria-hidden="true"
      focusable="false"
    >
      <circle
        cx="50"
        cy="50"
        r="43"
        fill="none"
        stroke="currentColor"
        strokeWidth="8"
      />
      <line
        x1="50"
        y1="7"
        x2="50"
        y2="93"
        stroke="currentColor"
        strokeWidth="8"
        strokeLinecap="round"
      />
      <line
        x1="50"
        y1="50"
        x2="21"
        y2="80"
        stroke="currentColor"
        strokeWidth="8"
        strokeLinecap="round"
      />
      <line
        x1="50"
        y1="50"
        x2="79"
        y2="80"
        stroke="currentColor"
        strokeWidth="8"
        strokeLinecap="round"
      />
    </svg>
  );
}

const TICKER_ITEMS = [
  "Paz",
  "Amor",
  "Música",
  "Festival Wachín",
  "07 · 11 · 2026",
  "Villa Amelia",
];

export default function Home() {
  return (
    <div className="festival">
      <div className="festival__ticker" aria-hidden="true">
        <div className="festival__ticker-track">
          {[0, 1].map((dup) => (
            <div className="festival__ticker-group" key={dup}>
              {TICKER_ITEMS.map((item) => (
                <span className="festival__ticker-item" key={`${dup}-${item}`}>
                  {item}
                  <span className="festival__ticker-dot" />
                </span>
              ))}
            </div>
          ))}
        </div>
      </div>

      <main className="festival__main">
        <section className="festival__hero">
          <div className="festival__burst" aria-hidden="true" />
          <span className="festival__badge">
            <PeaceIcon className="festival__peace" />
          </span>
          <p className="festival__eyebrow">Paz · Amor · Buena música</p>
          <h1 className="festival__title">
            <span className="festival__title-line">Festival</span>
            <span className="festival__title-line festival__title-line--accent">
              Wachín
            </span>
          </h1>
          <p className="festival__tagline">El festival de tu corazón, bebé</p>
          <div className="festival__wave" aria-hidden="true" />
        </section>

        <section className="festival__facts" aria-label="Datos del evento">
          <article className="festival__stub">
            <p className="festival__stub-label">Fecha</p>
            <p className="festival__stub-value">07 / 11 / 2026</p>
          </article>
          <article className="festival__stub">
            <p className="festival__stub-label">Hora</p>
            <p className="festival__stub-value">16:00</p>
          </article>
          <article className="festival__stub">
            <p className="festival__stub-label">Lugar</p>
            <p className="festival__stub-value">Villa Amelia</p>
          </article>
        </section>

        <section className="festival__badges" aria-label="Detalles de la entrada">
          <article className="festival__badge-card festival__badge-card--price">
            <p className="festival__badge-label">Anticipada</p>
            <p className="festival__badge-value">ARS 7.000</p>
            <p className="festival__badge-note">por persona</p>
          </article>
          <article className="festival__badge-card">
            <p className="festival__badge-label">Capacidad</p>
            <p className="festival__badge-value">150</p>
            <p className="festival__badge-note">personas</p>
          </article>
          <article className="festival__badge-card">
            <p className="festival__badge-label">Máximo por compra</p>
            <p className="festival__badge-value">5</p>
            <p className="festival__badge-note">entradas</p>
          </article>
        </section>

        <section className="festival__cta">
          <Link href="/checkout" className="rw-button festival__button">
            Comprar entrada
          </Link>
          <p className="festival__cta-note">
            Entrada digital con QR · Sin cuenta, sin vueltas
          </p>
        </section>
      </main>

      <footer className="festival__footer">
        <span>Festival Wachín · Villa Amelia</span>
        <PeaceIcon className="festival__footer-peace" />
        <span>Un día para recordar</span>
      </footer>
    </div>
  );
}
