// lib/sse.ts
// Pure SSE helpers for the chat stream (no React), so the parsing rules are unit
// tested on their own (lib/sse.test.ts). The protocol mirrors the backend:
// meta → token* → sources → images → done, or error.

import type {
  Tone, Source, EntityImage, MetaEvent, TokenEvent, SourcesEvent, ImagesEvent, ErrorEvent,
} from "./types";

export interface ParsedEvent {
  event: string;
  data: string;
}

export interface Handlers {
  appendText: (t: string) => void;
  setMeta: (tone: Tone) => void;
  setSources: (s: Source[]) => void;
  setImages: (i: EntityImage[]) => void;
  setError: (m: string) => void;
  markDone: () => void;
}

/** Parse one SSE frame (the text between blank lines). Null if it has no data. */
export function parseFrame(frame: string): ParsedEvent | null {
  let event = "message";
  const dataLines: string[] = [];
  for (const line of frame.split("\n")) {
    if (line.startsWith("event:")) event = line.slice(6).trim();
    else if (line.startsWith("data:")) dataLines.push(line.slice(5).trim());
  }
  if (dataLines.length === 0) return null;
  return { event, data: dataLines.join("\n") };
}

/**
 * Split a receive buffer into complete frames plus the unfinished remainder.
 * A network chunk may carry a partial event or several events, so only text
 * before a blank-line delimiter ("\n\n") is complete.
 */
export function splitFrames(buffer: string): { frames: string[]; rest: string } {
  const frames: string[] = [];
  let rest = buffer;
  let idx: number;
  while ((idx = rest.indexOf("\n\n")) !== -1) {
    frames.push(rest.slice(0, idx));
    rest = rest.slice(idx + 2);
  }
  return { frames, rest };
}

/** Dispatch one parsed event to the handlers. Malformed JSON is ignored. */
export function handleEvent({ event, data }: ParsedEvent, h: Handlers): void {
  let payload: unknown;
  try {
    payload = JSON.parse(data);
  } catch {
    return;
  }
  switch (event) {
    case "meta":
      h.setMeta((payload as MetaEvent).tone);
      break;
    case "token":
      h.appendText((payload as TokenEvent).text);
      break;
    case "sources":
      h.setSources((payload as SourcesEvent).sources);
      break;
    case "images":
      h.setImages((payload as ImagesEvent).images);
      break;
    case "done":
      h.markDone();
      break;
    case "error":
      h.setError((payload as ErrorEvent).message);
      break;
  }
}
