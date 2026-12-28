"use client";

import { useState } from "react";
import { api, ApiError } from "@/lib/api";

interface Props {
  title: string;
  initialText: string;
  acceptUrl: string; // path relative to /api, POST { text }
  rejectUrl: string; // path relative to /api, POST
  rows?: number;
}

type Status = "idle" | "saving" | "accepted" | "rejected";

export default function AiDraftCard({ title, initialText, acceptUrl, rejectUrl, rows = 4 }: Props) {
  const [text, setText] = useState(initialText);
  const [status, setStatus] = useState<Status>("idle");
  const [error, setError] = useState("");

  async function send(url: string, body: unknown, done: Status) {
    setStatus("saving");
    setError("");
    try {
      await api(url, { method: "POST", body });
      setStatus(done);
    } catch (e) {
      setStatus("idle");
      setError(e instanceof ApiError ? e.message : "Something went wrong. Try again.");
    }
  }

  if (status === "accepted") return <div className="alert alert-success">{title}: saved.</div>;
  if (status === "rejected") return <div className="alert alert-secondary">{title}: discarded.</div>;

  return (
    <div className="card border-info mb-3">
      <div className="card-header bg-info-subtle d-flex justify-content-between align-items-center">
        <span><span className="badge text-bg-info me-2">AI draft</span>{title}</span>
        <small className="text-muted">Suggestion only. Nothing is saved until you accept.</small>
      </div>
      <div className="card-body">
        {/* A textarea shows the text as plain text, never as HTML. */}
        <textarea className="form-control" rows={rows} value={text} onChange={(e) => setText(e.target.value)} />
        {error && <div className="text-danger small mt-2">{error}</div>}
        <div className="mt-2 d-flex gap-2">
          <button className="btn btn-success btn-sm" disabled={status === "saving"} onClick={() => send(acceptUrl, { text }, "accepted")}>
            Accept (with any edits)
          </button>
          <button className="btn btn-outline-danger btn-sm" disabled={status === "saving"} onClick={() => send(rejectUrl, {}, "rejected")}>
            Reject
          </button>
        </div>
      </div>
    </div>
  );
}
