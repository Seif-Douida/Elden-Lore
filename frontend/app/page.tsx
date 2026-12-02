// app/page.tsx
"use client";

import { useState } from "react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import type { Tone } from "@/lib/types";
import { Sidebar } from "@/components/Sidebar";
import { Header } from "@/components/Header";
import { ChatView } from "@/components/ChatView";
import { SigilBackground } from "@/components/SigilBackground";
import { FirstScreen } from "@/components/FirstScreen";

export default function Home() {
  const qc = useQueryClient();
  // Phones start with the panel closed, desktop with the column open; CSS picks which
  // flag applies, so the first render is the same on the server and in every browser.
  const [mobileOpen, setMobileOpen] = useState(false);
  const [desktopOpen, setDesktopOpen] = useState(true);
  const [activeId, setActiveId] = useState<string | null>(null);
  // The user's voice choice wins; until they touch it, follow the active chat's stored
  // tone. Same query key as ChatView, so both read one cache entry.
  const [toneOverride, setToneOverride] = useState<Tone | null>(null);
  // The question that created the active chat, for ChatView to send once.
  const [firstQuestion, setFirstQuestion] = useState<{ id: string; question: string } | null>(
    null,
  );

  const { data: conversations = [] } = useQuery({
    queryKey: ["conversations"],
    queryFn: api.listConversations,
  });

  const { data: active } = useQuery({
    queryKey: ["conversation", activeId],
    queryFn: () => api.getConversation(activeId as string),
    enabled: activeId !== null,
  });
  const tone: Tone = toneOverride ?? active?.tone ?? "scholar";

  const createMut = useMutation({
    mutationFn: (t: Tone) => api.createConversation(t),
  });

  // A stored chat, or null for the first screen ("New chat" creates nothing by itself).
  const openChat = (id: string | null) => {
    setActiveId(id);
    setToneOverride(null);
    setFirstQuestion(null);
    setMobileOpen(false);
    createMut.reset();
  };

  // The first question creates the chat in the voice shown, then ChatView sends it.
  // On a refusal the error shows on the first screen and the input keeps the question.
  const ask = async (question: string): Promise<boolean> => {
    try {
      const conv = await createMut.mutateAsync(tone);
      qc.invalidateQueries({ queryKey: ["conversations"] });
      // A new chat is empty: seed it instead of fetching, so a fetch racing the first
      // question can't come back with that question already saved (shown twice).
      qc.setQueryData(["conversation", conv.id], { ...conv, messages: [] });
      setFirstQuestion({ id: conv.id, question });
      setActiveId(conv.id); // the voice override stays: the chat was created in it
      return true;
    } catch {
      return false; // createMut.error carries the server's message
    }
  };

  const deleteMut = useMutation({
    mutationFn: (id: string) => api.deleteConversation(id),
    onSuccess: (_res, id) => {
      qc.invalidateQueries({ queryKey: ["conversations"] });
      if (activeId === id) openChat(null);
    },
  });

  return (
    <div className="flex h-dvh overflow-hidden">
      <Sidebar
        mobileOpen={mobileOpen}
        desktopOpen={desktopOpen}
        conversations={conversations}
        activeId={activeId}
        onSelect={openChat}
        onNew={() => openChat(null)}
        onClose={() => {
          setMobileOpen(false);
          setDesktopOpen(false);
        }}
        onDelete={(id) => deleteMut.mutate(id)}
      />
      <main className="relative flex min-w-0 flex-1 flex-col">
        <SigilBackground shifted={desktopOpen} />
        <Header
          showMenu={!desktopOpen}
          onMenu={() => {
            setMobileOpen(true);
            setDesktopOpen(true);
          }}
          tone={tone}
          onTone={setToneOverride}
        />
        {activeId ? (
          <ChatView
            key={activeId}
            conversationId={activeId}
            tone={tone}
            initialQuestion={firstQuestion?.id === activeId ? firstQuestion.question : null}
          />
        ) : (
          <FirstScreen onAsk={ask} busy={createMut.isPending} error={createMut.error?.message} />
        )}
      </main>
    </div>
  );
}
