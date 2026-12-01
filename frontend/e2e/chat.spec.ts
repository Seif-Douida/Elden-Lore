import { expect, test, type Page, type Route } from "@playwright/test";
import { MOCK_API } from "../playwright.config";

// The backend is mocked: an in-memory conversation store answering the same
// routes the app calls (lib/api.ts, lib/useChatStream.ts).

const CORS = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Methods": "GET,POST,PATCH,DELETE,OPTIONS",
  "Access-Control-Allow-Headers": "Content-Type, X-Visitor-Id",
};

const V4 = /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/;

// A refusal as the backend sends it (backend/api/errors.py), before any write.
type Refusal = { status: number; error: { code: string; message: string; retry_after?: number } };

const NOW = "2026-11-30T12:00:00Z";
const CONV = { id: "c1", title: "New conversation", tone: "scholar", created_at: NOW, updated_at: NOW };
const SOURCE = {
  title: "Moonveil",
  url: "https://eldenring.wiki.fextralife.com/Moonveil",
  section: "Where to Find",
  image_url: null,
  category: "item",
};

function sse(events: [string, unknown][]): string {
  return events.map(([e, d]) => `event: ${e}\ndata: ${JSON.stringify(d)}\n\n`).join("");
}

type Message = { id: string; role: string; content: string; sources: unknown; images: unknown;
                 tone: string | null; created_at: string };

async function mockBackend(page: Page, chatBody: string, assistantReply: string | null,
                           convTone = "scholar",
                           refuse: { chat?: Refusal; create?: Refusal } = {}) {
  const conv = { ...CONV, tone: convTone };
  const conversations: (typeof CONV)[] = [];
  const messages: Message[] = [];
  const chatRequests: { question: string; tone: string | null }[] = [];
  const visitorIds: string[] = []; // X-Visitor-Id of every non-preflight request
  const msg = (role: string, content: string, sources: unknown = null): Message =>
    ({ id: `m${messages.length}`, role, content, sources, images: [], tone: "scholar",
       created_at: NOW });

  await page.route(`${MOCK_API}/**`, async (route: Route) => {
    const req = route.request();
    const path = new URL(req.url()).pathname;
    const json = (body: unknown) => route.fulfill({ status: 200, headers: CORS, json: body });

    const refusal = (r: Refusal) =>
      route.fulfill({ status: r.status, headers: CORS, json: { error: r.error } });

    if (req.method() === "OPTIONS") return route.fulfill({ status: 204, headers: CORS });
    visitorIds.push(req.headers()["x-visitor-id"] ?? "missing");
    if (path === "/conversations" && req.method() === "GET") return json(conversations);
    if (path === "/conversations" && req.method() === "POST") {
      if (refuse.create) return refusal(refuse.create);
      conversations.splice(0, conversations.length, conv);
      return json(conv);
    }
    if (path === "/conversations/c1/chat") {
      if (refuse.chat) return refusal(refuse.chat); // refused before anything is saved
      const body = JSON.parse(req.postData() ?? "{}");
      chatRequests.push({ question: body.question, tone: body.tone });
      // Like the server: the question is persisted first, the answer only on success.
      messages.push(msg("user", body.question));
      if (assistantReply !== null) messages.push(msg("assistant", assistantReply, [SOURCE]));
      return route.fulfill({
        status: 200,
        headers: { ...CORS, "Content-Type": "text/event-stream" },
        body: chatBody,
      });
    }
    if (path === "/conversations/c1") return json({ ...conv, messages });
    return route.fulfill({ status: 404, headers: CORS, json: { error: { message: "nope" } } });
  });
  return { chatRequests, visitorIds };
}

async function openChat(page: Page) {
  await page.goto("/");
  await page.getByRole("button", { name: "BEGIN A CHAT" }).click();
  await expect(page.getByPlaceholder("What would you like to know")).toBeVisible();
}

async function send(page: Page, question: string) {
  const input = page.getByPlaceholder("What would you like to know");
  await input.fill(question);
  await input.press("Enter");
}

async function ask(page: Page, question: string) {
  await openChat(page);
  await send(page, question);
}

const DONE = sse([["meta", { tone: "scholar", used_retrieval: true, entity_fallback: false }],
                  ["token", { text: "An answer." }], ["done", { stats: {} }]]);

