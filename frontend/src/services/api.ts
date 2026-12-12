/**
 * Typed client for the backend contract (specs/002-multi-evento/contracts/contracts.md).
 *
 * By default requests go to the same origin under `/v1`: in production Caddy routes
 * `/v1/*` to the backend, and in development `next.config.mjs` proxies it. That keeps
 * the admin session cookie first-party and avoids CORS. Set NEXT_PUBLIC_API_URL only
 * when the API must be reached on another origin (it then needs CORS_ORIGINS).
 */
export const API_BASE = (process.env.NEXT_PUBLIC_API_URL ?? "/v1").replace(/\/$/, "");

// --- Types ---------------------------------------------------------------------------

export type SalesStatus = "draft" | "scheduled" | "on_sale" | "paused" | "closed" | "cancelled";

/** Whether the show itself still happens on its date (independent from sales). */
export type OccurrenceStatus = "scheduled" | "suspended" | "postponed";

export interface Venue {
  name: string | null;
  address: string | null;
  city: string | null;
}

export interface EventSummary {
  slug: string;
  name: string;
  short_description: string | null;
  event_date: string | null;
  start_time: string | null;
  timezone: string | null;
  venue: Venue;
  price: string | null;
  currency: string;
  available: number | null;
  sold_out: boolean;
  max_tickets_per_purchase: number | null;
  sales_status: SalesStatus;
  occurrence_status: OccurrenceStatus;
  /** True only while the event is suspended or postponed, not cancelled, and before the access cut-off. */
  refund_requests_open: boolean;
  sale_starts_at: string | null;
  sale_ends_at: string | null;
  hero_image_url: string | null;
}

export interface EventDetail extends EventSummary {
  description: string | null;
  terms_text: string | null;
  theme: Record<string, string> | null;
}

export interface EventList {
  items: EventSummary[];
  total: number;
}

export interface PurchaseInput {
  eventSlug: string;
  buyerName: string;
  buyerLastname: string;
  buyerEmail: string;
  quantity: number;
}

export interface PaymentStartResponse {
  payment_id: string;
  preference_id: string;
  payment_url: string;
  quantity: number;
  unit_price: string;
  subtotal: string;
  total: string;
  currency: string;
  expires_at: string;
}

export type PublicPaymentStatus =
  | "pending"
  | "processing"
  | "approved"
  | "rejected"
  | "expired"
  | "error"
  | "under_review"
  | "refunded";

export interface PaymentStatus {
  payment_id: string;
  status: PublicPaymentStatus;
  quantity: number;
  total: string;
  currency: string;
  created_at: string;
  expires_at: string | null;
  approved_at: string | null;
}

export type TicketStatus = "active" | "used" | "cancelled";

export interface TicketData {
  status: TicketStatus;
  ticket_sequence: number;
  currency: string;
  buyer_name: string;
  buyer_lastname: string;
  buyer_email_masked: string;
  companion_name: string | null;
  event: {
    slug: string;
    name: string;
    event_date: string | null;
    start_time: string | null;
    timezone: string | null;
    venue: Venue;
  };
  qr_code_url: string;
  used_at: string | null;
  created_at: string;
}

export interface ScannerResult {
  valid: boolean;
  ticket_status?: string | null;
  ticket_id?: string | null;
  message: string;
}

export type RefundRequestStatus = "awaiting_confirmation" | "requested" | "refunded" | "not_eligible";

export type RefundNotEligibleReason =
  | "TICKETS_USED"
  | "EVENT_NOT_ELIGIBLE"
  | "PAYMENT_NOT_REFUNDABLE"
  | "ACCESS_ENDED";

/** Purchase behind a refund link. It never carries the buyer's name or email. */
export interface RefundRequestData {
  event: {
    slug: string;
    name: string;
    event_date: string | null;
    start_time: string | null;
    timezone: string | null;
  };
  quantity: number;
  amount: string;
  currency: string;
  status: RefundRequestStatus;
  /** Only present when `status` is `not_eligible`. */
  reason?: RefundNotEligibleReason | null;
}

/** Refund queue counts of an event (admin only). */
export interface RefundSummary {
  pending: number;
  submitted: number;
  completed: number;
  failed: number;
}

