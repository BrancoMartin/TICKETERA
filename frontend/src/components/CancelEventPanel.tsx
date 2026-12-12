import { useEffect, useId, useRef, useState, type FormEvent } from "react";
import type { AdminEvent } from "@/services/api";

const MAX_REASON_LENGTH = 255;

type Errors = { reason?: string; slug?: string };

/**
 * Typed confirmation before cancelling an event for good. Cancelling cannot be undone and
 * queues an automatic refund for every buyer (S1), so the admin must type the exact slug
 * and a reason. `onConfirm` resolves to an error message, or null when it worked.
 */
export default function CancelEventPanel({
  id,
  event,
  busy,
  onConfirm,
  onClose,
}: {
  id: string;
  event: AdminEvent;
  busy: boolean;
  onConfirm: (reason: string) => Promise<string | null>;
  onClose: () => void;
}) {
  const baseId = useId();
  const titleId = `${baseId}-title`;
  const reasonId = `${baseId}-reason`;
  const reasonErrorId = `${baseId}-reason-error`;
  const slugId = `${baseId}-slug`;
  const slugErrorId = `${baseId}-slug-error`;

  const [reason, setReason] = useState("");
  const [typedSlug, setTypedSlug] = useState("");
  const [errors, setErrors] = useState<Errors>({});
  const [serverError, setServerError] = useState("");
  const reasonRef = useRef<HTMLTextAreaElement>(null);
  const slugRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    reasonRef.current?.focus();
  }, []);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (busy) return;
    const next: Errors = {};
    if (!reason.trim()) next.reason = "Escribí el motivo de la cancelación.";
    if (typedSlug.trim() !== event.slug) {
      next.slug = `Escribí exactamente "${event.slug}" para confirmar.`;
    }
    setErrors(next);
    setServerError("");
    if (next.reason) {
      reasonRef.current?.focus();
      return;
    }
    if (next.slug) {
      slugRef.current?.focus();
      return;
    }
    const failure = await onConfirm(reason.trim());
    if (failure) setServerError(failure);
  };

  return (
    <form id={id} className="cancel-event" onSubmit={handleSubmit} aria-labelledby={titleId} noValidate>
      <h4 id={titleId} className="cancel-event__title">
        Cancelar &quot;{event.name}&quot;
      </h4>

      <div className="cancel-event__warning">
        <p className="cancel-event__warning-lead">Esta acción no se puede deshacer.</p>
        <ul className="cancel-event__consequences">
          <li className="cancel-event__consequence">La venta se cierra para siempre y el evento queda como cancelado.</li>
          <li className="cancel-event__consequence">
            A cada persona que compró le devolvemos el dinero automáticamente, al medio de pago que usó, a través de
            Mercado Pago. No tenés que hacer nada más.
          </li>
          <li className="cancel-event__consequence">
            Las entradas dejan de valer a medida que Mercado Pago confirma cada devolución.
          </li>
        </ul>
      </div>

      <div className="field">
        <label className="field__label" htmlFor={reasonId}>
          Motivo de la cancelación *
        </label>
        <textarea
          ref={reasonRef}
          id={reasonId}
          className={`input${errors.reason ? " input--invalid" : ""}`}
          rows={2}
          maxLength={MAX_REASON_LENGTH}
          required
          value={reason}
          onChange={(e) => {
            setReason(e.target.value);
            if (errors.reason) setErrors({ ...errors, reason: undefined });
          }}
          aria-invalid={errors.reason ? true : undefined}
          aria-describedby={errors.reason ? reasonErrorId : undefined}
        />
        {errors.reason && (
          <span id={reasonErrorId} className="field__error" role="alert">
            {errors.reason}
          </span>
        )}
      </div>

      <div className="field">
        <label className="field__label" htmlFor={slugId}>
          Para confirmar, escribí <span className="cancel-event__slug">{event.slug}</span>
        </label>
        <input
          ref={slugRef}
          id={slugId}
          className={`input${errors.slug ? " input--invalid" : ""}`}
          value={typedSlug}
          onChange={(e) => {
            setTypedSlug(e.target.value);
            if (errors.slug) setErrors({ ...errors, slug: undefined });
          }}
          autoComplete="off"
          autoCapitalize="off"
          autoCorrect="off"
          spellCheck={false}
          required
          aria-invalid={errors.slug ? true : undefined}
          aria-describedby={errors.slug ? slugErrorId : undefined}
        />
        {errors.slug && (
          <span id={slugErrorId} className="field__error" role="alert">
            {errors.slug}
          </span>
        )}
      </div>

      {serverError && (
        <div className="alert alert--error cancel-event__error" role="alert">
          {serverError}
        </div>
      )}

      <div className="cancel-event__actions">
        <button type="submit" className="btn btn--sm btn--danger" disabled={busy}>
          {busy ? "Cancelando..." : "Cancelar evento y devolver el dinero"}
        </button>
        <button type="button" className="btn btn--sm btn--ghost" onClick={onClose} disabled={busy}>
          Volver
        </button>
      </div>
    </form>
  );
}
