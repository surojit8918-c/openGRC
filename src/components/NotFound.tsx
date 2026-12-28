import Link from "next/link";

// Also shown when the API returns 404, including for another organization's record.
export default function NotFound() {
  return (
    <div className="text-center mt-5">
      <h1 className="h3">Not found</h1>
      <p className="text-muted">This page or record does not exist.</p>
      <Link className="btn btn-primary" href="/">Go to dashboard</Link>
    </div>
  );
}
