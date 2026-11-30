import { describe, expect, it, vi } from "vitest";
import { handleEvent, parseFrame, splitFrames, type Handlers } from "./sse";

function handlers(): Handlers {
  return {
    appendText: vi.fn(),
    setMeta: vi.fn(),
    setSources: vi.fn(),
    setImages: vi.fn(),
    setError: vi.fn(),
    markDone: vi.fn(),
  };
}

describe("parseFrame", () => {
  it("reads the event name and data", () => {
    expect(parseFrame('event: token\ndata: {"text":"Hi"}')).toEqual({
      event: "token",
      data: '{"text":"Hi"}',
    });
  });

  it("defaults the event name to 'message'", () => {
    expect(parseFrame("data: {}")).toEqual({ event: "message", data: "{}" });
  });

  it("joins multi-line data with newlines", () => {
    expect(parseFrame("event: x\ndata: a\ndata: b")?.data).toBe("a\nb");
  });

  it("returns null for frames without data (comments, keep-alives)", () => {
    expect(parseFrame(": keep-alive")).toBeNull();
    expect(parseFrame("event: done")).toBeNull();
  });
});

describe("splitFrames", () => {
  it("keeps an unfinished frame in the remainder", () => {
    expect(splitFrames('event: meta\ndata: {}\n\nevent: tok')).toEqual({
      frames: ["event: meta\ndata: {}"],
      rest: "event: tok",
    });
  });

  it("handles several frames in one network chunk", () => {
    const { frames, rest } = splitFrames("data: 1\n\ndata: 2\n\n");
    expect(frames).toEqual(["data: 1", "data: 2"]);
    expect(rest).toBe("");
  });

  it("reassembles an event split across chunks", () => {
    let buffer = "";
    const seen: string[] = [];
    for (const chunk of ['event: token\nda', 'ta: {"text":"Ra', 'dahn"}\n', "\n"]) {
      buffer += chunk;
      const { frames, rest } = splitFrames(buffer);
      buffer = rest;
      seen.push(...frames);
    }
    expect(seen).toEqual(['event: token\ndata: {"text":"Radahn"}']);
  });
});

describe("handleEvent", () => {
  it("routes each protocol event to its handler", () => {
    const h = handlers();
    handleEvent({ event: "meta", data: '{"tone":"cryptic"}' }, h);
    handleEvent({ event: "token", data: '{"text":"Ranni"}' }, h);
    handleEvent({ event: "sources", data: '{"sources":[{"title":"Ranni"}]}' }, h);
    handleEvent({ event: "images", data: '{"images":[]}' }, h);
    handleEvent({ event: "done", data: "{}" }, h);
    expect(h.setMeta).toHaveBeenCalledWith("cryptic");
    expect(h.appendText).toHaveBeenCalledWith("Ranni");
    expect(h.setSources).toHaveBeenCalledWith([{ title: "Ranni" }]);
    expect(h.setImages).toHaveBeenCalledWith([]);
    expect(h.markDone).toHaveBeenCalledOnce();
  });

  it("surfaces the server's error message", () => {
    const h = handlers();
    handleEvent({ event: "error", data: '{"message":"Generation failed."}' }, h);
    expect(h.setError).toHaveBeenCalledWith("Generation failed.");
  });

  it("ignores malformed JSON and unknown events", () => {
    const h = handlers();
    handleEvent({ event: "token", data: "{not json" }, h);
    handleEvent({ event: "mystery", data: "{}" }, h);
    for (const fn of Object.values(h)) expect(fn).not.toHaveBeenCalled();
  });
});
