import { defineConfig } from "vitest/config";

// Unit tests for pure TypeScript (no DOM): the SSE parser in lib/.
// Browser behaviour is covered by the Playwright suite in e2e/.
export default defineConfig({
  test: {
    environment: "node",
    include: ["lib/**/*.test.ts"],
  },
});
