// lib/visitor.ts
// Anonymous per-browser identity (no sign-in). A random UUID v4 is created once,
// kept in localStorage, and sent as X-Visitor-Id on every API call; the backend
// shows each visitor only their own conversations (backend/api/auth.py).
//
// It's a bearer secret for this visitor's chats only. Clearing site data starts
// a fresh, empty history. If storage is blocked (private mode, strict settings),
// the id lives in memory for this page session.

const KEY = "eldenpath.visitorId";
// Canonical lowercase v4: the only form the backend accepts.
const V4 = /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/;

let cached: string | null = null;

export function newVisitorId(): string {
  if (typeof crypto.randomUUID === "function") return crypto.randomUUID();
  // randomUUID needs a secure context (https/localhost); e.g. LAN http lacks it.
  const b = crypto.getRandomValues(new Uint8Array(16));
  b[6] = (b[6] & 0x0f) | 0x40; // version 4
  b[8] = (b[8] & 0x3f) | 0x80; // RFC 4122 variant
  const h = Array.from(b, (x) => x.toString(16).padStart(2, "0")).join("");
  return `${h.slice(0, 8)}-${h.slice(8, 12)}-${h.slice(12, 16)}-${h.slice(16, 20)}-${h.slice(20)}`;
}

export function getVisitorId(): string {
  if (cached) return cached;
  let id: string | null = null;
  try {
    const stored = localStorage.getItem(KEY);
    if (stored && V4.test(stored)) id = stored;
  } catch {
    /* storage blocked: fall through to a session-only id */
  }
  if (!id) {
    id = newVisitorId();
    try {
      localStorage.setItem(KEY, id);
    } catch {
      /* keep it in memory only */
    }
  }
  cached = id;
  return id;
}

export function visitorHeaders(): Record<string, string> {
  return { "X-Visitor-Id": getVisitorId() };
}
