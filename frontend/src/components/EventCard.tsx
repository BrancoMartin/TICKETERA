import Link from "next/link";
import type { EventSummary } from "@/services/api";
import { availabilityBadge, dateParts, formatMoney, formatTime, formatVenue } from "@/lib/format";
import { eventPresentation } from "@/lib/eventPresentation";
import { CANCELLED_REFUND_MESSAGE } from "@/lib/eventStatus";
import { ArrowRightIcon, ClockIcon, PinIcon, PeaceIcon } from "@/components/Icons";

export default function EventCard({ event }: { event: EventSummary }) {
  const badge = availabilityBadge(event);
  const parts = dateParts(event.event_date);
  const presentation = eventPresentation(event);
  const description = presentation.shortDescription ?? event.short_description;

  return (
    <Link
      href={`/eventos/${event.slug}`}
      className={`event-card${presentation.isFestival ? " event-card--festival" : ""}`}
    >
      <div
        className="event-card__media"
        style={event.hero_image_url ? { backgroundImage: `url("${event.hero_image_url}")` } : undefined}
      >
        {!event.hero_image_url && (
          <span
            className={`event-card__emblem${presentation.isFestival ? "" : " event-card__emblem--letter"}`}
            aria-hidden="true"
          >
            {presentation.isFestival ? <PeaceIcon size={58} /> : presentation.name.charAt(0)}
          </span>
        )}
        {parts && (
          <span className="date-chip">
            <span className="date-chip__day">{parts.day}</span>
            <span className="date-chip__month">{parts.month}</span>
          </span>
        )}
        <span className={`badge badge--${badge.tone}`}>{badge.label}</span>
      </div>
      <div className="event-card__body">
        <h3 className="event-card__title">{presentation.name}</h3>
        {description && <p className="event-card__text">{description}</p>}
        {event.sales_status === "cancelled" && (
          <p className="event-card__notice">{CANCELLED_REFUND_MESSAGE}</p>
        )}
        <ul className="meta-list">
          <li>
            <PinIcon className="meta-list__icon" />
            {formatVenue(event.venue)}
          </li>
          <li>
            <ClockIcon className="meta-list__icon" />
            {formatTime(event.start_time)}
          </li>
        </ul>
        <div className="event-card__footer">
          <span className="price">{formatMoney(event.price, event.currency)}</span>
          <span className="event-card__cta">
            Ver evento <ArrowRightIcon />
          </span>
        </div>
      </div>
    </Link>
  );
}
