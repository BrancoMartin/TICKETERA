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
  is_published: boolean;
  version: number;
  created_at: string | null;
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

export type SalesAction = "open" | "pause" | "resume" | "close";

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
  INTERNAL_ERROR: "Ocurrió un error inesperado. Probá de nuevo.",
};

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

export function changeSalesStatus(event: AdminEvent, action: SalesAction, reason: string): Promise<AdminEvent> {
  return request(
    `/admin/events/${encodeURIComponent(event.slug)}/sales`,
    jsonInit("POST", { action, reason }, { "If-Match": String(event.version) }),
  );
}
