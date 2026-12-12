import { useEffect, useRef, useState, type RefObject } from "react";
import Layout from "@/components/Layout";
import { Loading, Message } from "@/components/States";
import {
  ApiError,
  confirmRefundRequest,
  describeRefundReason,
  getRefundRequest,
  type RefundRequestData,
  type RefundRequestStatus,
} from "@/services/api";
import { formatDate, formatMoney, formatTime } from "@/lib/format";
import { presentEventName } from "@/lib/eventPresentation";

export const REFUND_REQUESTED_MESSAGE =
  "Pedimos la devolución a Mercado Pago. La vas a ver en tu medio de pago en los próximos días.";

type LoadState =
  | { kind: "loading" }
  | { kind: "ready"; data: RefundRequestData }
  | { kind: "invalid" }
  | { kind: "expired" }
  | { kind: "error"; message: string; rateLimited: boolean };

const STATUS_BADGE: Record<RefundRequestStatus, { label: string; tone: "success" | "warning" | "info" | "muted" }> = {
  awaiting_confirmation: { label: "Falta tu confirmación", tone: "warning" },
  requested: { label: "Devolución pedida", tone: "info" },
  refunded: { label: "Dinero devuelto", tone: "success" },
  not_eligible: { label: "Sin devolución", tone: "muted" },
};

function stateFromError(error: unknown): LoadState {
  if (error instanceof ApiError && error.status === 404) return { kind: "invalid" };
  if (error instanceof ApiError && error.status === 410) return { kind: "expired" };
  return {
    kind: "error",
    message: error instanceof Error ? error.message : "No pudimos cargar la devolución.",
    rateLimited: error instanceof ApiError && error.status === 429,
  };
}

function amountLabel(status: RefundRequestStatus): string {
  if (status === "refunded") return "Monto devuelto";
  if (status === "not_eligible") return "Monto de la compra";
  return "Monto a devolver";
}

export default function RefundRequestView({ token }: { token: string }) {
  const [state, setState] = useState<LoadState>({ kind: "loading" });
  const [attempt, setAttempt] = useState(0);
  const [confirming, setConfirming] = useState(false);
  const [confirmError, setConfirmError] = useState("");
  const [focusOutcome, setFocusOutcome] = useState(false);
  const outcomeRef = useRef<HTMLHeadingElement>(null);

  useEffect(() => {
    let active = true;
    setState({ kind: "loading" });
    getRefundRequest(token)
      .then((data) => active && setState({ kind: "ready", data }))
      .catch((error: unknown) => active && setState(stateFromError(error)));
    return () => {
      active = false;
    };
  }, [token, attempt]);

  // The confirm button disappears after confirming: hand focus to the outcome heading.
  useEffect(() => {
    if (!focusOutcome) return;
    outcomeRef.current?.focus();
    setFocusOutcome(false);
  }, [focusOutcome]);

  const updateData = (patch: Partial<RefundRequestData>) =>
    setState((current) => (current.kind === "ready" ? { kind: "ready", data: { ...current.data, ...patch } } : current));

  const confirm = async () => {
    if (confirming) return;
    setConfirming(true);
    setConfirmError("");
    try {
      const result = await confirmRefundRequest(token);
      updateData({ status: result.status, reason: null });
      setFocusOutcome(true);
    } catch (error) {
      if (error instanceof ApiError && error.code === "REFUND_NOT_ELIGIBLE") {
        updateData({ status: "not_eligible", reason: error.details?.reason as RefundRequestData["reason"] });
        setFocusOutcome(true);
      } else if (error instanceof ApiError && (error.status === 404 || error.status === 410)) {
        setState(stateFromError(error));
      } else {
        setConfirmError(error instanceof Error ? error.message : "No pudimos pedir la devolución. Probá de nuevo.");
      }
    } finally {
      setConfirming(false);
    }
  };

  return (
    <Layout title="Devolución de tu compra">
      <div className="container section section--narrow">
        {state.kind === "loading" && <Loading label="Cargando tu compra..." />}

        {state.kind === "invalid" && (
          <Message
            tone="error"
            title="El enlace no es válido"
            message="No encontramos esta devolución. Revisá que hayas abierto el enlace completo desde el email, o pedí uno nuevo desde la página del evento."
            action={{ href: "/#eventos", label: "Ir a los eventos" }}
          />
        )}

        {state.kind === "expired" && (
          <Message
            tone="warning"
            title="El enlace venció"
            message="Los enlaces para confirmar una devolución duran 24 horas. Pedí uno nuevo desde la página del evento con el botón «Pedir devolución»."
            action={{ href: "/#eventos", label: "Ir a los eventos" }}
          />
        )}

        {state.kind === "error" && (
          <Message
            tone={state.rateLimited ? "warning" : "error"}
            title={state.rateLimited ? "Demasiados intentos" : "No pudimos cargar la devolución"}
            message={state.message}
          >
            <button type="button" className="btn btn--primary" onClick={() => setAttempt((n) => n + 1)}>
              Reintentar
            </button>
          </Message>
        )}

        {state.kind === "ready" && (
          <RefundDetails
            data={state.data}
            confirming={confirming}
            confirmError={confirmError}
            onConfirm={confirm}
            outcomeRef={outcomeRef}
          />
        )}
      </div>
    </Layout>
  );
}

