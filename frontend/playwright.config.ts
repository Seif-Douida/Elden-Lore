import { defineConfig, devices } from "@playwright/test";

// E2E smoke tests against the real Next.js app with a MOCKED backend: every call
// to MOCK_API is answered by page.route() in the specs, so no API/LLM/Qdrant runs.
// CI tests the production build (`next build` with NEXT_PUBLIC_API_URL=MOCK_API,
// then `next start`); locally the dev server is used.
export const MOCK_API = "http://localhost:3999";
const PORT = 3101; // not 3001, so it doesn't collide with a running dev server

export default defineConfig({
  testDir: "./e2e",
  fullyParallel: true,
  forbidOnly: !!process.env.CI,
  retries: process.env.CI ? 1 : 0,
  reporter: process.env.CI ? [["github"], ["html", { open: "never" }]] : "list",
  use: {
    baseURL: `http://localhost:${PORT}`,
    trace: "retain-on-failure",
  },
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"] } }],
  webServer: {
    command: process.env.CI ? `npm run start -- -p ${PORT}` : `npm run dev -- -p ${PORT}`,
    url: `http://localhost:${PORT}`,
    reuseExistingServer: !process.env.CI,
    timeout: 120_000,
    env: { NEXT_PUBLIC_API_URL: MOCK_API },
  },
});
