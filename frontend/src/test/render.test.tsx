import { describe, expect, it } from "vitest";
import { render, screen } from "@testing-library/react";
import { Message } from "@/components/States";

describe("component rendering", () => {
  it("renders a shared state component with its title and action", () => {
    render(<Message tone="error" title="Algo falló" message="Probá de nuevo." action={{ href: "/", label: "Volver" }} />);
    expect(screen.getByText("Algo falló")).toBeTruthy();
    expect(screen.getByRole("link", { name: "Volver" }).getAttribute("href")).toBe("/");
  });
});
