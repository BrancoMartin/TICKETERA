import { useState } from "react";
import Link from "next/link";
import { startPayment } from "@/services/api";

const NAME_RE = /^[A-Za-zÁÉÍÓÚÜÑáéíóúüñ\s]+$/;
const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

type FormErrors = {
  nombre?: string;
  apellido?: string;
  email?: string;
};

export default function Checkout() {
  const [form, setForm] = useState({
    nombre: "",
    apellido: "",
    email: "",
    cantidad: 1,
  });
  const [errors, setErrors] = useState<FormErrors>({});
  const [state, setState] = useState<"idle" | "error" | "redirect">("idle");
  const [errorMessage, setErrorMessage] = useState("");

  const validate = (): boolean => {
    const next: FormErrors = {};
    if (!NAME_RE.test(form.nombre.trim())) {
      next.nombre = "Solo letras y espacios";
    }
    if (!NAME_RE.test(form.apellido.trim())) {
      next.apellido = "Solo letras y espacios";
    }
    if (!EMAIL_RE.test(form.email.trim())) {
      next.email = "Email inválido";
    }
    setErrors(next);
    return Object.keys(next).length === 0;
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();

    console.log("DATOS DENTRO DE HANDLE SUBMIT", e);

    if (!validate()) return;

    setState("redirect");
    try {
      const data = await startPayment(
        form.nombre.trim(),
        form.apellido.trim(),
        form.email.trim(),
        form.cantidad,
      );

      if (data.payment_url) {
        window.location.href = data.payment_url;
        return;
      }

      setErrorMessage("No se pudo iniciar el pago. Inténtalo nuevamente.");
      setState("error");
    } catch (error) {
      setErrorMessage(
        error instanceof Error ? error.message : "Error al iniciar el pago",
      );
      setState("error");
    }
  };

  return (
    <div className="min-h-screen px-4 py-10 sm:py-16">
      <main className="mx-auto w-full max-w-md">
        <header className="checkout__header">
          <p className="rw-eyebrow">Festival Wachín</p>
          <h1 className="rw-display checkout__title">Reservá tu entrada</h1>
          <p className="checkout__subtitle">
            Completá tus datos y seguí el pago en Mercado Pago.
          </p>
        </header>

        {state === "error" && (
          <div className="checkout__notice checkout__notice--error">
            <h2 className="rw-display">Ups, algo salió mal</h2>
            <p>{errorMessage}</p>
            <button
              type="button"
              onClick={() => setState("idle")}
              className="rw-link"
            >
              Reintentar
            </button>
          </div>
        )}

        {state === "redirect" && (
          <div className="checkout__notice checkout__notice--pending">
            <h2 className="rw-display">Procesando pago</h2>
            <p>
              Estás siendo redirigido a Mercado Pago. Completá el pago para
              continuar.
            </p>
          </div>
        )}

        {state === "idle" && (
          <form onSubmit={handleSubmit} className="space-y-6" noValidate>
            <div>
              <label className="block mb-2">Nombre(s)</label>
              <input
                value={form.nombre}
                onChange={(e) => setForm({ ...form, nombre: e.target.value })}
                placeholder="Juan"
                className="w-full px-4 py-3"
                required
              />
              {errors.nombre && (
                <p className="checkout__error">{errors.nombre}</p>
              )}
            </div>

            <div>
              <label className="block mb-2">Apellido(s)</label>
              <input
                value={form.apellido}
                onChange={(e) => setForm({ ...form, apellido: e.target.value })}
                placeholder="Pérez"
                className="w-full px-4 py-3"
                required
              />
              {errors.apellido && (
                <p className="checkout__error">{errors.apellido}</p>
              )}
            </div>

            <div>
              <label className="block mb-2">Email</label>
              <input
                value={form.email}
                onChange={(e) => setForm({ ...form, email: e.target.value })}
                type="email"
                placeholder="juan.perez@example.com"
                className="w-full px-4 py-3"
                required
              />
              {errors.email && (
                <p className="checkout__error">{errors.email}</p>
              )}
            </div>

            <div>
              <label className="block mb-2">Cantidad de entradas (1-5)</label>
              <select
                value={form.cantidad}
                onChange={(e) =>
                  setForm({ ...form, cantidad: parseInt(e.target.value, 10) })
                }
                className="w-full px-4 py-3"
                required
              >
                {[1, 2, 3, 4, 5].map((n) => (
                  <option key={n} value={n}>
                    {n} {n === 1 ? "entrada" : "entradas"}
                  </option>
                ))}
              </select>
            </div>

            <button type="submit" className="rw-button w-full">
              Continuar a Mercado Pago
            </button>

            <div className="text-center">
              <Link href="/" className="rw-link checkout__back">
                Volver al inicio
              </Link>
            </div>
          </form>
        )}
      </main>
    </div>
  );
}
