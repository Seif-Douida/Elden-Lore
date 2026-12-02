// components/SigilBackground.tsx
"use client";

// The sigil (/public/sigil.jpg) as a dim, fixed watermark behind the conversation.
// Phones: smaller and centred. md+: 520 px, shifted right by half the sidebar while it
// is open, so it stays centred in the chat column.
export function SigilBackground({ shifted }: { shifted: boolean }) {
  return (
    <div
      aria-hidden
      className={`pointer-events-none fixed inset-0 z-0 bg-[url('/sigil.jpg')] bg-center bg-no-repeat bg-[length:340px_auto] opacity-12
                  transition-[background-position] duration-200 md:bg-[length:520px_auto] ${
                    shifted ? "md:bg-[position:calc(50%_+_135px)_center]" : ""
                  }`}
    />
  );
}
