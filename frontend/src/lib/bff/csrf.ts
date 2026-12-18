import { NextRequest, NextResponse } from "next/server";

const MUTATING_METHODS = new Set(["POST", "PUT", "PATCH", "DELETE"]);

export function verifySameOrigin(request: NextRequest): NextResponse | null {
  if (!MUTATING_METHODS.has(request.method.toUpperCase())) {
    return null;
  }

  const origin = request.headers.get("origin");
  const host =
    request.headers.get("x-forwarded-host") ?? request.headers.get("host");

  if (!origin || !host) {
    return NextResponse.json(
      { detail: "Missing Origin or Host header on mutating request." },
      { status: 403 }
    );
  }

  try {
    const parsedOrigin = new URL(origin);
    if (parsedOrigin.host !== host) {
      return NextResponse.json(
        { detail: "Cross-origin mutating request rejected." },
        { status: 403 }
      );
    }
  } catch {
    return NextResponse.json(
      { detail: "Malformed Origin header." },
      { status: 403 }
    );
  }

  return null;
}
