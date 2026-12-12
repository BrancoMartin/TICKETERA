import { useEffect, useId, useRef, useState, type FormEvent } from "react";
import { ApiError, requestRefundLink } from "@/services/api";

// Same rule as PurchaseForm: the backend has the final word (400 INVALID_EMAIL).
const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

/** Identical for every email, so the page never reveals who bought (S2). */
export const REFUND_LINK_SENT_MESSAGE =
  "Si compraste con ese email, te enviamos un enlace para confirmar la devolución. Revisá tu correo (y la carpeta de spam).";

const INVALID_EMAIL_MESSAGE = "Ingresá un email válido, por ejemplo nombre@correo.com.";

type Phase = "idle" | "submitting" | "sent";

function describeRequestError(error: unknown): { field?: string; general?: string } {
  if (!(error instanceof ApiError)) return { general: "No pudimos enviar el pedido. Probá de nuevo." };
  if (error.status === 400) return { field: INVALID_EMAIL_MESSAGE };
  if (error.status === 404) {
    return { general: "No encontramos este evento. Recargá la página para ver si sigue publicado." };
  }
  // 409 REFUNDS_NOT_OPEN, 429 RATE_LIMITED and NETWORK_ERROR already carry a Spanish message.
  return { general: error.message };
}

export default function RefundRequestForm({
  slug,
  variant = "default",
}: {
  slug: string;
  variant?: "default" | "festival";
}) {
  const baseId = useId();
  const panelId = `${baseId}-panel`;
  const emailId = `${baseId}-email`;
  const hintId = `${baseId}-hint`;
  const errorId = `${baseId}-error`;

  const [open, setOpen] = useState(false);
  const [email, setEmail] = useState("");
  const [phase, setPhase] = useState<Phase>("idle");
  const [fieldError, setFieldError] = useState("");
  const [generalError, setGeneralError] = useState("");
  const toggleRef = useRef<HTMLButtonElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);

  // Move focus into the form when it opens or when the buyer asks to use another email.
  useEffect(() => {
    if (open && phase === "idle") inputRef.current?.focus();
  }, [open, phase]);

  const close = () => {
    setOpen(false);
    setFieldError("");
    setGeneralError("");
    toggleRef.current?.focus();
  };

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault();
    if (phase === "submitting") return;
    const value = email.trim();
    if (!EMAIL_RE.test(value)) {
      setFieldError(INVALID_EMAIL_MESSAGE);
      inputRef.current?.focus();
      return;
    }

    setPhase("submitting");
    setFieldError("");
    setGeneralError("");
    try {
      await requestRefundLink(slug, value);
      setPhase("sent");
    } catch (error) {
      const described = describeRequestError(error);
      setFieldError(described.field ?? "");
      setGeneralError(described.general ?? "");
      setPhase("idle");
    }
  };

  const startOver = () => {
    setEmail("");
    setPhase("idle");
  };

  const submitting = phase === "submitting";

  return (
    <div className={`refund-request${variant === "festival" ? " refund-request--festival" : ""}`}>
      <button
        ref={toggleRef}
        type="button"
        className="btn btn--primary btn--lg refund-request__toggle"
        aria-expanded={open}
        aria-controls={panelId}
        onClick={() => (open ? close() : setOpen(true))}
      >
        Pedir devolución
      </button>

      <div id={panelId} className="refund-request__panel" hidden={!open}>
        <div className="refund-request__status" role="status" aria-live="polite">
          {phase === "sent" && <p className="alert alert--info refund-request__sent">{REFUND_LINK_SENT_MESSAGE}</p>}
        </div>

        {phase === "sent" ? (
          <button type="button" className="btn btn--ghost refund-request__again" onClick={startOver}>
            Usar otro email
          </button>
        ) : (
          <form className="form refund-request__form" onSubmit={handleSubmit} noValidate>
            <div className="field">
              <label className="field__label" htmlFor={emailId}>
                Email de la compra
              </label>
              <input
                ref={inputRef}
                id={emailId}
                className={`input${fieldError ? " input--invalid" : ""}`}
                type="email"
                inputMode="email"
                autoComplete="email"
                maxLength={254}
                required
                value={email}
                onChange={(e) => {
                  setEmail(e.target.value);
                  if (fieldError) setFieldError("");
                }}
                aria-invalid={fieldError ? true : undefined}
                aria-describedby={fieldError ? `${hintId} ${errorId}` : hintId}
              />
              <span id={hintId} className="field__hint">
                Usá el mismo email con el que compraste. Te mandamos un enlace para confirmar la devolución de cada compra.
              </span>
              {fieldError && (
                <span id={errorId} className="field__error" role="alert">
                  {fieldError}
                </span>
              )}
            </div>

            {generalError && (
              <div className="alert alert--error refund-request__error" role="alert">
                {generalError}
              </div>
            )}

            <div className="refund-request__actions">
              <button type="submit" className="btn btn--primary refund-request__submit" disabled={submitting}>
                {submitting ? "Enviando..." : "Enviarme el enlace"}
              </button>
              <button type="button" className="btn btn--ghost refund-request__cancel" onClick={close}>
                Cancelar
              </button>
            </div>
          </form>
        )}
      </div>
    </div>
  );
}
