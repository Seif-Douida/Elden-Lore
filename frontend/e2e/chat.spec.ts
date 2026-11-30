import { expect, test, type Page, type Route } from "@playwright/test";
import { MOCK_API } from "../playwright.config";

// The backend is mocked: an in-memory conversation store answering the same
// routes the app calls (lib/api.ts, lib/useChatStream.ts).

const CORS = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Methods": "GET,POST,PATCH,DELETE,OPTIONS",
  "Access-Control-Allow-Headers": "Content-Type",
};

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
                           convTone = "scholar") {
  const conv = { ...CONV, tone: convTone };
  const conversations: (typeof CONV)[] = [];
  const messages: Message[] = [];
  const chatRequests: { question: string; tone: string | null }[] = [];
  const msg = (role: string, content: string, sources: unknown = null): Message =>
    ({ id: `m${messages.length}`, role, content, sources, images: [], tone: "scholar",
       created_at: NOW });

  await page.route(`${MOCK_API}/**`, async (route: Route) => {
    const req = route.request();
    const path = new URL(req.url()).pathname;
    const json = (body: unknown) => route.fulfill({ status: 200, headers: CORS, json: body });

    if (req.method() === "OPTIONS") return route.fulfill({ status: 204, headers: CORS });
    if (path === "/conversations" && req.method() === "GET") return json(conversations);
    if (path === "/conversations" && req.method() === "POST") {
      conversations.splice(0, conversations.length, conv);
      return json(conv);
    }
    if (path === "/conversations/c1/chat") {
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
  return chatRequests;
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
  const requests = await mockBackend(page, DONE, "An answer.", "cryptic");
  await openChat(page);
  await expect(page.getByRole("button", { name: "cryptic" })).toBeVisible();
  await send(page, "Who is Marika?");
  await expect(page.getByText("An answer.")).toBeVisible();
  expect(requests).toEqual([{ question: "Who is Marika?", tone: "cryptic" }]);
});

test("toggling the voice changes the tone of the next question", async ({ page }) => {
  const requests = await mockBackend(page, DONE, "An answer.", "scholar");
  await openChat(page);
  await page.getByRole("button", { name: "cryptic" }).click();
  await send(page, "Who is Marika?");
  await expect(page.getByText("An answer.")).toBeVisible();
  expect(requests).toEqual([{ question: "Who is Marika?", tone: "cryptic" }]);
});