function RefundDetails({
  data,
  confirming,
  confirmError,
  onConfirm,
  outcomeRef,
}: {
  data: RefundRequestData;
  confirming: boolean;
  confirmError: string;
  onConfirm: () => void;
  outcomeRef: RefObject<HTMLHeadingElement>;
}) {
  const badge = STATUS_BADGE[data.status] ?? { label: data.status, tone: "muted" as const };

  return (
    <article className="card refund-view">
      <header className="refund-view__header">
        <span className="eyebrow">Devolución de tu compra</span>
        <h1 className="refund-view__title">{presentEventName(data.event)}</h1>
        <span className={`badge badge--${badge.tone}`}>{badge.label}</span>
      </header>

      <dl className="refund-view__details">
        <div className="refund-view__detail">
          <dt className="refund-view__label">Fecha</dt>
          <dd className="refund-view__value first-cap">{formatDate(data.event.event_date)}</dd>
        </div>
        <div className="refund-view__detail">
          <dt className="refund-view__label">Horario</dt>
          <dd className="refund-view__value">{formatTime(data.event.start_time)}</dd>
        </div>
        <div className="refund-view__detail">
          <dt className="refund-view__label">Entradas</dt>
          <dd className="refund-view__value">{data.quantity}</dd>
        </div>
        <div className="refund-view__detail">
          <dt className="refund-view__label">{amountLabel(data.status)}</dt>
          <dd className="refund-view__value refund-view__value--amount">{formatMoney(data.amount, data.currency)}</dd>
        </div>
      </dl>

      {data.status === "awaiting_confirmation" ? (
        <div className="refund-view__confirm">
          <p className="refund-view__text">
            Al confirmar, le pedimos a Mercado Pago que te devuelva el total de esta compra al medio de pago que usaste.
            Cuando se acredite, las entradas de esta compra dejan de ser válidas.
          </p>
          {confirmError && (
            <div className="alert alert--error refund-view__error" role="alert">
              {confirmError}
            </div>
          )}
          <button
            type="button"
            className="btn btn--primary btn--lg btn--block"
            onClick={onConfirm}
            disabled={confirming}
          >
            {confirming ? "Confirmando..." : "Confirmar devolución"}
          </button>
        </div>
      ) : (
        <div className={`refund-view__outcome refund-view__outcome--${data.status.replace(/_/g, "-")}`}>
          <h2 className="refund-view__outcome-title" ref={outcomeRef} tabIndex={-1}>
            {data.status === "requested" && "Devolución pedida"}
            {data.status === "refunded" && "Te devolvimos el dinero"}
            {data.status === "not_eligible" && "No se puede devolver esta compra"}
          </h2>
          <p className="refund-view__text">
            {data.status === "requested" && REFUND_REQUESTED_MESSAGE}
            {data.status === "refunded" &&
              "Mercado Pago ya hizo la devolución de esta compra. Según tu banco o tarjeta, puede tardar unos días en verse en tu resumen."}
            {data.status === "not_eligible" && describeRefundReason(data.reason)}
          </p>
        </div>
      )}
    </article>
  );
}
