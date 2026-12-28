"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useAuth } from "@/lib/auth";

export default function Navbar({ onToggleSidebar }: { onToggleSidebar: () => void }) {
  const { me, logout } = useAuth();
  const router = useRouter();

  async function handleLogout() {
    await logout();
    router.replace("/login");
  }

  return (
    <nav className="navbar navbar-dark bg-dark">
      <div className="container-fluid">
        <button className="navbar-toggler d-lg-none" type="button" onClick={onToggleSidebar} aria-label="Menu">
          <span className="navbar-toggler-icon" />
        </button>
        <Link className="navbar-brand" href="/">openGRC</Link>
        <span className="navbar-text ms-auto me-3 d-none d-md-inline">
          {me?.email} ({me?.role})
        </span>
        <button className="btn btn-outline-light btn-sm" onClick={handleLogout}>Logout</button>
      </div>
    </nav>
  );
}
