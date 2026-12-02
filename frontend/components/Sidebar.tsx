// components/Sidebar.tsx
"use client";

import { useState } from "react";
import type { Conversation } from "@/lib/types";
import { MenuIcon } from "./Header";

// One element, two layouts, chosen by CSS (no JS media query, so no hydration mismatch):
// phones (< md): a panel sliding over a dimmed chat, open while `mobileOpen`;
// md+: an in-flow column, 270 px wide while `desktopOpen`, collapsed to 0 otherwise.
// A closed sidebar is `invisible`, so its buttons leave the tab order too.
export function Sidebar({
  mobileOpen,
  desktopOpen,
  conversations,
  activeId,
  onSelect,
  onNew,
  onClose,
  onDelete,
}: {
  mobileOpen: boolean;
  desktopOpen: boolean;
  conversations: Conversation[];
  activeId: string | null;
  onSelect: (id: string) => void;
  onNew: () => void;
  onClose: () => void;
  onDelete: (id: string) => void;
}) {
  // The row whose × was pressed: it asks before deleting (Escape or Keep cancels).
  const [confirmingId, setConfirmingId] = useState<string | null>(null);

  return (
    <>
      {/* Phones: the dimmed chat behind the open panel; tapping it closes the panel. */}
      <button
        aria-label="Close sidebar"
        tabIndex={-1}
        onClick={onClose}
        className={`fixed inset-0 z-30 bg-black/60 transition-[opacity,visibility] duration-200 md:hidden ${
          mobileOpen ? "visible opacity-100" : "invisible opacity-0"
        }`}
      />
      <aside
        className={`fixed inset-y-0 left-0 z-40 w-[270px] shrink-0 overflow-hidden border-r border-gold-dim/33 bg-ash
                    transition-[transform,width,visibility] duration-200 ease-out
                    md:static md:z-auto md:translate-x-0
                    ${mobileOpen ? "visible translate-x-0" : "invisible -translate-x-full"}
                    ${desktopOpen ? "md:visible md:w-[270px]" : "md:invisible md:w-0 md:border-r-0"}`}
      >
        {/* Fixed width inside, so the content doesn't reflow while the column animates. */}
        <div className="flex h-full w-[270px] flex-col pt-[max(22px,env(safe-area-inset-top))] pb-[env(safe-area-inset-bottom)]">
          <div className="flex items-center justify-between px-[22px] pb-5">
            <h1 className="m-0 font-display text-[22px] font-bold tracking-[0.18em] whitespace-nowrap text-gold">
              ELDEN PATH
            </h1>
            <button onClick={onClose} aria-label="Hide sidebar" className="rounded-md p-1 text-gold-dim transition-colors hover:text-gold">
              <MenuIcon />
            </button>
          </div>

          <button
            onClick={onNew}
            className="mx-[18px] mb-[22px] rounded-card border border-gold-dim px-3.5 py-[11px] font-display text-xs tracking-[0.1em] whitespace-nowrap text-parchment transition-colors hover:border-gold hover:bg-gold/8 hover:text-gold"
          >
            + NEW CHAT
          </button>

          <div className="px-[22px] pb-2 font-display text-[11px] tracking-[0.16em] text-gold-dim uppercase">
            Chats
          </div>

          <nav className="flex-1 overflow-y-auto overscroll-contain pb-3">
            {conversations.map((c) =>
              c.id === confirmingId ? (
                <div
                  key={c.id}
                  onKeyDown={(e) => e.key === "Escape" && setConfirmingId(null)}
                  className="mx-3 my-0.5 flex items-center gap-1.5 rounded-card bg-ember/10 py-1 pr-1.5 pl-3.5"
                >
                  <span className="min-w-0 flex-1 truncate text-sm text-parchment">Delete this chat?</span>
                  <button
                    onClick={() => {
                      setConfirmingId(null);
                      onDelete(c.id);
                    }}
                    className="rounded-lg px-2.5 py-1.5 font-display text-[11px] tracking-[0.08em] text-ember transition-colors hover:bg-ember/15"
                  >
                    Delete
                  </button>
                  <button
                    // Focus lands on the safe choice, so Enter or Escape keeps the chat.
                    autoFocus
                    onClick={() => setConfirmingId(null)}
                    className="rounded-lg px-2.5 py-1.5 font-display text-[11px] tracking-[0.08em] text-parchment transition-colors hover:bg-gold/10"
                  >
                    Keep
                  </button>
                </div>
              ) : (
                <div
                  key={c.id}
                  className={`group mx-3 my-0.5 flex items-center gap-2 rounded-card transition-colors ${
                    c.id === activeId ? "bg-gold/8 text-gold" : "text-parchment hover:bg-gold/5"
                  }`}
                >
                  <button
                    onClick={() => onSelect(c.id)}
                    className="min-w-0 flex-1 truncate rounded-card py-[9px] pl-3.5 text-left text-[15px]"
                  >
                    {c.title}
                  </button>
                  <button
                    onClick={() => setConfirmingId(c.id)}
                    aria-label="Delete chat"
                    className="rounded-card px-3 py-[9px] text-base leading-none text-gold-dim opacity-60 transition hover:text-ember hover:opacity-100 group-hover:opacity-100"
                  >
                    ×
                  </button>
                </div>
              ),
            )}
          </nav>
        </div>
      </aside>
    </>
  );
}
