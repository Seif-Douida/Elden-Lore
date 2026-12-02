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

const DONE = sse([["meta", { tone: "scholar", used_retrieval: true, entity_fallback: false }],
                  ["token", { text: "An answer." }], ["done", { stats: {} }]]);

type Message = { id: string; role: string; content: string; sources: unknown; images: unknown;
                 tone: string | null; created_at: string };

type MockOptions = {
  chatBody?: string; // the SSE body of every chat request
  reply?: string | null; // the saved answer (null: the server saved none)
  tone?: string; // the conversation's stored tone
  refuse?: { chat?: Refusal; create?: Refusal };
  stored?: boolean; // c1 exists before the page loads
  images?: unknown[]; // the saved answer's images
};

async function mockBackend(page: Page, opts: MockOptions = {}) {
  const { chatBody = DONE, reply: assistantReply = "An answer.", tone = "scholar",
          refuse = {}, stored = false, images = [] } = opts;
  const conv = { ...CONV, tone };
  const conversations: (typeof CONV)[] = stored ? [conv] : [];
  const messages: Message[] = [];
  const chatRequests: { question: string; tone: string | null }[] = [];
  const createBodies: unknown[] = [];
  const deletes: string[] = []; // ids of DELETE requests
  const visitorIds: string[] = []; // X-Visitor-Id of every non-preflight request
  const msg = (role: string, content: string, sources: unknown = null): Message =>
    ({ id: `m${messages.length}`, role, content, sources,
       images: role === "assistant" ? images : [], tone: "scholar", created_at: NOW });

  await page.route(`${MOCK_API}/**`, async (route: Route) => {
    const req = route.request();
    const path = new URL(req.url()).pathname;
    const json = (body: unknown) => route.fulfill({ status: 200, headers: CORS, json: body });

    const refusal = (r: Refusal) =>
      route.fulfill({ status: r.status, headers: CORS, json: { error: r.error } });

    if (req.method() === "OPTIONS") return route.fulfill({ status: 204, headers: CORS });
    // Pictures: /img/<w>x<h>.svg is an image of that size; any other /img/ path is a 404.
    const size = path.match(/^\/img\/(\d+)x(\d+)\.svg$/);
    if (size) {
      return route.fulfill({
        status: 200,
        contentType: "image/svg+xml",
        body: `<svg xmlns="http://www.w3.org/2000/svg" width="${size[1]}" height="${size[2]}">` +
              `<rect width="100%" height="100%" fill="#7a6330"/></svg>`,
      });
    }
    if (path.startsWith("/img/")) return route.fulfill({ status: 404 });
    visitorIds.push(req.headers()["x-visitor-id"] ?? "missing");
    if (path === "/conversations" && req.method() === "GET") return json(conversations);
    if (path === "/conversations" && req.method() === "POST") {
      const body = JSON.parse(req.postData() ?? "{}");
      createBodies.push(body);
      if (refuse.create) return refusal(refuse.create);
      conv.tone = body.tone ?? conv.tone; // stored as sent, like the server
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
    if (path === "/conversations/c1" && req.method() === "DELETE") {
      deletes.push("c1");
      conversations.splice(0, conversations.length);
      return json({ deleted: true });
    }
    if (path === "/conversations/c1") return json({ ...conv, messages });
    return route.fulfill({ status: 404, headers: CORS, json: { error: { message: "nope" } } });
  });
  return { chatRequests, createBodies, deletes, visitorIds };
}

const INPUT = "What would you like to know";

async function send(page: Page, question: string) {
  const input = page.getByPlaceholder(INPUT);
  await input.fill(question);
  await input.press("Enter");
}

// The first screen already has the input: the first question creates the chat.
async function ask(page: Page, question: string) {
  await page.goto("/");
  await send(page, question);
}

// Opens the stored conversation c1 from the sidebar (open by default on desktop).
async function openStored(page: Page) {
  await page.goto("/");
  await page.getByRole("button", { name: "New conversation" }).click();
}

test("a streamed answer renders with its source card", async ({ page }) => {
  const answer = "Moonveil is found in the Gael Tunnel.";
  await mockBackend(page, { chatBody: sse([
    ["meta", { tone: "scholar", used_retrieval: true, entity_fallback: false }],
    ["token", { text: "Moonveil is found " }],
    ["token", { text: "in the Gael Tunnel." }],
    ["sources", { sources: [SOURCE] }],
    ["images", { images: [] }],
    ["done", { stats: {} }],
  ]), reply: answer });

  await ask(page, "Where is Moonveil?");

  await expect(page.getByText(answer)).toBeVisible();
  await expect(page.getByRole("link", { name: /Moonveil · Where to Find/ })).toBeVisible();
  await expect(page.getByText("Where is Moonveil?")).toBeVisible();
});

test("a server error event stays visible next to the question", async ({ page }) => {
  await mockBackend(page, {
    chatBody: sse([["error", { message: "Something went wrong. Please try again." }]]),
    reply: null,
  });

  await ask(page, "Where is Moonveil?");

  const error = page.getByText("Something went wrong. Please try again.");
  await expect(error).toBeVisible();
  await page.waitForTimeout(1500); // the reveal loop must not wipe it on its next frames
  await expect(error).toBeVisible();
  await expect(page.getByText("Where is Moonveil?")).toBeVisible();
  // The input is usable again for a retry.
  await expect(page.getByRole("button", { name: "Send" })).toBeEnabled();
});

test("the voice follows a stored chat's tone", async ({ page }) => {
  const { chatRequests: requests } = await mockBackend(page, { tone: "cryptic", stored: true });
  await openStored(page);
  await expect(page.getByRole("button", { name: "cryptic" })).toHaveAttribute("aria-pressed", "true");
  await send(page, "Who is Marika?");
  await expect(page.getByText("An answer.")).toBeVisible();
  expect(requests).toEqual([{ question: "Who is Marika?", tone: "cryptic" }]);
});

test("toggling the voice changes the tone of the next question", async ({ page }) => {
  const { chatRequests: requests } = await mockBackend(page, { stored: true });
  await openStored(page);
  await page.getByRole("button", { name: "cryptic" }).click();
  await send(page, "Who is Marika?");
  await expect(page.getByText("An answer.")).toBeVisible();
  expect(requests).toEqual([{ question: "Who is Marika?", tone: "cryptic" }]);
});

// ── first screen ──────────────────────────────────────────────────────────────

test("tapping an example asks it, once", async ({ page }) => {
  const { chatRequests: requests } = await mockBackend(page);
  await page.goto("/");
  await page.getByRole("button", { name: "Who is Ranni the Witch?" }).click();
  await expect(page.getByText("An answer.")).toBeVisible();
  // Exactly one request, also under React's dev double mount.
  expect(requests).toEqual([{ question: "Who is Ranni the Witch?", tone: "scholar" }]);
});

test("the voice chosen on the first screen is used for the new chat", async ({ page }) => {
  const { chatRequests: requests, createBodies } = await mockBackend(page);
  await page.goto("/");
  await page.getByRole("button", { name: "cryptic" }).click();
  await send(page, "Who is Marika?");
  await expect(page.getByText("An answer.")).toBeVisible();
  expect(createBodies).toEqual([{ tone: "cryptic" }]);
  expect(requests).toEqual([{ question: "Who is Marika?", tone: "cryptic" }]);
  await expect(page.getByRole("button", { name: "cryptic" })).toHaveAttribute("aria-pressed", "true");
});

test("new chat opens the first screen without creating a chat", async ({ page }) => {
  const { createBodies } = await mockBackend(page, { stored: true });
  await openStored(page);
  await page.getByRole("button", { name: "NEW CHAT" }).click();
  await expect(page.getByRole("button", { name: "Who is Ranni the Witch?" })).toBeVisible();
  expect(createBodies).toEqual([]);
});

test("deleting a chat asks first", async ({ page }) => {
  const { deletes } = await mockBackend(page, { stored: true });
  await page.goto("/");
  const row = page.getByRole("button", { name: "New conversation" });
  await expect(row).toBeVisible();

  await page.getByRole("button", { name: "Delete chat" }).click();
  await page.getByRole("button", { name: "Keep" }).click();
  await expect(row).toBeVisible();

  await page.getByRole("button", { name: "Delete chat" }).click();
  await page.keyboard.press("Escape");
  await expect(row).toBeVisible();
  expect(deletes).toEqual([]);

  await page.getByRole("button", { name: "Delete chat" }).click();
  await page.getByRole("button", { name: "Delete", exact: true }).click();
  await expect(row).toHaveCount(0);
  expect(deletes).toEqual(["c1"]);
});

test("images sit in 4:3 tiles, a wide banner spans the row, a broken one is hidden", async ({ page }) => {
  const images = [
    { image_url: `${MOCK_API}/img/600x800.svg`, title: "Portrait", url: "#" },
    { image_url: `${MOCK_API}/img/1200x260.svg`, title: "Banner", url: "#" },
    { image_url: `${MOCK_API}/img/400x400.svg`, title: "Square", url: "#" },
    { image_url: `${MOCK_API}/img/missing.png`, title: "Broken Thing", url: "#" },
  ];
  await mockBackend(page, {
    chatBody: sse([["meta", { tone: "scholar", used_retrieval: true, entity_fallback: false }],
                   ["token", { text: "An answer." }], ["images", { images }], ["done", { stats: {} }]]),
    images,
  });
  await ask(page, "Who is Ranni?");

  // Whole picture in a fixed 4:3 tile (no portrait towering over the answer).
  const portrait = page.getByRole("img", { name: "Portrait" });
  await expect(portrait).toBeVisible();
  const p = (await portrait.boundingBox())!;
  expect(p.height / p.width).toBeCloseTo(0.75, 2);

  // A header banner gets the full row at its own shape, not a thin strip in one tile.
  const banner = page.getByRole("img", { name: "Banner" });
  const gallery = page.locator("figure").first().locator("..");
  const width = async () => (await banner.boundingBox())!.width;
  await expect.poll(width).toBeCloseTo((await gallery.boundingBox())!.width, 0);

  // A picture that fails to load leaves no empty frame or orphan caption.
  await expect(page.locator("figure img")).toHaveCount(3);
  await expect(page.getByText("Broken Thing")).toHaveCount(0);
});

// ── visitor identity + refusals (M3a) ─────────────────────────────────────────

test("every API request carries the same visitor id, across reloads", async ({ page }) => {
  const { visitorIds } = await mockBackend(page);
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
  await mockBackend(page, {
    refuse: { chat: { status: 429, error: { code: "rate_limited", message, retry_after: 42 } } },
  });
  await ask(page, "Where is Moonveil?");

  await expect(page.getByText(message)).toBeVisible();
  // Nothing was saved, so no question is left hanging, and a retry is possible.
  await expect(page.getByText("Where is Moonveil?")).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Send" })).toBeEnabled();
});

test("a spent daily budget shows the resting message", async ({ page }) => {
  const message = "The archive is resting for today. Come back tomorrow.";
  await mockBackend(page, {
    refuse: { chat: { status: 503, error: { code: "budget_exhausted", message } } },
  });
  await ask(page, "Where is Moonveil?");
  await expect(page.getByText(message)).toBeVisible();
});

test("a refused new chat shows the server's message and keeps the question", async ({ page }) => {
  const message = "Too many new conversations at once. Try again in 60 seconds.";
  const { chatRequests: requests } = await mockBackend(page, {
    refuse: { create: { status: 429, error: { code: "rate_limited", message, retry_after: 60 } } },
  });
  await ask(page, "Where is Moonveil?");
  await expect(page.getByText(message)).toBeVisible();
  await expect(page.getByPlaceholder(INPUT)).toHaveValue("Where is Moonveil?");
  expect(requests).toEqual([]);
});

// ── phones (390 × 844, an iPhone 14) ──────────────────────────────────────────

// An answer taller than the screen, with a table and an unbroken URL.
const LONG = [
  "Ranni's questline, step by step.",
  "",
  "| Step | Where | Reward | Notes |",
  "| --- | --- | --- | --- |",
  "| 1 | Ranni's Rise, Three Sisters | Spirit Calling Bell | Talk to her after Renna |",
  "| 2 | Nokron, Eternal City | Fingerslayer Blade | Needs Starscourge Radahn defeated |",
  "",
  "Full walkthrough: https://eldenring.wiki.fextralife.com/Ranni+the+Witch#Questline_Walkthrough",
  "",
  ...Array.from({ length: 20 }, (_, i) => `- Step note ${i + 1}: keep going.`),
  "",
  "The end.",
].join("\n");

test.describe("on a phone", () => {
  test.use({ viewport: { width: 390, height: 844 } });

  test("the sidebar starts closed and opens as a panel", async ({ page }) => {
    await mockBackend(page);
    await page.goto("/");
    const newChat = page.getByRole("button", { name: "NEW CHAT" });
    await expect(newChat).toBeHidden();

    await page.getByRole("button", { name: "Show sidebar" }).click();
    await expect(newChat).toBeInViewport();
    // The dimmed chat beside the panel closes it (the panel covers the left part).
    await page.getByRole("button", { name: "Close sidebar" }).click({ position: { x: 370, y: 400 } });
    await expect(newChat).toBeHidden();
  });

  test("picking a chat closes the panel", async ({ page }) => {
    await mockBackend(page, { stored: true });
    await page.goto("/");
    await page.getByRole("button", { name: "Show sidebar" }).click();
    await page.getByRole("button", { name: "New conversation" }).click();

    await expect(page.getByRole("button", { name: "NEW CHAT" })).toBeHidden();
    await expect(page.getByPlaceholder(INPUT)).toBeInViewport();
  });

  test("a long answer keeps the input on screen and nothing scrolls sideways", async ({ page }) => {
    await mockBackend(page, {
      chatBody: sse([["meta", { tone: "scholar", used_retrieval: true, entity_fallback: false }],
                     ["token", { text: LONG }], ["done", { stats: {} }]]),
      reply: LONG,
    });
    await page.goto("/");
    await expect(page.getByPlaceholder(INPUT)).toBeInViewport({ ratio: 1 });
    await send(page, "Who is Ranni?");
    // The typewriter reveals ~3 characters a frame: this answer takes about 5 s.
    await expect(page.getByText("The end.")).toBeVisible({ timeout: 15_000 });

    await expect(page.getByPlaceholder(INPUT)).toBeInViewport({ ratio: 1 });
    const messages = page.getByTestId("messages");
    expect(await messages.evaluate((el) => el.scrollWidth - el.clientWidth)).toBe(0);
  });
});
