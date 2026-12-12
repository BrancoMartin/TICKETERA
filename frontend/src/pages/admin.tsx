import { useCallback, useEffect, useRef, useState, type FormEvent } from "react";
import Link from "next/link";
import CancelEventPanel from "@/components/CancelEventPanel";
import Layout from "@/components/Layout";
import { Loading } from "@/components/States";
import {
  ApiError,
  adminLogin,
  adminLogout,
  cancelEvent,
  changeSalesStatus,
  createAdminEvent,
  getAdminEvent,
  hasAdminSession,
  listAdminEvents,
  setEventPublished,
  type AdminEvent,
  type AdminEventInput,
  type RefundSummary,
  type SalesAction,
} from "@/services/api";
import { SALES_LABEL, formatDate, formatMoney } from "@/lib/format";

type Session = "checking" | "anonymous" | "authenticated";

// Mirrors backend event_admin rules: publication requires these fields and unpublishing
// is only possible while sales are not active.
const UNPUBLISHABLE = new Set(["draft", "closed", "cancelled"]);

const SALES_BUTTONS: { action: Exclude<SalesAction, "cancel">; label: string; from: string[] }[] = [
  { action: "open", label: "Abrir venta", from: ["draft", "scheduled"] },
  { action: "resume", label: "Reanudar venta", from: ["paused"] },
  { action: "pause", label: "Pausar venta", from: ["on_sale"] },
  { action: "close", label: "Cerrar venta", from: ["on_sale", "paused"] },
];

const OCCURRENCE_LABEL: Record<string, string> = {
  suspended: "Suspendido",
  postponed: "Postergado",
};

const REFUND_SUMMARY_FIELDS: { key: keyof RefundSummary; label: string }[] = [
  { key: "pending", label: "En cola" },
  { key: "submitted", label: "Enviadas a Mercado Pago" },
  { key: "completed", label: "Completadas" },
  { key: "failed", label: "Fallidas" },
];

/** Only cancelled, suspended or postponed events can have refunds; the list may omit the summary. */
function needsRefundSummary(event: AdminEvent): boolean {
  return event.refund_summary === undefined && (event.sales_status === "cancelled" || event.occurrence_status !== "scheduled");
}

function visibleRefundSummary(event: AdminEvent): RefundSummary | null {
  const summary = event.refund_summary;
  if (!summary) return null;
  const total = summary.pending + summary.submitted + summary.completed + summary.failed;
  return total > 0 || event.sales_status === "cancelled" ? summary : null;
}

function slugify(value: string): string {
  return value
    .normalize("NFD")
    .replace(/[̀-ͯ]/g, "")
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "")
    .slice(0, 80);
}

