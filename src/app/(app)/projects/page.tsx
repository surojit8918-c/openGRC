"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { canManage, lbl } from "@/lib/roles";
import type { Paged, ProjectRow } from "@/lib/types";

export default function ProjectListPage() {
  const { me } = useAuth();
  const [page, setPage] = useState(1);
  const [data, setData] = useState<Paged<ProjectRow> | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    setError("");
    api<Paged<ProjectRow>>(`/projects/?page=${page}`)
      .then(setData)
      .catch(() => setError("Could not load projects."));
  }, [page]);

  const pages = data ? Math.max(1, Math.ceil(data.count / data.page_size)) : 1;
  const projects = lbl(me?.labels, "projects", "Projects");
  const project = lbl(me?.labels, "project", "project");

  return (
    <>
      <div className="d-flex justify-content-between mb-3">
        <h1 className="h4">{projects}</h1>
        {canManage(me?.role) && (
          <Link className="btn btn-primary" href="/projects/new">New {project}</Link>
        )}
      </div>

      {error && <div className="alert alert-danger">{error}</div>}

      <table className="table table-hover bg-white">
        <thead>
          <tr><th>Name</th><th>Type</th><th>Status</th><th>Updated</th></tr>
        </thead>
        <tbody>
          {data?.results.map((p) => (
            <tr key={p.id}>
              <td><Link href={`/projects/${p.id}`}>{p.name}</Link></td>
              <td>{p.project_type}</td>
              <td><span className="badge text-bg-secondary">{p.status}</span></td>
              <td>{new Date(p.updated_at).toLocaleDateString()}</td>
            </tr>
          ))}
          {data && data.results.length === 0 && (
            <tr><td colSpan={4} className="text-center text-muted">No projects yet.</td></tr>
          )}
          {!data && !error && (
            <tr><td colSpan={4} className="text-center text-muted">Loading...</td></tr>
          )}
        </tbody>
      </table>

      {pages > 1 && (
        <div className="d-flex align-items-center gap-2">
          <button className="btn btn-outline-secondary btn-sm" disabled={page <= 1} onClick={() => setPage(page - 1)}>Previous</button>
          <span className="small text-muted">{page} of {pages}</span>
          <button className="btn btn-outline-secondary btn-sm" disabled={page >= pages} onClick={() => setPage(page + 1)}>Next</button>
        </div>
      )}
    </>
  );
}
