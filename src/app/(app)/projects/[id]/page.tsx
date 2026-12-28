"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { api, ApiError } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { canManage, lbl } from "@/lib/roles";
import type { ProjectDetail } from "@/lib/types";
import NotFound from "@/components/NotFound";

export default function ProjectDetailPage() {
  const { id } = useParams<{ id: string }>();
  const { me } = useAuth();
  const [project, setProject] = useState<ProjectDetail | null>(null);
  const [notFound, setNotFound] = useState(false);
  const [error, setError] = useState("");

  const load = useCallback(() => {
    api<ProjectDetail>(`/projects/${id}/`)
      .then(setProject)
      .catch((e) => {
        if (e instanceof ApiError && e.status === 404) setNotFound(true); // also another org's record
        else setError("Could not load this project.");
      });
  }, [id]);

  useEffect(load, [load]);

  async function changeStatus(status: string) {
    setError("");
    try {
      await api(`/projects/${id}/status/`, { body: { status } });
      load();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Could not change the status.");
    }
  }

  if (notFound) return <NotFound />;
  if (error && !project) return <div className="alert alert-danger">{error}</div>;
  if (!project) return <div className="text-muted">Loading...</div>;

  const L = me?.labels;
  const sections = [
    { href: "objectives", text: lbl(L, "objectives", "Objectives") },
    { href: "rcm", text: "Risk control matrix" },
    { href: "tests", text: "Control tests" },
    { href: "issues", text: lbl(L, "issues", "Issues") },
    { href: "team", text: "Team" },
    { href: "report", text: "Report" },
    { href: "history", text: "History" },
  ];

  return (
    <>
      <div className="d-flex justify-content-between align-items-start mb-3">
        <div>
          <h1 className="h4 mb-1">{project.name}</h1>
          <span className="badge text-bg-secondary">{project.status}</span>
          <span className="text-muted ms-2">{project.project_type}</span>
        </div>
        {canManage(me?.role) && (
          <div className="d-flex gap-2">
            {project.next_statuses.map((s) => (
              <button key={s.value} className="btn btn-sm btn-outline-primary" onClick={() => changeStatus(s.value)}>
                {s.label}
              </button>
            ))}
          </div>
        )}
      </div>

      {error && <div className="alert alert-danger">{error}</div>}

      <p className="ai-plain">{project.description}</p>

      {project.custom_fields.length > 0 && (
        <dl className="row small">
          {project.custom_fields.map((f) => (
            <div key={f.label} className="row">
              <dt className="col-sm-3">{f.label}</dt>
              <dd className="col-sm-9">{f.value}</dd>
            </div>
          ))}
        </dl>
      )}

      <div className="row g-3">
        {sections.map((s) => (
          <div key={s.href} className="col-md-3">
            <Link className="card text-decoration-none h-100" href={`/projects/${id}/${s.href}`}>
              <div className="card-body">{s.text}</div>
            </Link>
          </div>
        ))}
      </div>
    </>
  );
}
