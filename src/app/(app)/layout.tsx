"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { useAuth } from "@/lib/auth";
import Navbar from "@/components/Navbar";
import Sidebar from "@/components/Sidebar";

export default function AppLayout({ children }: { children: React.ReactNode }) {
  const { me, loading } = useAuth();
  const router = useRouter();
  const [open, setOpen] = useState(false);

  useEffect(() => {
    if (!loading && !me) router.replace("/login");
  }, [loading, me, router]);

  if (loading || !me) return <div className="container py-5 text-muted">Loading...</div>;

  return (
    <>
      <Navbar onToggleSidebar={() => setOpen((o) => !o)} />
      <div className="container-fluid">
        <div className="row">
          <Sidebar open={open} />
          <main className="col-lg-10 px-lg-4 py-4">{children}</main>
        </div>
      </div>
    </>
  );
}
