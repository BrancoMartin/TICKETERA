/**
 * Presentation layer for events.
 *
 * Events whose name or slug identify the Festival Wachín render the festival
 * experience. Every other event keeps its own data.
 */

export interface EventPresentation {
  isFestival: boolean;
  name: string;
  shortDescription: string | null;
  eyebrow: string;
  tagline: string;
}

type Presentable = {
  slug: string;
  name: string;
  short_description?: string | null;
};

const FESTIVAL: EventPresentation = {
  isFestival: true,
  name: "Festival Wachín",
  shortDescription: "Paz · Amor · Buena música",
  eyebrow: "Paz · Amor · Buena música",
  tagline: "El festival de tu corazón, bebé",
};

const FESTIVAL_PATTERN = /festival\s*wach/i;

export function eventPresentation(event: Presentable): EventPresentation {
  if (FESTIVAL_PATTERN.test(`${event.slug} ${event.name}`)) {
    return FESTIVAL;
  }
  return {
    isFestival: false,
    name: event.name,
    shortDescription: event.short_description ?? null,
    eyebrow: "",
    tagline: "",
  };
}

export function isFestivalEvent(event: Presentable): boolean {
  return eventPresentation(event).isFestival;
}

export function presentEventName(event: Presentable): string {
  return eventPresentation(event).name;
}
