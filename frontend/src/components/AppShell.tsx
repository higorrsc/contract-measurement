"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { ApiError, UserMe, apiClient } from "@/lib/api/client";

const NAV_ITEMS = [
  { href: "/contracts", label: "Contracts & Health" },
  { href: "/bulletins", label: "Bulletins" },
  { href: "/approvals", label: "Approvals" },
  { href: "/admin", label: "Admin" },
];

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const [user, setUser] = useState<UserMe | null>(null);

  useEffect(() => {
    apiClient
      .me()
      .then(setUser)
      .catch((err: unknown) => {
        if (err instanceof ApiError && err.status === 401) {
          router.replace("/login");
        }
      });
  }, [router]);

  async function handleLogout() {
    await apiClient.logout();
    router.replace("/login");
  }

  return (
    <div>
      <header className="topbar">
        <div className="nav-links">
          <strong>Contract Measurement</strong>
          {NAV_ITEMS.map((item) => (
            <Link
              key={item.href}
              href={item.href}
              className={`nav-link ${pathname === item.href ? "active" : ""}`}
            >
              {item.label}
            </Link>
          ))}
        </div>
        <div className="nav-links">
          {user && (
            <span className="muted">
              {user.email} ({user.role})
            </span>
          )}
          <button type="button" className="btn" onClick={handleLogout}>
            Sign out
          </button>
        </div>
      </header>
      <main className="container">{children}</main>
    </div>
  );
}
