// Artifact host for the shared dashboard UI. Rendering lives in
// dashboard/shared/DashboardApp.tsx — the same component the
// DeepMatter desk renders. This file only injects the artifact's
// server-action adapter and its editable-settings capability.

import { DashboardApp } from "../../shared/DashboardApp";
import { api } from "./api";

export function App() {
  return <DashboardApp api={api} capabilities={{ editableSettings: true }} />;
}
