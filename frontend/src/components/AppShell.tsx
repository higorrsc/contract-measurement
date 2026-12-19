"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
} from "react";
import { LogOut, Menu } from "lucide-react";
import { toast } from "sonner";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Sheet,
  SheetContent,
  SheetHeader,
  SheetTitle,
  SheetTrigger,
} from "@/components/ui/sheet";
import {
  ApiError,
  UserMe,
  apiClient,
  setAuthHandlers,
} from "@/lib/api/client";
import { cn } from "@/lib/utils";

interface NavItem {
  href: string;
  label: string;
  roles: Array<UserMe["role"]>;
}

const NAV_ITEMS: NavItem[] = [
  {
    href: "/contracts",
    label: "Contracts & Health",
    roles: ["OPERATOR", "APPROVER", "ADMIN"],
  },
  {
    href: "/bulletins",
    label: "Bulletins",
    roles: ["OPERATOR", "ADMIN"],
  },
  {
    href: "/approvals",
    label: "Approvals",
    roles: ["APPROVER", "ADMIN"],
  },
  {
    href: "/admin/suppliers",
    label: "Admin",
    roles: ["ADMIN"],
  },
];

interface SessionContextValue {
  user: UserMe | null;
  isLoading: boolean;
  logout: () => Promise<void>;
}

const SessionContext = createContext<SessionContextValue>({
  user: null,
  isLoading: true,
  logout: async () => {},
});

export function useSession(): SessionContextValue {
  return useContext(SessionContext);
}

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const [user, setUser] = useState<UserMe | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  useEffect(() => {
    setAuthHandlers({
      onUnauthorized: () => {
        if (pathname !== "/login") {
          router.replace("/login");
        }
      },
      onForbidden: (message) => {
        toast.error(message || "Permission denied for this operation.");
      },
    });
    return () => {
      setAuthHandlers({});
    };
  }, [pathname, router]);

  useEffect(() => {
    let active = true;
    apiClient
      .me()
      .then((me) => {
        if (active) {
          setUser(me);
        }
      })
      .catch((err: unknown) => {
        if (active && err instanceof ApiError && err.status === 401) {
          router.replace("/login");
        }
      })
      .finally(() => {
        if (active) {
          setIsLoading(false);
        }
      });

    return () => {
      active = false;
    };
  }, [router]);

  const logout = useCallback(async () => {
    try {
      await apiClient.logout();
    } finally {
      router.replace("/login");
    }
  }, [router]);

  const visibleNavItems = useMemo(() => {
    if (!user) {
      return NAV_ITEMS.filter((item) => item.href === "/contracts");
    }
    return NAV_ITEMS.filter((item) => item.roles.includes(user.role));
  }, [user]);

  const isNavActive = (href: string) => {
    if (href.startsWith("/admin")) {
      return pathname.startsWith("/admin");
    }
    return pathname === href;
  };

  const sessionValue = useMemo(
    () => ({ user, isLoading, logout }),
    [user, isLoading, logout]
  );

  return (
    <SessionContext.Provider value={sessionValue}>
      <div className="min-h-screen bg-muted/30">
        <header className="sticky top-0 z-30 border-b bg-background/95 backdrop-blur">
          <div className="mx-auto flex h-14 max-w-6xl items-center justify-between px-4 sm:px-6">
            <div className="flex items-center gap-6">
              <Link
                href="/contracts"
                className="text-sm font-semibold tracking-tight text-foreground sm:text-base"
              >
                Contract Measurement
              </Link>
              <nav
                aria-label="Main navigation"
                className="hidden items-center gap-1 md:flex"
              >
                {visibleNavItems.map((item) => (
                  <Link
                    key={item.href}
                    href={item.href}
                    className={cn(
                      "rounded-md px-3 py-1.5 text-sm font-medium transition-colors",
                      isNavActive(item.href)
                        ? "bg-primary/10 text-primary"
                        : "text-muted-foreground hover:bg-muted hover:text-foreground"
                    )}
                  >
                    {item.label}
                  </Link>
                ))}
              </nav>
            </div>

            <div className="hidden items-center gap-3 md:flex">
              {user && (
                <div className="flex items-center gap-2 text-sm">
                  <span className="text-muted-foreground">{user.email}</span>
                  <Badge variant="secondary">{user.role}</Badge>
                </div>
              )}
              <Button variant="outline" size="sm" onClick={logout}>
                <LogOut className="mr-1.5 h-4 w-4" />
                Sign out
              </Button>
            </div>

            <div className="md:hidden">
              <Sheet open={mobileMenuOpen} onOpenChange={setMobileMenuOpen}>
                <SheetTrigger
                  render={
                    <Button
                      variant="outline"
                      size="icon"
                      aria-label="Open navigation menu"
                    />
                  }
                >
                  <Menu className="h-5 w-5" />
                </SheetTrigger>
                <SheetContent side="right" className="w-72">
                  <SheetHeader>
                    <SheetTitle>Contract Measurement</SheetTitle>
                  </SheetHeader>
                  <div className="mt-6 flex flex-col gap-4">
                    {user && (
                      <div className="rounded-lg border bg-muted/40 p-3">
                        <p className="truncate text-sm font-medium">
                          {user.email}
                        </p>
                        <Badge variant="secondary" className="mt-1.5">
                          {user.role}
                        </Badge>
                      </div>
                    )}
                    <nav className="flex flex-col gap-1">
                      {visibleNavItems.map((item) => (
                        <Link
                          key={item.href}
                          href={item.href}
                          onClick={() => setMobileMenuOpen(false)}
                          className={cn(
                            "rounded-md px-3 py-2 text-sm font-medium transition-colors",
                            isNavActive(item.href)
                              ? "bg-primary/10 text-primary"
                              : "text-muted-foreground hover:bg-muted hover:text-foreground"
                          )}
                        >
                          {item.label}
                        </Link>
                      ))}
                    </nav>
                    <Button
                      variant="outline"
                      className="mt-2 w-full justify-start"
                      onClick={() => {
                        setMobileMenuOpen(false);
                        void logout();
                      }}
                    >
                      <LogOut className="mr-2 h-4 w-4" />
                      Sign out
                    </Button>
                  </div>
                </SheetContent>
              </Sheet>
            </div>
          </div>
        </header>

        <main className="mx-auto max-w-6xl px-4 py-6 sm:px-6">{children}</main>
      </div>
    </SessionContext.Provider>
  );
}
