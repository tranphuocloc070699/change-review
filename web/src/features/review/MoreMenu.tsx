// The ⋮ menu in the header: Run tests, then the theme (M10).
import { useQueryClient } from "@tanstack/react-query";
import { Monitor, Moon, Play, Sun } from "lucide-react";
import type { ReactNode } from "react";
import { runTests } from "../../api/queries";
import {
  pickTheme,
  THEME_CHOICES,
  useThemeChoice,
  type ThemeChoice,
} from "../../state/theme";
import { Menu, type MenuItem } from "../../ui/Menu";

// One line under the header for a refusal: {label: "Run tests refused", text: "Tests are already running."}
export type Notice = { label: string; text: string };

type Props = {
  running: boolean; // a run is going on: Run tests waits
  onNotice: (notice: Notice | null) => void;
};

const ICON = { size: 16, strokeWidth: 1.75, "aria-hidden": true } as const;

const THEME_ICONS: Record<ThemeChoice, ReactNode> = {
  system: <Monitor {...ICON} />,
  light: <Sun {...ICON} />,
  dark: <Moon {...ICON} />,
};

export function MoreMenu({ running, onNotice }: Props) {
  const queryClient = useQueryClient();
  const theme = useThemeChoice();

  async function runAll(): Promise<void> {
    onNotice(null);
    try {
      await runTests(queryClient);
    } catch (refused) {
      onNotice({
        label: "Run tests refused",
        text: refused instanceof Error ? refused.message : String(refused),
      });
    }
  }

  return (
    <Menu
      label="More actions"
      items={[
        {
          label: "Run tests",
          icon: <Play {...ICON} />,
          disabled: running,
          separatorAfter: true,
          onSelect: () => void runAll(),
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