export interface AdminEvent {
  id: string;
  slug: string;
  name: string;
  short_description: string | null;
  description: string | null;
  event_date: string | null;
  start_time: string | null;
  timezone: string | null;
  venue_name: string | null;
  venue_address: string | null;
  city: string | null;
  capacity: number | null;
  reserved_quantity: number;
  sold_quantity: number;
  available: number | null;
  price: string | null;
  currency: string;
  max_tickets_per_purchase: number | null;
  sales_status: SalesStatus;
  occurrence_status: OccurrenceStatus;
  is_published: boolean;
  version: number;
  created_at: string | null;
  /** Sent by `GET /admin/events/{slug}`; the list endpoint may omit it. */
  refund_summary?: RefundSummary | null;
}

export interface AdminEventInput {
  slug: string;
  name: string;
  short_description?: string;
  description?: string;
  event_date: string;
  start_time: string;
  venue_name: string;
  venue_address?: string;
  city?: string;
  capacity: number;
  price: string;
  max_tickets_per_purchase?: number;
  hero_image_url?: string;
}

export type SalesAction = "open" | "pause" | "resume" | "close" | "cancel";

// --- Errors --------------------------------------------------------------------------

const ERROR_MESSAGES: Record<string, string> = {
  INVALID_NAME: "Revisá el nombre y el apellido: solo letras y espacios.",
  INVALID_EMAIL: "El email no es válido.",
  INVALID_QUANTITY: "La cantidad de entradas no está permitida.",
  EVENT_NOT_ON_SALE: "La venta de este evento no está abierta.",
  CAPACITY_EXCEEDED: "No quedan suficientes entradas para esa cantidad.",
  SOLD_OUT: "Las entradas están agotadas.",
  PAYMENT_PROVIDER_ERROR: "No pudimos conectar con Mercado Pago. Probá de nuevo en unos minutos.",
  RATE_LIMITED: "Hiciste demasiados intentos. Esperá un momento y volvé a probar.",
  NOT_FOUND: "No encontramos lo que buscabas.",
  INVALID_CREDENTIALS: "Usuario o contraseña incorrectos.",
  UNAUTHORIZED: "Tu sesión expiró. Volvé a iniciar sesión.",
  MISSING_EVENT_DATA: "Faltan datos obligatorios del evento (nombre, lugar, fecha, hora, capacidad y precio).",
  INVALID_EVENT_DATA: "Hay datos del evento inválidos. Revisá el formulario.",
  VERSION_CONFLICT: "El evento cambió mientras lo editabas. Recargá e intentá de nuevo.",
  SALES_STATUS_CONFLICT: "Esa acción no está permitida en el estado actual del evento.",
  CAPACITY_BELOW_COMMITTED: "La capacidad no puede ser menor a las entradas ya vendidas o reservadas.",
  MISSING_REASON: "Escribí el motivo de la acción.",
  INVALID_REASON: "El motivo es obligatorio y puede tener hasta 255 caracteres.",
  REFUNDS_NOT_OPEN:
    "Las devoluciones de este evento no están habilitadas en este momento. Recargá la página para ver el estado actualizado.",
  REFUND_NOT_ELIGIBLE: "Esta compra no se puede devolver.",
  REFUND_LINK_EXPIRED: "El enlace de devolución venció. Pedí uno nuevo desde la página del evento.",
  INTERNAL_ERROR: "Ocurrió un error inesperado. Probá de nuevo.",
};

const NOT_ON_SALE_MESSAGES: Record<string, string> = {
  CANCELLED: "Este evento fue cancelado y ya no vende entradas.",
  SUSPENDED: "El evento está suspendido: la venta de entradas está detenida.",
  POSTPONED: "El evento se postergó: la venta de entradas está detenida por ahora.",
};

const REFUND_REASON_MESSAGES: Record<RefundNotEligibleReason, string> = {
  TICKETS_USED: "Al menos una entrada de esta compra ya se usó para ingresar al evento, así que no se puede devolver.",
  EVENT_NOT_ELIGIBLE:
    "Las devoluciones a pedido solo están disponibles mientras el evento está suspendido o postergado. Si el evento se canceló, te devolvemos el dinero automáticamente.",
  PAYMENT_NOT_REFUNDABLE:
    "Esta compra no se puede devolver desde acá: puede que ya tenga una devolución o un reclamo en curso en Mercado Pago.",
  ACCESS_ENDED: "El horario de ingreso al evento ya terminó, así que ya no se pueden pedir devoluciones.",
};

