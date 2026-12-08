// The gear menu of the chat: pick an agent (fills its command), change the command or the prompt, see the files the
// agent is told to read. Saved into change-review.toml [chat], keeping your comments.
import { useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import type { ChatSettings as Settings } from "../../api/client";
import { saveChatSettings } from "../../api/queries";
import { Button } from "../../ui/Button";
import styles from "./ChatSettings.module.css";

type Props = {
  settings: Settings;
  onClose: () => void;
};

// PLAN 6.2's presets. "other" keeps whatever command you type.
const PRESETS: Record<string, string[]> = {
  agy: ["agy", "--mode", "accept-edits", "-p", "{prompt}"],
  claude: ["claude", "-p", "{prompt}", "--permission-mode", "acceptEdits"],
  gemini: ["gemini", "-p", "{prompt}"],
  codex: ["codex", "exec", "{prompt}"],
};

export function ChatSettings({ settings, onClose }: Props) {
  const queryClient = useQueryClient();
  const [agent, setAgent] = useState(settings.agent);
  // One argument per line: no shell quoting to get wrong, and {prompt} stays one argument.
  const [command, setCommand] = useState(settings.command.join("\n"));
  const [prompt, setPrompt] = useState(settings.prompt);
  const [error, setError] = useState<string | null>(null);

  function pickAgent(next: string): void {
    setAgent(next);
    const preset = PRESETS[next];
    if (preset !== undefined) {
      setCommand(preset.join("\n"));
    }
  }

  async function save(): Promise<void> {
    const parts = command
      .split("\n")
      .map((part) => part.trim())
      .filter((part) => part !== "");
    try {
      await saveChatSettings(queryClient, { agent, command: parts, prompt });
      onClose();
    } catch (refused) {
      setError(refused instanceof Error ? refused.message : String(refused));
    }
  }

  return (
    <div role="dialog" aria-label="Chat settings" className={styles.panel}>
      <label className={styles.field}>
        <span className={styles.label}>Agent</span>
        <select
          className={styles.input}
          value={agent}
          onChange={(event) => pickAgent(event.target.value)}
        >
          {[...Object.keys(PRESETS), "other"].map((name) => (
            <option key={name} value={name}>
              {name}
            </option>
          ))}
        </select>
      </label>
      <label className={styles.field}>
        <span className={styles.label}>
          Command, one argument per line ({"{prompt}"} is replaced)
        </span>
        <textarea
          className={styles.mono}
          rows={4}
          value={command}
          onChange={(event) => setCommand(event.target.value)}
        />
      </label>
      <label className={styles.field}>
        <span className={styles.label}>Prompt</span>
        <textarea
          className={styles.input}
          rows={5}
          value={prompt}
          onChange={(event) => setPrompt(event.target.value)}
        />
      </label>
      <div className={styles.field}>
        <span className={styles.label}>Files the agent is told to read</span>
        <ul className={styles.files}>
          {settings.files.map((file) => (
            <li key={file}>{file}</li>
          ))}
        </ul>
      </div>
      {error !== null && (
        <div role="alert" className={styles.error}>
          {error}
        </div>
      )}
      <div className={styles.buttons}>
        <Button look="ghost" onClick={onClose}>
          Cancel
        </Button>
        <Button look="ink" onClick={() => void save()}>
          Save
        </Button>
      </div>
    </div>
  );
}
