// components/FirstScreen.tsx
"use client";

import { ChatInput } from "./ChatInput";

const EXAMPLES = [
  "Who is Ranni the Witch?",
  "Where do I find the Moonveil katana?",
  "How do I beat Melania?",
  "What is the heaviest armor set?",
];

// What a visitor sees before any chat: the input right away, plus four questions to tap.
// The first question creates the chat (app/page.tsx).
export function FirstScreen({
  onAsk,
  busy,
  error,
}: {
  onAsk: (question: string) => Promise<boolean>; // false: refused, keep the question
  busy: boolean;
  error?: string | null;
}) {
  return (
    <>
      <div className="relative z-[1] flex flex-1 flex-col overflow-y-auto px-4 py-8 md:px-8">
        {/* m-auto (not justify-center) keeps the top reachable when the screen is short. */}
        <div className="m-auto flex w-full max-w-[640px] flex-col items-center text-center">
          <h2 className="m-0 mb-3 font-display text-[28px] font-bold tracking-[0.12em] text-gold">
            ELDEN PATH
          </h2>
          <p className="m-0 mb-7 max-w-[420px] text-[17px] leading-[1.6] text-parchment-dim">
            Seek knowledge of the Lands Between — its bosses, its lore, its hidden paths.
          </p>
          <div className="grid w-full gap-2.5 sm:grid-cols-2">
            {EXAMPLES.map((q) => (
              <button
                key={q}
                onClick={() => onAsk(q)}
                disabled={busy}
                className="rounded-card border border-gold-dim/44 bg-ash/80 px-4 py-3 text-[15px] text-parchment transition-colors hover:border-gold-dim hover:text-gold disabled:opacity-60"
              >
                {q}
              </button>
            ))}
          </div>
          {error && (
            <div role="alert" className="mt-5 text-[15px] text-ember">
              {error}
            </div>
          )}
        </div>
      </div>
      <ChatInput onSend={onAsk} disabled={busy} />
    </>
  );
}