export default function AdminPage() {
  const [session, setSession] = useState<Session>("checking");
  const [events, setEvents] = useState<AdminEvent[]>([]);
  const [loadingEvents, setLoadingEvents] = useState(false);
  const [busySlug, setBusySlug] = useState<string | null>(null);
  const [cancelSlug, setCancelSlug] = useState<string | null>(null);
  const [notice, setNotice] = useState<{ tone: "success" | "error"; text: string; focus?: boolean } | null>(null);
  const noticeRef = useRef<HTMLDivElement>(null);

  // After an action that removes the focused control (cancelling), move focus to the result.
  useEffect(() => {
    if (notice?.focus) noticeRef.current?.focus();
  }, [notice]);

  const handleError = useCallback((error: unknown) => {
    if (error instanceof ApiError && error.status === 401) {
      setSession("anonymous");
      return;
    }
    setNotice({ tone: "error", text: error instanceof Error ? error.message : "Ocurrió un error." });
  }, []);

  const loadEvents = useCallback(async () => {
    setLoadingEvents(true);
    try {
      const data = await listAdminEvents();
      setEvents(data.items);
      // The detail endpoint carries refund_summary; fetch it only where refunds can exist.
      const details = await Promise.all(
        data.items.filter(needsRefundSummary).map((item) => getAdminEvent(item.slug).catch(() => null)),
      );
      const bySlug = new Map(details.filter((item): item is AdminEvent => item !== null).map((item) => [item.slug, item]));
      if (bySlug.size > 0) {
        setEvents((current) =>
          current.map((item) => {
            const detail = bySlug.get(item.slug);
            return detail && detail.version >= item.version ? detail : item;
          }),
        );
      }
    } catch (error) {
      handleError(error);
    } finally {
      setLoadingEvents(false);
    }
  }, [handleError]);

  useEffect(() => {
    hasAdminSession()
      .then((ok) => setSession(ok ? "authenticated" : "anonymous"))
      .catch(() => setSession("anonymous"));
  }, []);

  useEffect(() => {
    if (session === "authenticated") loadEvents();
  }, [session, loadEvents]);

  const runAction = async (event: AdminEvent, task: () => Promise<AdminEvent>, success: string) => {
    setBusySlug(event.slug);
    setNotice(null);
    try {
      const updated = await task();
      setEvents((current) => current.map((item) => (item.slug === event.slug ? updated : item)));
      setNotice({ tone: "success", text: success });
    } catch (error) {
      handleError(error);
      if (error instanceof ApiError && error.code === "VERSION_CONFLICT") loadEvents();
    } finally {
      setBusySlug(null);
    }
  };

  /** Resolves to an error message for the panel, or null once the event is cancelled. */
  const confirmCancel = async (event: AdminEvent, reason: string): Promise<string | null> => {
    setBusySlug(event.slug);
    setNotice(null);
    try {
      const cancelled = await cancelEvent(event, reason);
      // The refunds are queued in the same transaction: read them back for the summary.
      const updated = await getAdminEvent(event.slug).catch(() => cancelled);
      setEvents((current) => current.map((item) => (item.slug === event.slug ? updated : item)));
      setCancelSlug(null);
      setNotice({
        tone: "success",
        text: `"${event.name}" quedó cancelado. Las devoluciones a cada comprador se procesan automáticamente.`,
        focus: true,
      });
      return null;
    } catch (error) {
      if (error instanceof ApiError && error.status === 401) {
        setSession("anonymous");
        return null;
      }
      if (error instanceof ApiError && error.code === "VERSION_CONFLICT") loadEvents();
      return error instanceof Error ? error.message : "No se pudo cancelar el evento.";
    } finally {
      setBusySlug(null);
    }
  };

  const togglePublished = (event: AdminEvent) => {
    const publish = !event.is_published;
    runAction(
      event,
      () => setEventPublished(event, publish, publish ? "Publicado desde el panel" : "Despublicado desde el panel"),
      publish ? `"${event.name}" ya es visible en el sitio.` : `"${event.name}" dejó de estar visible.`,
    );
  };

  const changeSales = (event: AdminEvent, action: Exclude<SalesAction, "cancel">, label: string) => {
    if (action === "close" && !window.confirm(`¿Cerrar definitivamente la venta de "${event.name}"?`)) return;
    runAction(event, () => changeSalesStatus(event, action, `${label} desde el panel`), `${label}: listo.`);
  };

  const logout = async () => {
    await adminLogout().catch(() => undefined);
    setSession("anonymous");
    setEvents([]);
  };

  if (session === "checking") {
    return (
      <Layout title="Administración">
        <div className="container section">
          <Loading label="Verificando sesión..." />
        </div>
      </Layout>
    );
  }

  if (session === "anonymous") {
    return <LoginScreen onSuccess={() => setSession("authenticated")} />;
  }

  return (
    <Layout title="Administración">
      <div className="container section">
        <div className="section__header">
          <div>
            <span className="eyebrow">Panel de organizadores</span>
            <h1 className="section__title">Eventos</h1>
          </div>
          <button type="button" className="btn btn--ghost" onClick={logout}>
            Cerrar sesión
          </button>
        </div>

        {notice && (
          <div ref={noticeRef} className={`alert alert--${notice.tone}`} role="status" tabIndex={-1}>
            {notice.text}
          </div>
        )}

        <div className="admin-grid">
          <section className="card">
            <h2 className="card__title">Tus eventos</h2>
            {loadingEvents && events.length === 0 ? (
              <Loading label="Cargando eventos..." />
            ) : events.length === 0 ? (
              <p className="muted">Todavía no creaste eventos. Usá el formulario para crear el primero.</p>
            ) : (
              <ul className="admin-list">
                {events.map((event) => {
                  const busy = busySlug === event.slug;
                  const canUnpublish = UNPUBLISHABLE.has(event.sales_status);
                  const canCancel = event.sales_status !== "cancelled";
                  const cancelPanelId = `cancel-event-${event.id}`;
                  const cancelOpen = cancelSlug === event.slug && canCancel;
                  const refundSummary = visibleRefundSummary(event);
                  return (
                    <li key={event.id} className="admin-item">
                      <div className="admin-item__head">
                        <div>
                          <h3 className="admin-item__title">{event.name}</h3>
                          <p className="muted small">
                            /{event.slug} · {formatDate(event.event_date, "short")} · {formatMoney(event.price, event.currency)}
                          </p>
                        </div>
                        <div className="admin-item__badges">
                          <span className={`badge badge--${event.is_published ? "info" : "muted"}`}>
                            {event.is_published ? "Publicado" : "No publicado"}
                          </span>
                          <span className={`badge badge--${event.sales_status === "on_sale" ? "success" : "muted"}`}>
                            {SALES_LABEL[event.sales_status]}
                          </span>
                          {OCCURRENCE_LABEL[event.occurrence_status] && (
                            <span className="badge badge--warning">{OCCURRENCE_LABEL[event.occurrence_status]}</span>
                          )}
                        </div>
                      </div>

                      <div className="admin-item__stats">
                        <span>Vendidas: <strong>{event.sold_quantity}</strong></span>
                        <span>Reservadas: <strong>{event.reserved_quantity}</strong></span>
                        <span>Disponibles: <strong>{event.available ?? "—"}</strong> / {event.capacity ?? "—"}</span>
                      </div>

                      {refundSummary && (
                        <div className="admin-item__refunds">
                          <h4 className="admin-item__refunds-title">Devoluciones</h4>
                          <dl className="admin-item__refund-list">
                            {REFUND_SUMMARY_FIELDS.map(({ key, label }) => (
                              <div
                                key={key}
                                className={`admin-item__refund${key === "failed" && refundSummary.failed > 0 ? " admin-item__refund--alert" : ""}`}
                              >
                                <dt className="admin-item__refund-label">{label}</dt>
                                <dd className="admin-item__refund-value">{refundSummary[key]}</dd>
                              </div>
                            ))}
                          </dl>
                          {refundSummary.failed > 0 && (
                            <p className="admin-item__refunds-note">
                              Cada devolución fallida abrió una revisión y se envió un aviso por email.
                            </p>
                          )}
                        </div>
                      )}

                      <div className="admin-item__actions">
                        {(!event.is_published || canUnpublish) && (
                          <button type="button" className="btn btn--sm btn--primary" disabled={busy} onClick={() => togglePublished(event)}>
                            {event.is_published ? "Despublicar" : "Publicar"}
                          </button>
                        )}
                        {event.is_published &&
                          SALES_BUTTONS.filter((b) => b.from.includes(event.sales_status)).map((b) => (
                            <button
                              key={b.action}
                              type="button"
                              className={`btn btn--sm ${b.action === "close" ? "btn--danger" : "btn--ghost"}`}
                              disabled={busy}
                              onClick={() => changeSales(event, b.action, b.label)}
                            >
                              {b.label}
                            </button>
                          ))}
                        {event.is_published && (
                          <Link href={`/eventos/${event.slug}`} className="btn btn--sm btn--link" target="_blank">
                            Ver página ↗
                          </Link>
                        )}
                        {canCancel && (
                          <button
                            id={`${cancelPanelId}-trigger`}
                            type="button"
                            className="btn btn--sm btn--danger admin-item__cancel"
                            disabled={busy}
                            aria-expanded={cancelOpen}
                            aria-controls={cancelOpen ? cancelPanelId : undefined}
                            onClick={() => setCancelSlug(cancelOpen ? null : event.slug)}
                          >
                            Cancelar evento
                          </button>
                        )}
                      </div>
                      {cancelOpen && (
                        <CancelEventPanel
                          id={cancelPanelId}
                          event={event}
                          busy={busy}
                          onConfirm={(reason) => confirmCancel(event, reason)}
                          onClose={() => {
                            setCancelSlug(null);
                            document.getElementById(`${cancelPanelId}-trigger`)?.focus();
                          }}
                        />
                      )}
                      {!event.is_published && (
                        <p className="muted small">Publicá el evento para que aparezca en el sitio y poder abrir la venta.</p>
                      )}
                    </li>
                  );
                })}
              </ul>
            )}
          </section>

          <CreateEventForm
            onCreated={(event) => {
              setEvents((current) => [event, ...current]);
              setNotice({ tone: "success", text: `Evento "${event.name}" creado como borrador.` });
            }}
            onError={handleError}
          />
        </div>
      </div>
    </Layout>
  );
}

