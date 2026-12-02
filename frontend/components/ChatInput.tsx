// components/ChatInput.tsx
"use client";

import { useState, KeyboardEvent } from "react";

function ArrowIcon() {
  return (
    <svg width="20" height="20" viewBox="0 0 24 24" fill="none">
      <path d="M12 19 L12 5 M6 11 L12 5 L18 11" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}

export function ChatInput({
  onSend,
  disabled,
}: {
  // Return false (or a promise of false) to keep the text, e.g. when the server refused.
  onSend: (text: string) => void | boolean | Promise<boolean>;
  disabled?: boolean;
}) {
  const [value, setValue] = useState("");

  const submit = async () => {
    const t = value.trim();
    if (!t || disabled) return;
    if ((await onSend(t)) !== false) setValue("");
  };

  const onKey = (e: KeyboardEvent<HTMLInputElement>) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      submit();
    }
  };

  // The bar keeps clear of the iPhone home indicator (viewport-fit=cover in layout.tsx).
  // 16 px text: iOS zooms into inputs with smaller text.
  return (
    <div className="relative z-[2] border-t border-gold-dim/22 bg-abyss pt-3 pb-[max(0.75rem,env(safe-area-inset-bottom))] md:py-5">
      <div className="mx-auto flex max-w-[720px] gap-2.5 px-4 md:gap-3 md:px-8">
        <input
          value={value}
          onChange={(e) => setValue(e.target.value)}
          onKeyDown={onKey}
          placeholder="What would you like to know"
          enterKeyHint="send"
          className="min-w-0 flex-1 rounded-card border border-gold-dim/44 bg-ash px-[18px] py-[13px] font-body text-base text-parchment outline-none transition-colors placeholder:text-parchment-dim/70 focus:border-gold-dim"
        />
        <button
          onClick={submit}
          disabled={disabled}
          aria-label="Send"
          className="flex w-[50px] shrink-0 items-center justify-center rounded-card bg-gold text-abyss transition-colors hover:bg-gold-bright disabled:opacity-50 disabled:hover:bg-gold"
        >
          <ArrowIcon />
        </button>
      </div>
    </div>
  );
}
