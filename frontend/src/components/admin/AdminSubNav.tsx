"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { Building2, FileText, FolderTree } from "lucide-react";
import { cn } from "@/lib/utils";

const ADMIN_LINKS = [
  { href: "/admin/suppliers", label: "Suppliers", icon: Building2 },
  { href: "/admin/cost-centers", label: "Cost Centers", icon: FolderTree },
  { href: "/admin/contracts", label: "Contracts", icon: FileText },
];

export function AdminSubNav() {
  const pathname = usePathname();

  return (
    <nav
      aria-label="Admin sections"
      className="flex flex-wrap gap-2 border-b pb-3"
    >
      {ADMIN_LINKS.map((item) => {
        const Icon = item.icon;
        const active = pathname === item.href;
        return (
          <Link
            key={item.href}
            href={item.href}
            className={cn(
              "inline-flex items-center gap-2 rounded-md border px-3 py-1.5 text-sm font-medium transition-colors",
              active
                ? "border-primary bg-primary text-primary-foreground"
                : "border-border bg-background text-muted-foreground hover:bg-muted hover:text-foreground"
            )}
          >
            <Icon className="h-4 w-4" />
            {item.label}
          </Link>
        );
      })}
    </nav>
  );
}
