// components/ChatView.tsx
"use client";

import { useEffect, useRef, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { useChatStream } from "@/lib/useChatStream";
import type { Tone } from "@/lib/types";
import { MessageItem, UserMessage, AssistantMessage } from "./Message";
import { ChatInput } from "./ChatInput";

// The tone comes from the page (the voice toggle lives in the header).
export function ChatView({
  conversationId,
  tone,
  initialQuestion = null,
}: {
  conversationId: string;
  tone: Tone;
  initialQuestion?: string | null; // the question that created this chat: sent once
}) {
  const qc = useQueryClient();
  const [pendingQuestion, setPendingQuestion] = useState<string | null>(null);
  const stream = useChatStream();
  const scrollRef = useRef<HTMLDivElement>(null);

  // Load the conversation + its messages.
  const { data: conv } = useQuery({
    queryKey: ["conversation", conversationId],
    queryFn: () => api.getConversation(conversationId),
  });

  // Auto-scroll to the bottom as content grows.
  useEffect(() => {
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight, behavior: "smooth" });
  }, [conv?.messages?.length, stream.text]);

  const handleSend = (question: string) => {
    // The user message + streamed answer are persisted server-side; on done we
    // refetch the conversation to pull the canonical, saved messages.
    setPendingQuestion(question);
    stream.send(conversationId, question, {
      tone,
      onDone: () => {
        qc.invalidateQueries({ queryKey: ["conversation", conversationId] });
        qc.invalidateQueries({ queryKey: ["conversations"] });
        setPendingQuestion(null);
        stream.reset();
      },
      // On failure keep the error on screen (no reset); the refetch shows the
      // question the server already saved, so the user can see what failed.
      onError: () => {
        qc.invalidateQueries({ queryKey: ["conversation", conversationId] });
        qc.invalidateQueries({ queryKey: ["conversations"] });
        setPendingQuestion(null);
      },
    });
  };

  // Send the chat's first question once. From a timer, not from the effect itself: React's
  // dev double mount runs the effect, cleans it up and runs it again, and that cleanup also
  // stops useChatStream's reveal loop, so a send from the first run would never show. The
  // cleanup cancels the timer instead; the ref keeps it to one send per mounted chat.
  const initialSent = useRef(false);
  useEffect(() => {
    if (!initialQuestion || initialSent.current) return;
    const timer = setTimeout(() => {
      initialSent.current = true;
      handleSend(initialQuestion);
    }, 0);
    return () => clearTimeout(timer);
    // Once, on mount: initialQuestion is fixed for a chat's lifetime (ChatView is keyed by id).
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const messages = conv?.messages ?? [];

  return (
    <>
      <div ref={scrollRef} data-testid="messages" className="relative flex-1 overflow-y-auto py-6 md:py-10">
        <div className="relative z-[1] mx-auto max-w-[720px] px-4 md:px-8">
          {messages.map((m) => (
            <MessageItem key={m.id} message={m} />
          ))}

          {/* Live streaming answer (not yet persisted/refetched) */}
          {stream.streaming && (
            <>
              {pendingQuestion && <UserMessage content={pendingQuestion} />}
              <AssistantMessage
                content={stream.text}
                sources={stream.sources}
                images={stream.images}
                streaming
              />
            </>
          )}

          {stream.error && <div className="my-3 text-[15px] text-ember">{stream.error}</div>}
        </div>
      </div>

      <ChatInput onSend={handleSend} disabled={stream.streaming} />
    </>
  );
}
