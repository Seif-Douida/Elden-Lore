// lib/useChatStream.ts
// Streams an answer from POST /conversations/{id}/chat over SSE, with a smooth
// typewriter reveal.
//
// Why not EventSource: it only does GET. We need POST with a JSON body, so we
// use fetch + ReadableStream and parse SSE frames ourselves. The parser buffers
// across reads because a single network chunk may contain a partial event or
// several events — splitting only on the blank-line frame delimiter ("\n\n").
//
// Reveal pacing: tokens arrive from Gemini in staggered BURSTS (one network
// chunk often carries ~10 tokens at once). Appending them straight to state
// makes the answer jump forward in big steps. Instead we accumulate received
// text into a "target", and a requestAnimationFrame loop advances a "revealed"
// cursor a few characters per frame — a steady typewriter effect decoupled from
// network batching. The full text is never lost; we only pace its display.

import { useCallback, useEffect, useRef, useState } from "react";
import { API_URL, errorMessage } from "./api";
import { handleEvent, parseFrame, splitFrames } from "./sse";
import { visitorHeaders } from "./visitor";
import type { Tone, Source, EntityImage } from "./types";

export interface StreamState {
  streaming: boolean;
  text: string;        // the revealed (displayed) text
  tone: Tone | null;
  sources: Source[];
  images: EntityImage[];
  error: string | null;
}

const INITIAL: StreamState = {
  streaming: false,
  text: "",
  tone: null,
  sources: [],
  images: [],
  error: null,
};

// Characters revealed per animation frame (~60fps). Higher = faster reveal.
const CHARS_PER_FRAME = 3;

export function useChatStream() {
  const [state, setState] = useState<StreamState>(INITIAL);

  const abortRef = useRef<AbortController | null>(null);
  // Reveal machinery
  const targetRef = useRef("");        // full text received so far
  const revealedRef = useRef(0);       // chars currently shown
  const rafRef = useRef<number | null>(null);
  const streamDoneRef = useRef(false); // network finished?
  const onDoneRef = useRef<(() => void) | null>(null);
  const onErrorRef = useRef<((message: string) => void) | null>(null);
  // Sources/images are received mid-stream but should only appear once the
  // text has finished revealing, so they don't pop in above half-typed text.
  const pendingSourcesRef = useRef<Source[]>([]);
  const pendingImagesRef = useRef<EntityImage[]>([]);

  const stopRaf = useCallback(() => {
    if (rafRef.current != null) {
      cancelAnimationFrame(rafRef.current);
      rafRef.current = null;
    }
  }, []);

  // The loop re-schedules itself through a ref: a callback can't reference its
  // own const binding during declaration (react-hooks/immutability).
  const tickRef = useRef<() => void>(() => {});

  const tick = useCallback(() => {
    const target = targetRef.current;
    if (revealedRef.current < target.length) {
      revealedRef.current = Math.min(target.length, revealedRef.current + CHARS_PER_FRAME);
      const shown = target.slice(0, revealedRef.current);
      setState((s) => ({ ...s, text: shown }));
      rafRef.current = requestAnimationFrame(() => tickRef.current());
    } else if (!streamDoneRef.current) {
      // Caught up but more may arrive — keep polling lightly.
      rafRef.current = requestAnimationFrame(() => tickRef.current());
    } else {
      // Fully revealed AND stream finished → reveal sources/images, then settle.
      stopRaf();
      setState((s) => ({
        ...s,
        streaming: false,
        sources: pendingSourcesRef.current,
        images: pendingImagesRef.current,
      }));
      onDoneRef.current?.();
      onDoneRef.current = null;
    }
  }, [stopRaf]);

  useEffect(() => {
    tickRef.current = tick;
  }, [tick]);

  const reset = useCallback(() => {
    stopRaf();
    targetRef.current = "";
    revealedRef.current = 0;
    streamDoneRef.current = false;
    pendingSourcesRef.current = [];
    pendingImagesRef.current = [];
    setState(INITIAL);
  }, [stopRaf]);

  const send = useCallback(
    async (
      conversationId: string,
      question: string,
      opts?: {
        k?: number;
        tone?: Tone;
        onDone?: () => void;
        // Called instead of onDone when the stream fails; the error stays in state.
        onError?: (message: string) => void;
      }
    ) => {
      abortRef.current?.abort();
      const ac = new AbortController();
      abortRef.current = ac;

      // reset reveal machinery
      stopRaf();
      targetRef.current = "";
      revealedRef.current = 0;
      streamDoneRef.current = false;
      pendingSourcesRef.current = [];
      pendingImagesRef.current = [];
      onDoneRef.current = opts?.onDone ?? null;
      onErrorRef.current = opts?.onError ?? null;
      setState({ ...INITIAL, streaming: true });

      // A failed stream must END the reveal loop: left running, its next frame
      // fires onDone, whose reset() wiped the error one frame after it appeared.
      const fail = (message: string) => {
        streamDoneRef.current = true;
        stopRaf();
        onDoneRef.current = null;
        setState((s) => ({ ...s, streaming: false, error: message }));
        onErrorRef.current?.(message);
        onErrorRef.current = null;
      };

      // start the reveal loop
      rafRef.current = requestAnimationFrame(tick);

      try {
        const res = await fetch(
          `${API_URL}/conversations/${conversationId}/chat`,
          {
            method: "POST",
            headers: { "Content-Type": "application/json", ...visitorHeaders() },
            body: JSON.stringify({ question, k: opts?.k ?? 8, tone: opts?.tone ?? null }),
            signal: ac.signal,
          }
        );

        // Refusals (429 rate limit, 503 budget/kill switch) come back before the
        // stream starts, with a message meant for the visitor.
        if (!res.ok) throw new Error(await errorMessage(res));
        if (!res.body) throw new Error(`Request failed (${res.status})`);

        const reader = res.body.getReader();
        const decoder = new TextDecoder();
        let buffer = "";

        while (true) {
          const { done, value } = await reader.read();
          if (done) break;
          buffer += decoder.decode(value, { stream: true });

          const { frames, rest } = splitFrames(buffer);
          buffer = rest;
          for (const frame of frames) {
            const parsed = parseFrame(frame);
            if (!parsed) continue;
            handleEvent(parsed, {
              appendText: (t) => { targetRef.current += t; },
              setMeta: (tone) => setState((s) => ({ ...s, tone })),
              setSources: (sources) => { pendingSourcesRef.current = sources; },
              setImages: (images) => { pendingImagesRef.current = images; },
              setError: fail,
              markDone: () => { streamDoneRef.current = true; },
            });
          }
        }
        // Network finished. The reveal loop will drain remaining chars, then
        // settle + fire onDone.
        streamDoneRef.current = true;
      } catch (err: unknown) {
        if ((err as Error).name === "AbortError") return;
        fail(err instanceof Error ? err.message : "Stream failed");
      }
    },
    [tick, stopRaf]
  );

  const cancel = useCallback(() => {
    abortRef.current?.abort();
    streamDoneRef.current = true;
    stopRaf();
    setState((s) => ({ ...s, streaming: false }));
  }, [stopRaf]);

  // Cleanup on unmount.
  useEffect(() => () => stopRaf(), [stopRaf]);

  return { ...state, send, cancel, reset };
}