function LoginScreen({ onSuccess }: { onSuccess: () => void }) {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    setError("");
    try {
      await adminLogin(username, password);
      onSuccess();
    } catch (err) {
      setError(err instanceof Error ? err.message : "No se pudo iniciar sesión.");
      setSubmitting(false);
    }
  };

  return (
    <Layout title="Ingresar">
      <div className="container section section--narrow">
        <form className="card form login" onSubmit={handleSubmit}>
          <span className="eyebrow">Acceso organizadores</span>
          <h1 className="card__title">Iniciar sesión</h1>
          {error && (
            <div className="alert alert--error" role="alert">
              {error}
            </div>
          )}
          <label className="field">
            <span className="field__label">Usuario</span>
            <input className="input" value={username} onChange={(e) => setUsername(e.target.value)} autoComplete="username" required autoFocus />
          </label>
          <label className="field">
            <span className="field__label">Contraseña</span>
            <input className="input" type="password" value={password} onChange={(e) => setPassword(e.target.value)} autoComplete="current-password" required />
          </label>
          <button type="submit" className="btn btn--primary btn--block" disabled={submitting}>
            {submitting ? "Ingresando..." : "Ingresar"}
          </button>
        </form>
      </div>
    </Layout>
  );
}

const EMPTY_FORM = {
  name: "",
  slug: "",
  short_description: "",
  description: "",
  event_date: "",
  start_time: "",
  venue_name: "",
  venue_address: "",
  city: "",
  capacity: "",
  price: "",
  max_tickets_per_purchase: "5",
  hero_image_url: "",
};

