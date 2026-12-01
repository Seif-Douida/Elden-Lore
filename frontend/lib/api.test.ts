import { describe, expect, it } from "vitest";
import { errorMessage } from "./api";

// Refusals (rate limit, budget, kill switch) carry a visitor-facing message in
// {"error": {"code", "message"}} (backend/api/errors.py); the UI shows it as is.
describe("errorMessage", () => {
  it("reads the server's error.message", async () => {
    const res = new Response(
      JSON.stringify({ error: { code: "rate_limited", message: "Too many questions at once. Try again in 42 seconds.", retry_after: 42 } }),
      { status: 429, headers: { "Content-Type": "application/json" } },
    );
    expect(await errorMessage(res)).toBe("Too many questions at once. Try again in 42 seconds.");
  });

  it("falls back to the status when the body isn't our JSON", async () => {
    expect(await errorMessage(new Response("<html>bad gateway</html>", { status: 502 })))
      .toBe("Request failed (502)");
    expect(await errorMessage(new Response(JSON.stringify({ detail: "x" }), { status: 404 })))
      .toBe("Request failed (404)");
  });
});
