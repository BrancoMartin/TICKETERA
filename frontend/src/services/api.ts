export const API_BASE =
  process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000/v1";

export interface PaymentStartResponse {
  payment_id: string;
  preference_id: string;
  payment_url: string;
  quantity: number;
  total: number;
}

export interface TicketEvent {
  name: string;
  date: string;
  time: string;
  location: string;
  price: number;
}

export interface TicketData {
  id: string;
  status: string;
  buyer_name: string;
  buyer_lastname: string;
  buyer_email: string;
  event: TicketEvent;
  qr_code_url: string;
}

export interface ScannerResult {
  valid: boolean;
  ticket_status?: string | null;
  ticket_id?: string | null;
  message: string;
}

async function parseError(
  response: Response,
  fallback: string,
): Promise<string> {
  try {
    const data = await response.json();
    return data.error || data.detail || fallback;
  } catch {
    return fallback;
  }
}

export async function startPayment(
  buyerName: string,
  buyerLastname: string,
  buyerEmail: string,
  quantity: number,
): Promise<PaymentStartResponse> {
  const idempotencyKey = crypto.randomUUID();

  console.log(
    "DATOS DENTRO DE START PAYMENT: ",
    buyerName,
    buyerLastname,
    buyerEmail,
    quantity,
  );

  const response = await fetch(`${API_BASE}/payments/start`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "Idempotency-Key": idempotencyKey,
    },
    body: JSON.stringify({
      buyer_name: buyerName,
      buyer_lastname: buyerLastname,
      buyer_email: buyerEmail,
      quantity,
    }),
  });

  if (!response.ok) {
    throw new Error(await parseError(response, "Error al iniciar el pago"));
  }

  return response.json();
}

export async function getTicket(accessToken: string): Promise<TicketData> {
  const response = await fetch(`${API_BASE}/tickets/${accessToken}`);

  if (!response.ok) {
    throw new Error(await parseError(response, "Ticket no encontrado"));
  }

  return response.json();
}

export async function validateTicket(
  qrToken: string,
  scannerSecret: string,
): Promise<ScannerResult> {
  const response = await fetch(`${API_BASE}/tickets/${qrToken}/validate`, {
    method: "POST",
    headers: {
      Authorization: `Bearer ${scannerSecret}`,
    },
  });

  if (response.status === 401) {
    throw new Error("Token de scanner inválido");
  }

  if (response.status === 404) {
    return { valid: false, message: "Ticket no encontrado" };
  }

  if (!response.ok) {
    throw new Error(await parseError(response, "Error al validar la entrada"));
  }

  return response.json();
}
