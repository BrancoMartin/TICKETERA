import { vi } from "vitest";

/** One canned answer for the next matching request. */
export interface MockRoute {
  method?: string;
  /** Matched against the request path (after the API base), e.g. "/payments/start". */
  path: string | RegExp;
  status?: number;
  body?: unknown;
}

export interface RecordedRequest {
  method: string;
  path: string;
  headers: Record<string, string>;
  body: unknown;
}

function pathOf(url: string): string {
  const parsed = new URL(url, "http://localhost");
  const path = parsed.pathname.replace(/^\/v1/, "");
  return `${path}${parsed.search}`;
}

function matches(route: MockRoute, method: string, path: string): boolean {
  if (route.method && route.method.toUpperCase() !== method) return false;
  const bare = path.split("?")[0];
  return typeof route.path === "string" ? route.path === bare || route.path === path : route.path.test(path);
}

/**
 * Replaces `fetch` with canned responses (no network, no real credentials).
 * Routes are consumed in order; a route without match answers 500 so a missing
 * mock fails loudly instead of hanging.
 */
export function mockApi(routes: MockRoute[]) {
  const queue = [...routes];
  const requests: RecordedRequest[] = [];
  const fetchMock = vi.fn(async (input: RequestInfo | URL, init: RequestInit = {}) => {
    const method = (init.method ?? "GET").toUpperCase();
    const path = pathOf(String(input));
    const headers = Object.fromEntries(new Headers(init.headers).entries());
    let body: unknown = init.body;
    if (typeof body === "string") {
      try {
        body = JSON.parse(body);
      } catch {
        // keep the raw string
      }
    }
    requests.push({ method, path, headers, body });
    const index = queue.findIndex((route) => matches(route, method, path));
    if (index === -1) {
      return new Response(JSON.stringify({ code: "INTERNAL_ERROR", message: `No mock for ${method} ${path}` }), {
        status: 500,
        headers: { "Content-Type": "application/json" },
      });
    }
    const [route] = queue.splice(index, 1);
    const status = route.status ?? 200;
    if (status === 204) return new Response(null, { status });
    return new Response(JSON.stringify(route.body ?? {}), { status, headers: { "Content-Type": "application/json" } });
  });
  vi.stubGlobal("fetch", fetchMock);
  return {
    requests,
    fetchMock,
    /** Adds more canned answers after the initial set. */
    push: (...more: MockRoute[]) => queue.push(...more),
  };
}
