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
    <div className="min-h-screen bg-[var(--background)] px-4 py-12 sm:px-6 sm:py-20">
      <main className="max-w-md mx-auto">
        {state === "error" && (
          <div className="bg-red-100 text-red-800 rounded-md p-8 mb-6 text-center">
            <h2 className="text-2xl font-bold mb-2">Error en el pago</h2>
            <p className="text-lg">{errorMessage}</p>
            <button
              onClick={() => setState("idle")}
              className="mt-4 inline-block text-[var(--foreground)] hover:underline"
            >
              Reintentar
            </button>
          </div>
        )}

        {state === "redirect" && (
          <div className="bg-yellow-100 text-[var(--foreground)] rounded-md p-8 mb-6 text-center">
            <h2 className="text-2xl font-bold mb-2">Procesando pago</h2>
            <p className="text-lg">
              Estás siendo redirigido a Mercado Pago. Por favor, completa el
              pago para continuar.
            </p>
          </div>
        )}

        {state === "idle" && (
          <form onSubmit={handleSubmit} className="space-y-6">
            <div>
              <label className="block text-sm font-medium text-[var(--foreground)] mb-2">
                Nombre(s)
              </label>
              <input
                value={form.nombre}
                onChange={(e) => setForm({ ...form, nombre: e.target.value })}
                placeholder="Juan"
                className="w-full rounded-md px-3 py-2 border border-gray-300 bg-white text-sm focus:outline-none focus:border-[var(--foreground)]"
                required
              />
              {errors.nombre && (
                <p className="text-sm text-red-600 mt-1">{errors.nombre}</p>
              )}
            </div>

            <div>
              <label className="block text-sm font-medium text-[var(--foreground)] mb-2">
                Apellido(s)
              </label>
              <input
                value={form.apellido}
                onChange={(e) => setForm({ ...form, apellido: e.target.value })}
                placeholder="Pérez"
                className="w-full rounded-md px-3 py-2 border border-gray-300 bg-white text-sm focus:outline-none focus:border-[var(--foreground)]"
                required
              />
              {errors.apellido && (
                <p className="text-sm text-red-600 mt-1">{errors.apellido}</p>
              )}
            </div>

            <div>
              <label className="block text-sm font-medium text-[var(--foreground)] mb-2">
                Email
              </label>
              <input
                value={form.email}
                onChange={(e) => setForm({ ...form, email: e.target.value })}
                type="email"
                placeholder="juan.perez@example.com"
                className="w-full rounded-md px-3 py-2 border border-gray-300 bg-white text-sm focus:outline-none focus:border-[var(--foreground)]"
                required
              />
              {errors.email && (
                <p className="text-sm text-red-600 mt-1">{errors.email}</p>
              )}
            </div>

            <div>
              <label className="block text-sm font-medium text-[var(--foreground)] mb-2">
                Cantidad de entradas (1-5)
              </label>
              <select
                value={form.cantidad}
                onChange={(e) =>
                  setForm({ ...form, cantidad: parseInt(e.target.value, 10) })
                }
                className="w-full rounded-md px-3 py-2 border border-gray-300 bg-white text-sm focus:outline-none focus:border-[var(--foreground)]"
                required
              >
                {[1, 2, 3, 4, 5].map((n) => (
                  <option key={n} value={n}>
                    {n} {n === 1 ? "entrada" : "entradas"}
                  </option>
                ))}
              </select>
            </div>

            <button
              type="submit"
              className="w-full rounded-md px-6 py-3 bg-[var(--foreground)] text-[var(--background)] font-medium text-sm sm:text-base hover:bg-opacity-90 focus:outline-none"
            >
              Continuar a Mercado Pago
            </button>

            <div className="text-center">
              <Link
                href="/"
                className="text-sm text-[var(--foreground)] hover:underline"
              >
                Volver al inicio
              </Link>
            </div>
          </form>
        )}
      </main>
    </div>
  );
}