function CreateEventForm({ onCreated, onError }: { onCreated: (event: AdminEvent) => void; onError: (error: unknown) => void }) {
  const [form, setForm] = useState(EMPTY_FORM);
  const [slugEdited, setSlugEdited] = useState(false);
  const [submitting, setSubmitting] = useState(false);

  const set = (field: keyof typeof EMPTY_FORM) => (e: { target: { value: string } }) => {
    const value = e.target.value;
    setForm((current) => ({
      ...current,
      [field]: value,
      ...(field === "name" && !slugEdited ? { slug: slugify(value) } : {}),
    }));
    if (field === "slug") setSlugEdited(true);
  };

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    const optional = (value: string) => value.trim() || undefined;
    const input: AdminEventInput = {
      name: form.name.trim(),
      slug: form.slug.trim(),
      short_description: optional(form.short_description),
      description: optional(form.description),
      event_date: form.event_date,
      start_time: form.start_time,
      venue_name: form.venue_name.trim(),
      venue_address: optional(form.venue_address),
      city: optional(form.city),
      capacity: Number(form.capacity),
      price: Number(form.price).toFixed(2),
      max_tickets_per_purchase: Number(form.max_tickets_per_purchase),
      hero_image_url: optional(form.hero_image_url),
    };
    try {
      const created = await createAdminEvent(input, "Alta de evento desde el panel");
      onCreated(created);
      setForm(EMPTY_FORM);
      setSlugEdited(false);
    } catch (error) {
      onError(error);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <section className="card">
      <h2 className="card__title">Nuevo evento</h2>
      <form className="form" onSubmit={handleSubmit}>
        <label className="field">
          <span className="field__label">Nombre *</span>
          <input className="input" value={form.name} onChange={set("name")} required maxLength={160} placeholder="Festival de Verano" />
        </label>
        <label className="field">
          <span className="field__label">Dirección web *</span>
          <input className="input" value={form.slug} onChange={set("slug")} required maxLength={80} pattern="[a-z0-9]+(-[a-z0-9]+)*" />
          <span className="field__hint">/eventos/{form.slug || "mi-evento"} — minúsculas, números y guiones.</span>
        </label>
        <label className="field">
          <span className="field__label">Bajada</span>
          <input className="input" value={form.short_description} onChange={set("short_description")} maxLength={280} placeholder="Una frase que invite a ir" />
        </label>
        <label className="field">
          <span className="field__label">Descripción</span>
          <textarea className="input" rows={3} value={form.description} onChange={set("description")} />
        </label>
        <div className="form__row">
          <label className="field">
            <span className="field__label">Fecha *</span>
            <input className="input" type="date" value={form.event_date} onChange={set("event_date")} required />
          </label>
          <label className="field">
            <span className="field__label">Hora *</span>
            <input className="input" type="time" value={form.start_time} onChange={set("start_time")} required />
          </label>
        </div>
        <label className="field">
          <span className="field__label">Lugar *</span>
          <input className="input" value={form.venue_name} onChange={set("venue_name")} required maxLength={255} placeholder="Teatro Principal" />
        </label>
        <div className="form__row">
          <label className="field">
            <span className="field__label">Dirección</span>
            <input className="input" value={form.venue_address} onChange={set("venue_address")} maxLength={255} />
          </label>
          <label className="field">
            <span className="field__label">Ciudad</span>
            <input className="input" value={form.city} onChange={set("city")} maxLength={120} />
          </label>
        </div>
        <div className="form__row form__row--3">
          <label className="field">
            <span className="field__label">Capacidad *</span>
            <input className="input" type="number" min={1} value={form.capacity} onChange={set("capacity")} required />
          </label>
          <label className="field">
            <span className="field__label">Precio ARS *</span>
            <input className="input" type="number" min={0.01} step="0.01" value={form.price} onChange={set("price")} required />
          </label>
          <label className="field">
            <span className="field__label">Máx. por compra</span>
            <input className="input" type="number" min={1} max={20} value={form.max_tickets_per_purchase} onChange={set("max_tickets_per_purchase")} required />
          </label>
        </div>
        <label className="field">
          <span className="field__label">Imagen (URL)</span>
          <input className="input" type="url" value={form.hero_image_url} onChange={set("hero_image_url")} placeholder="https://..." />
        </label>
        <button type="submit" className="btn btn--primary btn--block" disabled={submitting}>
          {submitting ? "Creando..." : "Crear evento"}
        </button>
      </form>
    </section>
  );
}
