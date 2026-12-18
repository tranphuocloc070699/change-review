// The gear menu of the chat (M8, M34). On top, the agents: the ones that can run here first, each with a dot (green:
// ready; grey: what it still needs). One click picks one and saves. Folded under Advanced: the kind, the command or
// the model, the prompt, and the files the agent is told to read. Saved into change-review.toml [chat], keeping
// your comments.
import { useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import type {
  AgentChoice,
  ChatSettings as Settings,
  ChatSettingsBody,
} from "../../api/client";
import { saveChatSettings } from "../../api/queries";
import { Button } from "../../ui/Button";
import styles from "./ChatSettings.module.css";

type Props = {
  settings: Settings;
  onClose: () => void;
};

type Kind = ChatSettingsBody["kind"];

const KINDS: { kind: Kind; label: string }[] = [
  { kind: "acp", label: "ACP agent (streams)" },
  { kind: "api", label: "Model API (key)" },
  { kind: "command", label: "Plain command" },
];

export function ChatSettings({ settings, onClose }: Props) {
  const queryClient = useQueryClient();
  const [agent, setAgent] = useState(settings.agent);
  const [kind, setKind] = useState<Kind>(settings.kind ?? "command");
  // One argument per line: no shell quoting to get wrong, and {prompt} stays one argument.
  const [command, setCommand] = useState(settings.command.join("\n"));
  const [model, setModel] = useState(settings.model ?? "");
  const [baseUrl, setBaseUrl] = useState(settings.base_url ?? "");
  const [prompt, setPrompt] = useState(settings.prompt);
  const [error, setError] = useState<string | null>(null);

  async function save(body: ChatSettingsBody, close: boolean): Promise<void> {
    setError(null);
    try {
      await saveChatSettings(queryClient, body);
      if (close) {
        onClose();
      }
    } catch (refused) {
      setError(refused instanceof Error ? refused.message : String(refused));
    }
  }

  // One click: the agent's own setup is saved at once; the menu stays open, so you see it picked.
  function pick(choice: AgentChoice): void {
    setAgent(choice.name);
    setKind(choice.kind);
    setCommand(choice.command.join("\n"));
    setModel(choice.model ?? "");
    setBaseUrl("");
    void save(
      {
        agent: choice.name,
        kind: choice.kind,
        command: choice.command,
        model: choice.model,
        base_url: null,
        prompt,
      },
      false,
    );
  }

  function saveAdvanced(): void {
    const parts = command
      .split("\n")
      .map((part) => part.trim())
      .filter((part) => part !== "");
    void save(
      {
        agent,
        kind,
        command: parts,
        model: model.trim() === "" ? null : model.trim(),
        base_url: baseUrl.trim() === "" ? null : baseUrl.trim(),
        prompt,
      },
      true,
    );
  }

  return (
    <div role="dialog" aria-label="Chat settings" className={styles.panel}>
      <div role="radiogroup" aria-label="Agent" className={styles.agents}>
        {(settings.agents ?? []).map((choice) => (
          <button
            key={choice.name}
            type="button"
            role="radio"
            aria-checked={choice.name === agent}
            aria-label={choice.label}
            className={styles.agent}
            data-found={choice.found}
            onClick={() => pick(choice)}
          >
            <span className={styles.dot} aria-hidden="true" />
            <span className={styles.name}>{choice.label}</span>
            <span className={styles.status}>{choice.status}</span>
          </button>
        ))}
      </div>
      <details className={styles.advanced} role="group" aria-label="Advanced">
        <summary className={styles.summary}>Advanced</summary>
        <div className={styles.fields}>
          <label className={styles.field}>
            <span className={styles.label}>Kind</span>
            <select
              className={styles.input}
              value={kind}
              onChange={(event) => setKind(toKind(event.target.value))}
            >
              {KINDS.map((option) => (
                <option key={option.kind} value={option.kind}>
                  {option.label}
                </option>
              ))}
            </select>
          </label>
          {kind === "api" ? (
            <>
              <label className={styles.field}>
                <span className={styles.label}>
                  Model, as provider:model (the key comes from the environment)
                </span>
                <input
                  className={styles.mono}
                  value={model}
                  placeholder="anthropic:claude-sonnet-5-5"
                  onChange={(event) => setModel(event.target.value)}
                />
              </label>
              <label className={styles.field}>
                <span className={styles.label}>
                  Server, if not the provider&apos;s own
                </span>
                <input
                  className={styles.mono}
                  value={baseUrl}
                  placeholder="http://localhost:11434"
                  onChange={(event) => setBaseUrl(event.target.value)}
                />
              </label>
            </>
          ) : (
            <label className={styles.field}>
              <span className={styles.label}>
                Command, one argument per line
                {kind === "command" && <> ({"{prompt}"} is replaced)</>}
              </span>
              <textarea
                className={styles.mono}
                rows={4}
                value={command}
                onChange={(event) => setCommand(event.target.value)}
              />
            </label>
          )}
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
            <span className={styles.label}>
              Files the agent is told to read
            </span>
            <ul className={styles.files}>
              {settings.files.map((file) => (
                <li key={file}>{file}</li>
              ))}
            </ul>
          </div>
        </div>
      </details>
      {error !== null && (
        <div role="alert" className={styles.error}>
          {error}
        </div>
      )}
      <div className={styles.buttons}>
        <Button look="ghost" onClick={onClose}>
          Close
        </Button>
        <Button look="ink" onClick={saveAdvanced}>
          Save
        </Button>
      </div>
    </div>
  );
}

function toKind(value: string): Kind {
  return value === "acp" || value === "api" ? value : "command";
}
