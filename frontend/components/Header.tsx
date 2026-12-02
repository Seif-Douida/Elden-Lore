// components/Header.tsx
"use client";

import type { Tone } from "@/lib/types";
import { VoiceToggle } from "./VoiceToggle";

export function MenuIcon({ className }: { className?: string }) {
  return (
    <svg width="20" height="20" viewBox="0 0 24 24" fill="none" aria-hidden className={className}>
      <path d="M4 6 H20 M4 12 H20 M4 18 H20" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" />
    </svg>
  );
}

// Phones: a solid top bar (menu, title, voice). Desktop (md+): no bar, the menu button
// and the voice toggle float over the chat's top corners, as before.
export function Header({
  showMenu,
  onMenu,
  tone,
  onTone,
}: {
  showMenu: boolean; // desktop: only while the sidebar is collapsed (phones: always)
  onMenu: () => void;
  tone: Tone;
  onTone: (t: Tone) => void;
}) {
  return (
    <header
      className="relative z-20 flex items-center gap-3 border-b border-gold-dim/25 bg-abyss px-4 pt-[max(0.625rem,env(safe-area-inset-top))] pb-2.5
                 md:pointer-events-none md:absolute md:inset-x-0 md:top-0 md:border-0 md:bg-transparent md:pt-[18px] md:pr-[26px] md:pl-[22px]"
    >
      <button
        onClick={onMenu}
        aria-label="Show sidebar"
        className={`pointer-events-auto flex rounded-lg border border-gold-dim/55 bg-ash p-[7px] text-gold transition-colors hover:border-gold-dim hover:bg-ash-hi ${showMenu ? "" : "md:hidden"}`}
      >
        <MenuIcon />
      </button>
      <span className="min-w-0 truncate font-display text-base font-bold tracking-[0.14em] text-gold md:hidden">
        ELDEN PATH
      </span>
      <div className="pointer-events-auto ml-auto">
        <VoiceToggle tone={tone} onChange={onTone} />
      </div>
    </header>
  );
}
