// The step the chat is about ("Ask about this step" on a card puts it in the chat input). The review feature sets it,
// the chat feature reads it; this shared state is how the two features meet without importing each other.
import { createContext, useContext, useState, type ReactNode } from "react";

type ChatTarget = {
  stepId: string | null; // "maven", or null when the question is about the whole change
  setStepId: (stepId: string | null) => void;
};

const Context = createContext<ChatTarget | null>(null);

export function ChatTargetProvider({ children }: { children: ReactNode }) {
  const [stepId, setStepId] = useState<string | null>(null);
  return (
    <Context.Provider value={{ stepId, setStepId }}>
      {children}
    </Context.Provider>
  );
}

export function useChatTarget(): ChatTarget {
  const target = useContext(Context);
  if (target === null) {
    throw new Error(
      "useChatTarget needs ChatTargetProvider above it (App.tsx)",
    );
  }
  return target;
}
