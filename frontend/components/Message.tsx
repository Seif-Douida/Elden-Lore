// components/Message.tsx
"use client";

import { useState } from "react";
import ReactMarkdown, { type Components } from "react-markdown";
import remarkGfm from "remark-gfm";
import type { Message as Msg, Source, EntityImage } from "@/lib/types";

function RuneGlyph() {
  return (
    <svg width="20" height="20" viewBox="0 0 24 24" fill="none" aria-hidden className="shrink-0">
      <path
        d="M12 2 L12 22 M12 8 L7 4 M12 8 L17 4 M12 14 L6 11 M12 14 L18 11"
        stroke="var(--color-gold)" strokeWidth="1.2" strokeLinecap="round" opacity="0.9"
      />
      <circle cx="12" cy="12" r="1.6" fill="var(--color-gold)" />
    </svg>
  );
}

function SourceCards({ sources }: { sources: Source[] }) {
  if (!sources?.length) return null;
  const seen = new Set<string>();
  const unique = sources.filter((s) => (seen.has(s.url) ? false : (seen.add(s.url), true)));
  return (
    <div className="mt-[18px] flex flex-wrap gap-2">
      {unique.map((s) => (
        <a
          key={s.url}
          href={s.url}
          target="_blank"
          rel="noopener noreferrer"
          className="rounded-card border border-gold-dim/44 bg-ash/80 px-3 py-1.5 text-[13px] text-parchment-dim transition-colors hover:border-gold-dim hover:text-parchment"
        >
          <span className="text-gold">{s.title}</span>
          {s.section && <span className="opacity-50"> · {s.section}</span>}
        </a>
      ))}
    </div>
  );
}

// Wider than this (width / height) is a wiki header banner: it gets the full row.
const BANNER_RATIO = 2.5;

function ImageTile({ image, onBroken }: { image: EntityImage; onBroken: () => void }) {
  const [bannerRatio, setBannerRatio] = useState<number | null>(null);

  const measure = (img: HTMLImageElement) => {
    if (!img.complete) return; // still loading: onLoad / onError will call back
    if (img.naturalWidth === 0) return onBroken();
    const ratio = img.naturalWidth / img.naturalHeight;
    if (ratio >= BANNER_RATIO) setBannerRatio(ratio);
  };

  return (
    <figure className={`m-0 ${bannerRatio ? "col-span-full" : ""}`}>
      {/* eslint-disable-next-line @next/next/no-img-element */}
      <img
        // An image that failed before React listened never fires onError: check on attach.
        ref={(img) => {
          if (img) measure(img);
        }}
        src={image.image_url}
        alt={image.title}
        onLoad={(e) => measure(e.currentTarget)}
        onError={onBroken}
        // A banner keeps its own shape; everything else sits whole in a 4:3 tile.
        style={bannerRatio ? { aspectRatio: String(bannerRatio) } : undefined}
        className={`block w-full rounded-card border border-gold-dim/44 bg-ash object-contain ${
          bannerRatio ? "" : "aspect-[4/3]"
        }`}
      />
      <figcaption className="mt-1.5 text-center font-display text-[11px] tracking-[0.08em] text-gold-dim">
        {image.title}
      </figcaption>
    </figure>
  );
}

function ImageGallery({ images }: { images: EntityImage[] }) {
  // Drop entries with no usable image URL (some wiki pages have null/empty).
  const valid = (images ?? []).filter((im) => im.image_url && im.image_url.trim().length > 0);
  // Images that fail to load are hidden, caption included.
  const [broken, setBroken] = useState<Set<string>>(new Set());
  const shown = valid.filter((im) => !broken.has(im.image_url));
  if (!shown.length) return null;

  const markBroken = (url: string) =>
    setBroken((prev) => (prev.has(url) ? prev : new Set(prev).add(url)));

  // Dense packing: tiles after a full-row banner fill the cells left beside earlier tiles.
  return (
    <div className="mb-[18px] grid grid-flow-row-dense grid-cols-2 gap-3 md:grid-cols-3">
      {shown.map((im) => (
        <ImageTile key={im.image_url} image={im} onBroken={() => markBroken(im.image_url)} />
      ))}
    </div>
  );
}

export function UserMessage({ content }: { content: string }) {
  return (
    <div className="my-7 flex justify-end">
      <div className="max-w-[85%] rounded-card border border-gold-dim/33 bg-ash-hi px-[18px] py-3 text-[17px] [overflow-wrap:anywhere] md:max-w-[75%]">
        {content}
      </div>
    </div>
  );
}

// Wide tables scroll inside their own box (globals.css .answer .table-wrap) instead of
// widening the chat on phones.
const MARKDOWN: Components = {
  // GFM puts column alignment on the cells, so the table itself needs only its children.
  table: ({ children }) => (
    <div className="table-wrap">
      <table>{children}</table>
    </div>
  ),
};

export function AssistantMessage({
  content,
  sources,
  images,
  streaming,
}: {
  content: string;
  sources?: Source[] | null;
  images?: EntityImage[] | null;
  streaming?: boolean;
}) {
  return (
    <div className="mb-9">
      <div className="mb-3.5 flex items-center gap-2.5">
        <RuneGlyph />
        <div className="h-px flex-1 bg-linear-to-r/srgb from-gold-dim to-transparent" />
      </div>

      {images && images.length > 0 && <ImageGallery images={images} />}

      <div className="answer text-[17.5px]">
        <ReactMarkdown remarkPlugins={[remarkGfm]} components={MARKDOWN}>
          {content}
        </ReactMarkdown>
        {streaming && <span className="cursor-pulse" />}
      </div>

      {sources && sources.length > 0 && <SourceCards sources={sources} />}
    </div>
  );
}

export function MessageItem({ message }: { message: Msg }) {
  if (message.role === "user") return <UserMessage content={message.content} />;
  return (
    <AssistantMessage
      content={message.content}
      sources={message.sources}
      images={message.images}
    />
  );
}
