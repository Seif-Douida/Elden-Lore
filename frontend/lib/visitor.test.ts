import { afterEach, describe, expect, it, vi } from "vitest";

// The backend accepts only canonical lowercase UUID v4 (backend/api/auth.py).
const V4 = /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/;
const KEY = "eldenpath.visitorId";

function memoryStorage(initial: Record<string, string> = {}) {
  const data = new Map(Object.entries(initial));
  return {
    getItem: (k: string) => data.get(k) ?? null,
    setItem: (k: string, v: string) => void data.set(k, v),
    removeItem: (k: string) => void data.delete(k),
    data,
  };
}

const throwingStorage = {
  getItem: () => { throw new Error("SecurityError: storage blocked"); },
  setItem: () => { throw new Error("SecurityError: storage blocked"); },
};

// Fresh module per test: the id is cached in module state after first use.
async function load() {
  vi.resetModules();
  return import("./visitor");
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("getVisitorId", () => {
  it("creates a v4 id and persists it", async () => {
    const storage = memoryStorage();
    vi.stubGlobal("localStorage", storage);
    const { getVisitorId } = await load();
    const id = getVisitorId();
    expect(id).toMatch(V4);
    expect(storage.data.get(KEY)).toBe(id);
    expect(getVisitorId()).toBe(id);
  });

  it("reuses a stored valid id across page loads", async () => {
    const stored = "0b5e6f1e-8f3a-4c7e-9a1d-2f4b6c8d0e1f";
    vi.stubGlobal("localStorage", memoryStorage({ [KEY]: stored }));
    const { getVisitorId } = await load();
    expect(getVisitorId()).toBe(stored);
  });

  it("replaces an invalid stored id", async () => {
    const storage = memoryStorage({ [KEY]: "00000000-0000-0000-0000-000000000001" });
    vi.stubGlobal("localStorage", storage);
    const { getVisitorId } = await load();
    const id = getVisitorId();
    expect(id).toMatch(V4);
    expect(storage.data.get(KEY)).toBe(id);
  });

  it("keeps one id in memory when storage is blocked", async () => {
    vi.stubGlobal("localStorage", throwingStorage);
    const { getVisitorId } = await load();
    const id = getVisitorId();
    expect(id).toMatch(V4);
    expect(getVisitorId()).toBe(id);
  });

  it("makes v4 ids without crypto.randomUUID (non-secure context, e.g. LAN http)", async () => {
    const real = globalThis.crypto;
    vi.stubGlobal("crypto", { getRandomValues: (a: Uint8Array) => real.getRandomValues(a) });
    const { newVisitorId } = await load();
    const ids = Array.from({ length: 200 }, () => newVisitorId());
    for (const id of ids) expect(id).toMatch(V4);
    expect(new Set(ids).size).toBe(200);
  });

  it("is sent as the X-Visitor-Id header", async () => {
    vi.stubGlobal("localStorage", memoryStorage());
    const { getVisitorId, visitorHeaders } = await load();
    expect(visitorHeaders()).toEqual({ "X-Visitor-Id": getVisitorId() });
  });
});
