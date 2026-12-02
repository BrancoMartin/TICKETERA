import Head from "next/head";
import Link from "next/link";
import type { ReactNode } from "react";

interface LayoutProps {
  title?: string;
  children: ReactNode;
}

const SITE_NAME = "TICKETERA";

export default function Layout({ title, children }: LayoutProps) {
  const pageTitle = title
    ? `${title} | ${SITE_NAME}`
    : `${SITE_NAME} — Entradas para tus eventos`;

  return (
    <>
      <Head>
        <title>{pageTitle}</title>
        <meta name="viewport" content="width=device-width, initial-scale=1" />
        <meta
          name="description"
          content="Ticketera de la productora BÁSICOS: elegí tu evento, pagá con Mercado Pago y recibí tu entrada con QR por email."
        />
      </Head>
      <div className="site">
        <a className="skip-link" href="#main">
          Saltar al contenido
        </a>

        <header className="site-header">
          <div className="container site-header__inner">
            <Link
              href="/"
              className="brand"
              aria-label="BÁSICOS Ticketera, ir al inicio"
            >
              <span className="brand__mark" aria-hidden="true">
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img src="/basicos.png" alt="" width={120} height={40} />
              </span>
              <span className="brand__name">{SITE_NAME}</span>
            </Link>
            <nav className="site-nav" aria-label="Navegación principal">
              <Link href="/#eventos" className="site-nav__link">
                Cartelera
              </Link>
              <Link href="/ticket" className="site-nav__link">
                Mi entrada
              </Link>
            </nav>
          </div>
        </header>

        <main className="site-main" id="main">
          {children}
        </main>

        <footer className="site-footer">
          <div className="container site-footer__inner">
            <div className="site-footer__brand">
              <span className="site-footer__mark">BÁSICOS</span>
              <p>
                © {new Date().getFullYear()} {SITE_NAME} · Productora BÁSICOS ·
                Pagos seguros con Mercado Pago.
              </p>
            </div>
            <nav className="site-footer__links" aria-label="Enlaces del sitio">
              <Link href="/#eventos" className="site-footer__link">
                Eventos
              </Link>
              <Link href="/ticket" className="site-footer__link">
                Mi entrada
              </Link>
              <Link href="/admin" className="site-footer__link">
                Organizadores
              </Link>
            </nav>
          </div>
        </footer>
      </div>
    </>
  );
}
