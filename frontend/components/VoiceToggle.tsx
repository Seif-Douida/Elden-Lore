// components/VoiceToggle.tsx
"use client";

import type { Tone } from "@/lib/types";

export function VoiceToggle({
  tone,
  onChange,
}: {
  tone: Tone;
  onChange: (t: Tone) => void;
}) {
  return (
    <div className="flex items-center gap-2.5">
      {/* Phones drop the label to fit the top bar. */}
      <span className="hidden font-display text-[10px] tracking-[0.16em] text-gold-dim md:inline">
        VOICE
      </span>
      <div className="flex overflow-hidden rounded-card border border-gold-dim">
        {(["scholar", "cryptic"] as Tone[]).map((t) => (
          <button
            key={t}
            onClick={() => onChange(t)}
            aria-pressed={tone === t}
            // The box clips its children: the focus ring is drawn inside, dark on the gold one.
            className={`px-3 py-1.5 font-display text-[11px] tracking-[0.08em] capitalize focus-visible:-outline-offset-2 md:px-4 ${
              tone === t
                ? "bg-gold text-abyss focus-visible:outline-abyss"
                : "text-parchment transition-colors hover:bg-gold/10 hover:text-gold"
            }`}
          >
            {t}
          </button>
        ))}
      </div>
    </div>
  );
}
