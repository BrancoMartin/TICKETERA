import { describe, expect, it } from "vitest";
import { listEvents } from "@/services/api";
import { mockApi } from "./http";

describe("mockApi", () => {
  it("answers the API client with canned data and records the request", async () => {
    const api = mockApi([{ method: "GET", path: "/events", body: { items: [], total: 0 } }]);
    await expect(listEvents()).resolves.toEqual({ items: [], total: 0 });
    expect(api.requests[0]).toMatchObject({ method: "GET", path: "/events?limit=50" });
  });

  it("fails loudly when a request has no mock", async () => {
    mockApi([]);
    await expect(listEvents()).rejects.toMatchObject({ status: 500 });
  });
});
