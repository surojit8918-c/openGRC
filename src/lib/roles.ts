import type { Labels, Role } from "./types";

// UI only. The server enforces every permission.
export const canWrite = (r?: Role) => r === "admin" || r === "project_manager" || r === "auditor";
export const canManage = (r?: Role) => r === "admin" || r === "project_manager";
export const isAdmin = (r?: Role) => r === "admin";

// Project-type label with a fallback, e.g. lbl(me.labels, "projects", "Projects")
export const lbl = (labels: Partial<Labels> | undefined, key: keyof Labels, fallback: string) =>
  labels?.[key] || fallback;
