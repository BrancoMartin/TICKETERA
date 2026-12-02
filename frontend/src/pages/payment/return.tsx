import { useEffect, useState } from "react";
import { useRouter } from "next/router";
import Layout from "@/components/Layout";
import { Loading, Message } from "@/components/States";
import { getPaymentStatus, type PaymentStatus, type PublicPaymentStatus } from "@/services/api";
import { formatMoney } from "@/lib/format";

const POLL_INTERVAL_MS = 4000;
const MAX_POLLS = 45; // ~3 minutes
const WAITING: ReadonlySet<PublicPaymentStatus> = new Set<PublicPaymentStatus>(["pending", "processing", "error"]);

const COPY: Record<PublicPaymentStatus, { title: string; message: string; tone: "success" | "warning" | "error" | "neutral" }> = {
  approved: {
    title: "¡Pago aprobado!",
    message: "Te enviamos un email con el enlace a tus entradas y su código QR. Revisá también la carpeta de spam.",
    tone: "success",
  },
  pending: {
    title: "Esperando la confirmación del pago",
    message: "Mercado Pago todavía no confirmó tu pago. Esta página se actualiza sola.",
    tone: "warning",
  },
  processing: {
    title: "Procesando tu pago",
    message: "Mercado Pago está procesando tu pago. Esta página se actualiza sola.",
    tone: "warning",
  },
  error: {
    title: "Estamos verificando tu pago",
    message: "Hubo una demora al confirmar el pago. Lo reintentamos automáticamente.",
    tone: "warning",
  },
  under_review: {
    title: "Estamos verificando tu pago",
    message: "Tu pago quedó en revisión. Te vamos a contactar por email.",
    tone: "warning",
  },
  rejected: {
    title: "El pago fue rechazado",
    message: "No se realizó ningún cobro. Podés intentar de nuevo con otro medio de pago.",
    tone: "error",
  },
  expired: {
    title: "La reserva venció",
    message: "El tiempo para completar el pago terminó y las entradas se liberaron. Podés iniciar una nueva compra.",
    tone: "error",
  },
  refunded: {
    title: "El pago fue devuelto",
    message: "Este pago figura como devuelto o en disputa. Si tenés dudas, escribinos.",
    tone: "neutral",
  },
};

export default function PaymentReturnPage() {
  const router = useRouter();
  const paymentId = typeof router.query.payment_id === "string" ? router.query.payment_id : null;
  const [payment, setPayment] = useState<PaymentStatus | null>(null);
  const [error, setError] = useState("");
  const [timedOut, setTimedOut] = useState(false);

  useEffect(() => {
    if (!paymentId) return;
    let active = true;
    let polls = 0;
    let timer: ReturnType<typeof setTimeout>;

    const poll = async () => {
      try {
        const data = await getPaymentStatus(paymentId);
        if (!active) return;
        setPayment(data);
        polls += 1;
        if (!WAITING.has(data.status)) return;
        if (polls >= MAX_POLLS) {
          setTimedOut(true);
          return;
        }
        timer = setTimeout(poll, POLL_INTERVAL_MS);
      } catch (err) {
        if (active) setError(err instanceof Error ? err.message : "No pudimos consultar el pago.");
      }
    };

    poll();
    return () => {
      active = false;
      clearTimeout(timer);
    };
  }, [paymentId]);

  const missingId = router.isReady && !paymentId;

  return (
    <Layout title="Estado del pago">
      <div className="container section section--narrow">
        {missingId && (
          <Message tone="error" title="Enlace inválido" message="No encontramos el identificador del pago." action={{ href: "/", label: "Volver al inicio" }} />
        )}
        {error && <Message tone="error" title="No pudimos consultar el pago" message={error} action={{ href: "/", label: "Volver al inicio" }} />}
        {!missingId && !error && !payment && <Loading label="Consultando tu pago..." />}
        {!error && payment && (
          <Message
            tone={COPY[payment.status].tone}
            title={COPY[payment.status].title}
            message={
              timedOut
                ? "La confirmación está tardando más de lo habitual. Cuando se acredite te llegará el email con tus entradas."
                : COPY[payment.status].message
            }
            action={{ href: "/", label: "Volver a los eventos" }}
          >
            {WAITING.has(payment.status) && !timedOut && <span className="spinner spinner--sm" aria-hidden="true" />}
            <dl className="receipt">
              <div>
                <dt>Entradas</dt>
                <dd>{payment.quantity}</dd>
              </div>
              <div>
                <dt>Total</dt>
                <dd>{formatMoney(payment.total, payment.currency)}</dd>
              </div>
            </dl>
          </Message>
        )}
      </div>
    </Layout>
  );
}