test("a streamed answer renders with its source card", async ({ page }) => {
  const answer = "Moonveil is found in the Gael Tunnel.";
  await mockBackend(page, sse([
    ["meta", { tone: "scholar", used_retrieval: true, entity_fallback: false }],
    ["token", { text: "Moonveil is found " }],
    ["token", { text: "in the Gael Tunnel." }],
    ["sources", { sources: [SOURCE] }],
    ["images", { images: [] }],
    ["done", { stats: {} }],
  ]), answer);

  await ask(page, "Where is Moonveil?");

  await expect(page.getByText(answer)).toBeVisible();
  await expect(page.getByRole("link", { name: /Moonveil · Where to Find/ })).toBeVisible();
  await expect(page.getByText("Where is Moonveil?")).toBeVisible();
});

test("a server error event stays visible next to the question", async ({ page }) => {
  await mockBackend(page, sse([["error", { message: "Something went wrong. Please try again." }]]),
                    null);

  await ask(page, "Where is Moonveil?");

  const error = page.getByText("Something went wrong. Please try again.");
  await expect(error).toBeVisible();
  await page.waitForTimeout(1500); // the reveal loop must not wipe it on its next frames
  await expect(error).toBeVisible();
  await expect(page.getByText("Where is Moonveil?")).toBeVisible();
  // The input is usable again for a retry.
  await expect(page.getByRole("button", { name: "Send" })).toBeEnabled();
});

test("the voice follows the conversation's stored tone", async ({ page }) => {
  const { chatRequests: requests } = await mockBackend(page, DONE, "An answer.", "cryptic");
  await openChat(page);
  await expect(page.getByRole("button", { name: "cryptic" })).toBeVisible();
  await send(page, "Who is Marika?");
  await expect(page.getByText("An answer.")).toBeVisible();
  expect(requests).toEqual([{ question: "Who is Marika?", tone: "cryptic" }]);
});

test("toggling the voice changes the tone of the next question", async ({ page }) => {
  const { chatRequests: requests } = await mockBackend(page, DONE, "An answer.", "scholar");
  await openChat(page);
  await page.getByRole("button", { name: "cryptic" }).click();
  await send(page, "Who is Marika?");
  await expect(page.getByText("An answer.")).toBeVisible();
  expect(requests).toEqual([{ question: "Who is Marika?", tone: "cryptic" }]);
});

// ── visitor identity + refusals (M3a) ─────────────────────────────────────────

test("every API request carries the same visitor id, across reloads", async ({ page }) => {
  const { visitorIds } = await mockBackend(page, DONE, "An answer.");
  await ask(page, "Who is Marika?");
  await expect(page.getByText("An answer.")).toBeVisible();
  const beforeReload = visitorIds.length;
  await page.reload();
  await expect.poll(() => visitorIds.length).toBeGreaterThan(beforeReload);

  expect(beforeReload).toBeGreaterThanOrEqual(3); // list, create, chat (+ refetches)
  expect(visitorIds[0]).toMatch(V4);
  expect(new Set(visitorIds)).toEqual(new Set([visitorIds[0]]));
});

test("a rate-limited question shows the server's message", async ({ page }) => {
  const message = "Too many questions at once. Try again in 42 seconds.";
  await mockBackend(page, "", null, "scholar", {
    chat: { status: 429, error: { code: "rate_limited", message, retry_after: 42 } },
  });
  await ask(page, "Where is Moonveil?");

  await expect(page.getByText(message)).toBeVisible();
  // Nothing was saved, so no question is left hanging, and a retry is possible.
  await expect(page.getByText("Where is Moonveil?")).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Send" })).toBeEnabled();
});

test("a spent daily budget shows the resting message", async ({ page }) => {
  const message = "The archive is resting for today. Come back tomorrow.";
  await mockBackend(page, "", null, "scholar", {
    chat: { status: 503, error: { code: "budget_exhausted", message } },
  });
  await ask(page, "Where is Moonveil?");
  await expect(page.getByText(message)).toBeVisible();
});

test("a refused new chat shows the server's message", async ({ page }) => {
  const message = "Too many new conversations at once. Try again in 60 seconds.";
  await mockBackend(page, DONE, "An answer.", "scholar", {
    create: { status: 429, error: { code: "rate_limited", message, retry_after: 60 } },
  });
  await page.goto("/");
  await page.getByRole("button", { name: "BEGIN A CHAT" }).click();
  await expect(page.getByText(message)).toBeVisible();
});
