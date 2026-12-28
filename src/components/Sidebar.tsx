"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useAuth } from "@/lib/auth";
import { canWrite, isAdmin, lbl } from "@/lib/roles";

interface Item { href: string; text: string; show: boolean }

export default function Sidebar({ open }: { open: boolean }) {
  const { me } = useAuth();
  const path = usePathname();
  const role = me?.role;

  const items: Item[] = [
    { href: "/", text: "Dashboard", show: true },
    { href: "/projects", text: lbl(me?.labels, "projects", "Projects"), show: role !== "business_user" },
    { href: "/issues", text: lbl(me?.labels, "issues", "Issues"), show: role !== "business_user" },
    { href: "/actions", text: "My actions", show: true },
    { href: "/data-checks", text: "Data checks", show: canWrite(role) },
    { href: "/ai-log", text: "AI run log", show: canWrite(role) },
    { href: "/users", text: "Users", show: isAdmin(role) },
    { href: "/project-types", text: "Project types", show: isAdmin(role) },
  ];

  const active = (href: string) => (href === "/" ? path === "/" : path.startsWith(href));

  return (
    <aside className={`col-lg-2 bg-white border-end p-0 ${open ? "" : "d-none"} d-lg-block`}>
      <div className="list-group list-group-flush">
        {items.filter((i) => i.show).map((i) => (
          <Link
            key={i.href}
            href={i.href}
            className={`list-group-item list-group-item-action ${active(i.href) ? "active" : ""}`}
          >
            {i.text}
          </Link>
        ))}
      </div>
    </aside>
  );
}
