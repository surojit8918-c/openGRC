export type Role = "admin" | "project_manager" | "auditor" | "viewer" | "business_user";

export interface Labels {
  project: string; projects: string;
  objective: string; objectives: string;
  risk: string; risks: string;
  control: string; controls: string;
  issue: string; issues: string;
  action: string; actions: string;
}

export interface Me {
  email: string;
  role: Role;
  labels: Partial<Labels>;
}

export interface Paged<T> {
  count: number;
  page: number;
  page_size: number;
  results: T[];
}

export interface ProjectRow {
  id: string;
  name: string;
  project_type: string;
  status: string;
  updated_at: string;
}

export interface ProjectDetail {
  id: string;
  name: string;
  status: string;
  project_type: string;
  description: string;
  start_date: string | null;
  end_date: string | null;
  custom_fields: { label: string; value: string }[];
  next_statuses: { value: string; label: string }[];
}

export interface Option {
  id: string;
  name: string;
}

export interface UserOption {
  id: string;
  email: string;
  role: Role;
}
