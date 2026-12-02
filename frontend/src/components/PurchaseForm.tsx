import { useState, type FormEvent } from "react";
import { startPurchase, type EventDetail } from "@/services/api";
import { formatMoney } from "@/lib/format";
import { LockIcon } from "@/components/Icons";

// Mirrors backend/src/services/purchase.py: letters, with inner spaces, apostrophes or hyphens.
const NAME_RE = new RegExp("^\\p{L}+(?:[ '-]\\p{L}+)*$", "u");
const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

type Field = "name" | "lastname" | "email";
type Errors = Partial<Record<Field, string>>;

const collapse = (value: string) => value.trim().split(/\s+/).join(" ");

export default function PurchaseForm({ event }: { event: EventDetail }) {
  const maxQuantity = Math.max(1, Math.min(event.max_tickets_per_purchase ?? 1, event.available ?? Infinity));
  const [values, setValues] = useState({ name: "", lastname: "", email: "", quantity: 1 });
  const [errors, setErrors] = useState<Errors>({});
  const [submitting, setSubmitting] = useState(false);
  const [serverError, setServerError] = useState("");

  const unitPrice = Number(event.price ?? 0);
  const total = (unitPrice * values.quantity).toFixed(2);

  const validate = (): Errors => {
    const next: Errors = {};
    if (!NAME_RE.test(collapse(values.name))) next.name = "Ingresá un nombre válido (solo letras).";
    if (!NAME_RE.test(collapse(values.lastname))) next.lastname = "Ingresá un apellido válido (solo letras).";
    if (!EMAIL_RE.test(values.email.trim())) next.email = "Ingresá un email válido.";
    return next;
  };

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (submitting) return;
    const found = validate();
    setErrors(found);
    if (Object.keys(found).length > 0) return;

    setSubmitting(true);
    setServerError("");
    try {
      const payment = await startPurchase({
        eventSlug: event.slug,
        buyerName: collapse(values.name),
        buyerLastname: collapse(values.lastname),
        buyerEmail: values.email.trim(),
        quantity: values.quantity,
      });
      window.location.assign(payment.payment_url);
    } catch (error) {
      setServerError(error instanceof Error ? error.message : "No se pudo iniciar el pago.");
      setSubmitting(false);
    }
  };

  const update = (field: Field) => (e: { target: { value: string } }) => {
    setValues({ ...values, [field]: e.target.value });
    if (errors[field]) setErrors({ ...errors, [field]: undefined });
  };

  return (
    <form className="form" onSubmit={handleSubmit} noValidate>
      <div className="form__row">
        <label className="field">
          <span className="field__label">Nombre</span>
          <input
            className={`input ${errors.name ? "input--invalid" : ""}`}
            value={values.name}
            onChange={update("name")}
            autoComplete="given-name"
            placeholder="Juan"
            maxLength={100}
          />
          {errors.name && <span className="field__error">{errors.name}</span>}
        </label>
        <label className="field">
          <span className="field__label">Apellido</span>
          <input
            className={`input ${errors.lastname ? "input--invalid" : ""}`}
            value={values.lastname}
            onChange={update("lastname")}
            autoComplete="family-name"
            placeholder="Pérez"
            maxLength={100}
          />
          {errors.lastname && <span className="field__error">{errors.lastname}</span>}
        </label>
      </div>

      <label className="field">
        <span className="field__label">Email</span>
        <input
          className={`input ${errors.email ? "input--invalid" : ""}`}
          type="email"
          value={values.email}
          onChange={update("email")}
          autoComplete="email"
          placeholder="tu@email.com"
          maxLength={254}
        />
        {errors.email ? (
          <span className="field__error">{errors.email}</span>
        ) : (
          <span className="field__hint">Te enviamos las entradas a este email.</span>
        )}
      </label>

      <label className="field">
        <span className="field__label">Cantidad</span>
        <select
          className="input"
          value={values.quantity}
          onChange={(e) => setValues({ ...values, quantity: Number(e.target.value) })}
        >
          {Array.from({ length: maxQuantity }, (_, i) => i + 1).map((n) => (
            <option key={n} value={n}>
              {n} {n === 1 ? "entrada" : "entradas"}
            </option>
          ))}
        </select>
      </label>

      <div className="summary">
        <span>Total</span>
        <strong>{formatMoney(total, event.currency)}</strong>
      </div>

      {serverError && (
        <div className="alert alert--error" role="alert">
          {serverError}
        </div>
      )}

      <button type="submit" className="btn btn--primary btn--lg btn--block" disabled={submitting}>
        {submitting ? "Redirigiendo a Mercado Pago..." : "Comprar con Mercado Pago"}
      </button>
      <p className="form__note">
        <LockIcon /> Pago 100% seguro. Tu reserva se mantiene unos minutos mientras pagás.
      </p>
    </form>
  );
}
