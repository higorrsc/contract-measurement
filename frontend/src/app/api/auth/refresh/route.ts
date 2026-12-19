import { NextRequest, NextResponse } from "next/server";
import { REFRESH_COOKIE_NAME, getBackendBaseUrl } from "@/lib/bff/config";
import {
  AuthTokenPayload,
  attachAuthCookies,
  clearAuthCookies,
} from "@/lib/bff/cookies";
import { verifySameOrigin } from "@/lib/bff/csrf";
import { buildForwardHeaders } from "@/lib/bff/backend";

export async function POST(request: NextRequest): Promise<NextResponse> {
  const csrfError = verifySameOrigin(request);
  if (csrfError) {
    return csrfError;
  }

  const refreshToken = request.cookies.get(REFRESH_COOKIE_NAME)?.value;
  if (!refreshToken) {
    return NextResponse.json(
      { detail: "Missing refresh token cookie." },
      { status: 401 }
    );
  }

  const baseUrl = getBackendBaseUrl().replace(/\/+$/, "");
  const headers = buildForwardHeaders(request);
  headers.set("Content-Type", "application/json");

  const refreshRes = await fetch(`${baseUrl}/api/v1/auth/refresh`, {
    method: "POST",
    headers,
    body: JSON.stringify({ refresh_token: refreshToken }),
  });

  if (!refreshRes.ok) {
    const failed = NextResponse.json(
      { detail: "Session expired." },
      { status: refreshRes.status }
    );
    clearAuthCookies(failed);
    return failed;
  }

  const tokens = (await refreshRes.json()) as AuthTokenPayload;
  const response = NextResponse.json({ refreshed: true }, { status: 200 });
  attachAuthCookies(response, tokens);
  return response;
}
