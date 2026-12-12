// DeepMatter desk host for the shared dashboard UI. Rendering lives
// in dashboard/shared/DashboardApp.tsx — the exact component the
// artifact dashboard renders. This file only injects the desk data
// adapter and its read-only capability.

import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { DashboardApp } from "../../shared/DashboardApp";
import { deskApi } from "./desk-api";
import "../../shared/theme.css";

const queryClient = new QueryClient();
const rootEl = document.querySelector<HTMLElement>("[data-desk-root]");
if (!rootEl) throw new Error("missing desk root element");

createRoot(rootEl).render(
  <StrictMode>
    <QueryClientProvider client={queryClient}>
      <DashboardApp api={deskApi} capabilities={{ editableSettings: false }} />
    </QueryClientProvider>
  </StrictMode>,
);
