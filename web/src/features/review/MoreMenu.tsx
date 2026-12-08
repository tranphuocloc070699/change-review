// The ⋮ menu in the header: Run tests, then the bulk actions, each with the count of what is still open, then the
// theme (M10).
import { useQueryClient } from "@tanstack/react-query";
import { FileCheck, FlaskConical, Monitor, Moon, Play, Sun } from "lucide-react";
import type { ReactNode } from "react";
import type { ReviewView } from "../../api/client";
import { moveStep, moveTest, runTests } from "../../api/queries";
import {
  pickTheme,
  THEME_CHOICES,
  useThemeChoice,
  type ThemeChoice,
} from "../../state/theme";
import { Menu, type MenuItem } from "../../ui/Menu";
import { acceptAll } from "./acceptAll";

export type Notice = { tone: "error" | "warning"; label: string; text: string };

type Props = {
  view: ReviewView;
  onNotice: (notice: Notice | null) => void; // one line under the header: a refusal, or the notes of Accept all tests
};

const ICON = { size: 16, strokeWidth: 1.75, "aria-hidden": true } as const;

const THEME_ICONS: Record<ThemeChoice, ReactNode> = {
  system: <Monitor {...ICON} />,
  light: <Sun {...ICON} />,
  dark: <Moon {...ICON} />,
};

export function MoreMenu({ view, onNotice }: Props) {
  const queryClient = useQueryClient();
  const theme = useThemeChoice();
  // What the server lets you accept now. An old change sends no actions, so both counts are 0 there.
  const openSteps = view.steps
    .filter((step) => step.actions.includes("accept"))
    .map((step) => step.id);
  const openTests = view.tests
    .filter((test) => test.actions.includes("accept"))
    .map((test) => test.name);

  async function runAll(): Promise<void> {
    onNotice(null);
    try {
      await runTests(queryClient);
    } catch (refused) {
      onNotice({
        tone: "error",
        label: "Run tests refused",
        text: messageOf(refused),
      });
    }
  }

  async function acceptAllChanges(): Promise<void> {
    onNotice(null);
    try {
      await acceptAll(openSteps, (id) =>
        moveStep(queryClient, { id, move: "accept" }),
      );
    } catch (refused) {
      onNotice({
        tone: "error",
        label: "Accept all changes stopped",
        text: messageOf(refused),
      });
    }
  }

  async function acceptAllTests(): Promise<void> {
    onNotice(null);
    const notes: string[] = [];
    async function acceptOne(name: string): Promise<void> {
      const answer = await moveTest(queryClient, { name, move: "accept" });
      for (const note of answer.notes ?? []) {
        // Two tests that use the same missing helper give the same note: show it once.
        if (!notes.includes(note)) {
          notes.push(note);
        }
      }
    }
    try {
      await acceptAll(openTests, acceptOne);
    } catch (refused) {
      onNotice({
        tone: "error",
        label: "Accept all tests stopped",
        text: messageOf(refused),
      });
      return;
    }
    if (notes.length > 0) {
      onNotice({
        tone: "warning",
        label: "Notes from Accept all tests",
        text: notes.join(" "),
      });
    }
  }

  return (
    <Menu
      label="More actions"
      items={[
        {
          // Allowed on an old change too: running tests changes no file.
          label: "Run tests",
          icon: <Play {...ICON} />,
          disabled: view.running,
          onSelect: () => void runAll(),
        },
        {
          label: `Accept all tests (${openTests.length})`,
          icon: <FlaskConical {...ICON} />,
          disabled: openTests.length === 0,
          onSelect: () => void acceptAllTests(),
        },
        {
          label: `Accept all changes (${openSteps.length})`,
          icon: <FileCheck {...ICON} />,
          disabled: openSteps.length === 0,
          separatorAfter: true,
          onSelect: () => void acceptAllChanges(),
        },
        ...themeItems(theme),
      ]}
    />
  );
}

function themeItems(current: ThemeChoice): MenuItem[] {
  return THEME_CHOICES.map((choice) => ({
    label: `Theme: ${choice}`,
    icon: THEME_ICONS[choice],
    checked: choice === current,
    onSelect: () => pickTheme(choice),
  }));
}

function messageOf(refused: unknown): string {
  return refused instanceof Error ? refused.message : String(refused);
}