function ownMessage(messages: Record<string, string>, key: unknown): string | undefined {
  return typeof key === "string" && Object.prototype.hasOwnProperty.call(messages, key) ? messages[key] : undefined;
}

/** Plain explanation of why a purchase cannot be refunded (`details.reason` / `reason`). */
export function describeRefundReason(reason: unknown): string {
  return ownMessage(REFUND_REASON_MESSAGES, reason) ?? ERROR_MESSAGES.REFUND_NOT_ELIGIBLE;
}

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
    readonly code: string,
    readonly details?: Record<string, unknown>,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

function describeError(code: string, details?: Record<string, unknown>): string {
  if (code === "INVALID_EVENT_DATA" && details?.field === "slug" && details?.reason === "SLUG_TAKEN") {
    return "Ya existe un evento con ese slug.";
  }
  if (code === "INVALID_EVENT_DATA" && typeof details?.field === "string") {
    return `El campo "${details.field}" es inválido.`;
  }
  const notOnSale = code === "EVENT_NOT_ON_SALE" ? ownMessage(NOT_ON_SALE_MESSAGES, details?.reason) : undefined;
  if (notOnSale) return notOnSale;
  if (code === "REFUND_NOT_ELIGIBLE") return describeRefundReason(details?.reason);
  return ERROR_MESSAGES[code] ?? "Ocurrió un error. Probá de nuevo.";
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${API_BASE}${path}`, { credentials: "include", ...init });
  } catch {
    throw new ApiError("No pudimos conectar con el servidor. Revisá tu conexión.", 0, "NETWORK_ERROR");
  }

  if (response.status === 204) return undefined as T;

  const body = await response.json().catch(() => null);
  if (!response.ok) {
    const code: string = body?.code ?? "INTERNAL_ERROR";
    throw new ApiError(describeError(code, body?.details), response.status, code, body?.details);
  }
  return body as T;
}

function jsonInit(method: string, payload?: unknown, headers: Record<string, string> = {}): RequestInit {
  return {
    method,
    headers: { "Content-Type": "application/json", ...headers },
    body: payload === undefined ? undefined : JSON.stringify(payload),
  };
}

// --- Public catalog ------------------------------------------------------------------

export function listEvents(): Promise<EventList> {
  return request<EventList>("/events?limit=50");
}

export async function getEvent(slug: string): Promise<EventDetail | null> {
  try {
    return await request<EventDetail>(`/events/${encodeURIComponent(slug)}`);
  } catch (error) {
    if (error instanceof ApiError && error.status === 404) return null;
    throw error;
  }
}

// --- Buyer refunds -------------------------------------------------------------------

/**
 * Asks for refund confirmation links. The answer is the same whether or not the email
 * bought (no disclosure): each eligible purchase gets its own link by email.
 */
export function requestRefundLink(slug: string, email: string): Promise<{ status: "accepted" }> {
  return request(`/events/${encodeURIComponent(slug)}/refund-requests`, jsonInit("POST", { email }));
}

export function getRefundRequest(token: string): Promise<RefundRequestData> {
  return request<RefundRequestData>(`/refund-requests/${encodeURIComponent(token)}`, { cache: "no-store" });
}

/** 202 on the first confirmation, 200 with the current status when repeated. */
export function confirmRefundRequest(token: string): Promise<{ status: RefundRequestStatus }> {
  return request(`/refund-requests/${encodeURIComponent(token)}/confirm`, { method: "POST" });
}

// --- Purchase ------------------------------------------------------------------------

/**
 * One Idempotency-Key per logical purchase attempt (contracts.md §1.4.1): kept in
 * sessionStorage so double clicks and reloads reuse it. No personal data is stored.
 */
function idempotencyStorageKey(slug: string, quantity: number): string {
  return `purchase-attempt:${slug}:${quantity}`;
}

function getIdempotencyKey(slug: string, quantity: number, fresh: boolean): string {
  const storageKey = idempotencyStorageKey(slug, quantity);
  const stored = fresh ? null : window.sessionStorage.getItem(storageKey);
  if (stored) return stored;
  const key = crypto.randomUUID();
  window.sessionStorage.setItem(storageKey, key);
  return key;
}

const RETRY_WITH_NEW_KEY = new Set(["IDEMPOTENCY_CONFLICT", "PAYMENT_EXPIRED"]);

export async function startPurchase(input: PurchaseInput): Promise<PaymentStartResponse> {
  const payload = {
    event_slug: input.eventSlug,
    buyer_name: input.buyerName,
    buyer_lastname: input.buyerLastname,
    buyer_email: input.buyerEmail,
    quantity: input.quantity,
  };
  const send = (fresh: boolean) =>
    request<PaymentStartResponse>(
      "/payments/start",
      jsonInit("POST", payload, {
        "Idempotency-Key": getIdempotencyKey(input.eventSlug, input.quantity, fresh),
      }),
    );

  try {
    return await send(false);
  } catch (error) {
    // The stored attempt belongs to different data or already expired: start a new one.
    if (error instanceof ApiError && RETRY_WITH_NEW_KEY.has(error.code)) return send(true);
    throw error;
  }
}

export function getPaymentStatus(paymentId: string): Promise<PaymentStatus> {
  return request<PaymentStatus>(`/payments/${encodeURIComponent(paymentId)}/status`);
}

// --- Tickets -------------------------------------------------------------------------

export function getTicket(accessToken: string): Promise<TicketData> {
  return request<TicketData>(`/tickets/${encodeURIComponent(accessToken)}`);
}

/** Scanner (post-MVP, D-20): the backend does not serve this route yet. */
export async function validateTicket(qrToken: string, scannerSecret: string): Promise<ScannerResult> {
  const response = await fetch(`${API_BASE}/tickets/${encodeURIComponent(qrToken)}/validate`, {
    method: "POST",
    headers: { Authorization: `Bearer ${scannerSecret}` },
  });
  if (response.status === 401) throw new Error("Token de scanner inválido");
  if (response.status === 404) return { valid: false, message: "Ticket no encontrado" };
  if (!response.ok) throw new Error("Error al validar la entrada");
  return response.json();
}

// --- Administration ------------------------------------------------------------------

export async function hasAdminSession(): Promise<boolean> {
  try {
    await request("/admin/session");
    return true;
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) return false;
    throw error;
  }
}

export function adminLogin(username: string, password: string): Promise<{ actor: string }> {
  return request("/admin/session", jsonInit("POST", { username, password }));
}

export function adminLogout(): Promise<void> {
  return request("/admin/session", { method: "DELETE" });
}

export function listAdminEvents(): Promise<{ items: AdminEvent[]; total: number }> {
  return request("/admin/events?limit=100");
}

/** Single event, including `refund_summary`. */
export function getAdminEvent(slug: string): Promise<AdminEvent> {
  return request(`/admin/events/${encodeURIComponent(slug)}`);
}

export function createAdminEvent(input: AdminEventInput, reason: string): Promise<AdminEvent> {
  return request("/admin/events", jsonInit("POST", { ...input, reason }));
}

export function setEventPublished(event: AdminEvent, publish: boolean, reason: string): Promise<AdminEvent> {
  const action = publish ? "publish" : "unpublish";
  return request(
    `/admin/events/${encodeURIComponent(event.slug)}/${action}`,
    jsonInit("POST", { reason }, { "If-Match": String(event.version) }),
  );
}

export function changeSalesStatus(
  event: AdminEvent,
  action: Exclude<SalesAction, "cancel">,
  reason: string,
): Promise<AdminEvent> {
  return request(
    `/admin/events/${encodeURIComponent(event.slug)}/sales`,
    jsonInit("POST", { action, reason }, { "If-Match": String(event.version) }),
  );
}

/**
 * Cancels the event for good. The backend queues a full refund for every buyer in the
 * same transaction, so callers must have collected an explicit confirmation first.
 */
export function cancelEvent(event: AdminEvent, reason: string): Promise<AdminEvent> {
  const action: SalesAction = "cancel";
  return request(
    `/admin/events/${encodeURIComponent(event.slug)}/sales`,
    jsonInit("POST", { action, reason, confirm: true }, { "If-Match": String(event.version) }),
  );
}
