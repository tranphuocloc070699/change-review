// The page's entry point: mounts <App /> into <div id="root"> of index.html, inside the query cache and motion config.
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MotionConfig } from "motion/react";
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
// IBM Plex ships inside the page (woff2 files Vite copies into web_dist), so it looks the same on a computer
// without Plex installed, and no font is fetched from outside 127.0.0.1 (user, 2026-12-08). Only the weights
// tokens.css and the CSS Modules use; each file's unicode-range makes the browser load only the scripts on the page.
import "@fontsource/ibm-plex-sans/400.css";
import "@fontsource/ibm-plex-sans/500.css";
import "@fontsource/ibm-plex-sans/600.css";
import "@fontsource/ibm-plex-sans/700.css";
import "@fontsource/ibm-plex-mono/400.css";
import "@fontsource/ibm-plex-mono/500.css";
import "@fontsource/ibm-plex-mono/600.css";
import { App } from "./App";
import { followTheme } from "./state/theme";
import "./styles/tokens.css";
import "./styles/base.css";
import "./styles/motion.css";
import "streamdown/styles.css"; // M34: the fade-in of new words in a chat answer

const root = document.getElementById("root");
if (root === null) {
  throw new Error('index.html has no <div id="root">');
}

// tokens.css has a light and a dark theme: set it before the first render, so the page never flashes the other one.
followTheme();

// The review is fresh as long as no event says otherwise, so no refetch on window focus.
const queryClient = new QueryClient({
  defaultOptions: { queries: { refetchOnWindowFocus: false, retry: false } },
});

// StrictMode stays on: it runs every effect twice in dev, so a missing cleanup shows up (practices/react.md).
// reducedMotion="user": motion's layout moves stop too when the system asks for less motion (PLAN 2.9).
createRoot(root).render(
  <StrictMode>
    <QueryClientProvider client={queryClient}>
      <MotionConfig reducedMotion="user">
        <App />
      </MotionConfig>
    </QueryClientProvider>
  </StrictMode>,
);
