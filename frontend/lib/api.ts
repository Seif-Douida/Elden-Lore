// lib/api.ts
// Typed client for the conversation CRUD endpoints.

import type { Conversation, ConversationWithMessages, Tone } from "./types";
import { visitorHeaders } from "./visitor";

const API = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:3000";

// The visitor-facing message of a failed response. Refusals (rate limit, daily
// budget, kill switch) arrive as {"error": {"code", "message"}} and are shown
// as is; anything else falls back to the status code.
export async function errorMessage(res: Response): Promise<string> {
  try {
    const body = await res.json();
    const message = body?.error?.message;
    if (typeof message === "string" && message) return message;
  } catch {
    /* not JSON */
  }
  return `Request failed (${res.status})`;
}

async function req<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...visitorHeaders(),
      ...(init?.headers ?? {}),
    },
  });
  if (!res.ok) throw new Error(await errorMessage(res));
  return res.json() as Promise<T>;
}

export const api = {
  listConversations: () => req<Conversation[]>("/conversations"),

  createConversation: (tone: Tone = "scholar") =>
    req<Conversation>("/conversations", {
      method: "POST",
      body: JSON.stringify({ tone }),
    }),

  getConversation: (id: string) =>
    req<ConversationWithMessages>(`/conversations/${id}`),

  renameConversation: (id: string, title?: string, tone?: Tone) =>
    req<Conversation>(`/conversations/${id}`, {
      method: "PATCH",
      body: JSON.stringify({ title, tone }),
    }),

  deleteConversation: (id: string) =>
    req<{ deleted: boolean }>(`/conversations/${id}`, { method: "DELETE" }),
};

export const API_URL = API;