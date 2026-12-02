import { useState, type FormEvent } from "react";
import { useRouter } from "next/router";
import Layout from "@/components/Layout";
import TicketView from "@/components/TicketView";

const UUID_RE = /[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}/i;

export default function TicketLookupPage() {
  const router = useRouter();
  const { token } = router.query;
  const [link, setLink] = useState("");
  const [error, setError] = useState("");

  // Backwards compatibility: /ticket?token=<access_token>
  if (typeof token === "string" && token) return <TicketView token={token} />;

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    const match = link.match(UUID_RE);
    if (!match) {
      setError("Pegá el enlace completo que recibiste por email.");
      return;
    }
    router.push(`/ticket/${match[0].toLowerCase()}`);
  };

  return (
    <Layout title="Mi entrada">
      <div className="container section section--narrow">
        <div className="card state state--card">
          <span className="state__icon state__icon--neutral" aria-hidden="true">🎟</span>
          <h1 className="state__title">¿Dónde está mi entrada?</h1>
          <p className="state__text">
            Cuando se acredita el pago te enviamos un email con el enlace a cada entrada y su QR. Si lo tenés a mano, pegalo acá.
          </p>
          <form className="form form--inline" onSubmit={handleSubmit}>
            <input
              className={`input ${error ? "input--invalid" : ""}`}
              value={link}
              onChange={(e) => {
                setLink(e.target.value);
                setError("");
              }}
              placeholder="https://.../ticket/..."
              aria-label="Enlace de la entrada"
            />
            <button type="submit" className="btn btn--primary">
              Ver entrada
            </button>
          </form>
          {error && <span className="field__error">{error}</span>}
        </div>
      </div>
    </Layout>
  );
}
