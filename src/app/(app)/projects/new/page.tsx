"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { api, ApiError } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { canManage, lbl } from "@/lib/roles";
import type { Option, UserOption } from "@/lib/types";

type Errors = Record<string, string[]>;

function FieldError({ errors, name }: { errors: Errors; name: string }) {
  return <>{errors[name]?.map((m) => <div key={m} className="text-danger small">{m}</div>)}</>;
}

export default function NewProjectPage() {
  const router = useRouter();
  const { me } = useAuth();
  const [types, setTypes] = useState<Option[]>([]);
  const [users, setUsers] = useState<UserOption[]>([]);
  const [errors, setErrors] = useState<Errors>({});
  const [busy, setBusy] = useState(false);
  const [form, setForm] = useState({
    name: "", project_type: "", start_date: "", end_date: "", description: "", team_members: [] as string[],
  });

  useEffect(() => {
    api<Option[]>("/project-types/").then(setTypes).catch(() => {});
    api<UserOption[]>("/users/").then(setUsers).catch(() => {});
  }, []);

  if (me && !canManage(me.role)) {
    return <div className="alert alert-warning">Your role can&apos;t create projects.</div>;
  }

  const set = (k: keyof typeof form, v: string | string[]) => setForm({ ...form, [k]: v });

  async function onSubmit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setErrors({});
    try {
      const created = await api<{ id: string }>("/projects/", { body: form });
      router.push(`/projects/${created.id}`);
    } catch (err) {
      if (err instanceof ApiError && err.errors) setErrors(err.errors);
      else setErrors({ non_field_errors: ["Could not save the project. Try again."] });
    } finally {
      setBusy(false);
    }
  }

  const project = lbl(me?.labels, "project", "project");

  return (
    <div className="row justify-content-center">
      <div className="col-lg-7">
        <h1 className="h4 mb-3">New {project}</h1>
        <form onSubmit={onSubmit}>
          {errors.non_field_errors?.map((m) => <div key={m} className="alert alert-danger">{m}</div>)}

          <div className="mb-3">
            <label className="form-label">Name</label>
            <input className="form-control" value={form.name} onChange={(e) => set("name", e.target.value)} required />
            <FieldError errors={errors} name="name" />
          </div>

          <div className="mb-3">
            <label className="form-label">Project type</label>
            <select className="form-select" value={form.project_type} onChange={(e) => set("project_type", e.target.value)} required>
              <option value="">Select a type</option>
              {types.map((t) => <option key={t.id} value={t.id}>{t.name}</option>)}
            </select>
            <FieldError errors={errors} name="project_type" />
          </div>

          <div className="row">
            <div className="col-md-6 mb-3">
              <label className="form-label">Start date</label>
              <input type="date" className="form-control" value={form.start_date} onChange={(e) => set("start_date", e.target.value)} />
              <FieldError errors={errors} name="start_date" />
            </div>
            <div className="col-md-6 mb-3">
              <label className="form-label">End date</label>
              <input type="date" className="form-control" value={form.end_date} onChange={(e) => set("end_date", e.target.value)} />
              <FieldError errors={errors} name="end_date" />
            </div>
          </div>

          <div className="mb-3">
            <label className="form-label">Description</label>
            <textarea className="form-control" rows={4} value={form.description} onChange={(e) => set("description", e.target.value)} />
            <FieldError errors={errors} name="description" />
          </div>

          <div className="mb-3">
            <label className="form-label">Team members</label>
            <select multiple className="form-select" value={form.team_members}
                    onChange={(e) => set("team_members", Array.from(e.target.selectedOptions, (o) => o.value))}>
              {users.map((u) => <option key={u.id} value={u.id}>{u.email} ({u.role})</option>)}
            </select>
            <div className="form-text">Hold Ctrl (or Cmd) to pick more than one.</div>
            <FieldError errors={errors} name="team_members" />
          </div>

          <button className="btn btn-primary" disabled={busy}>{busy ? "Saving..." : "Save"}</button>
          <Link className="btn btn-link" href="/projects">Cancel</Link>
        </form>
      </div>
    </div>
  );
}
