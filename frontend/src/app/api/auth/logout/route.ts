import { NextRequest, NextResponse } from "next/server";
import {
  ACCESS_COOKIE_NAME,
  REFRESH_COOKIE_NAME,
  getBackendBaseUrl,
} from "@/lib/bff/config";
import { clearAuthCookies } from "@/lib/bff/cookies";
import { verifySameOrigin } from "@/lib/bff/csrf";
import { buildForwardHeaders } from "@/lib/bff/backend";

export async function POST(request: NextRequest): Promise<NextResponse> {
  const csrfError = verifySameOrigin(request);
  if (csrfError) {
    return csrfError;
  }

  const accessToken = request.cookies.get(ACCESS_COOKIE_NAME)?.value;
  const refreshToken = request.cookies.get(REFRESH_COOKIE_NAME)?.value;

  if (accessToken) {
    const baseUrl = getBackendBaseUrl().replace(/\/+$/, "");
    const headers = buildForwardHeaders(request, accessToken);
    headers.set("Content-Type", "application/json");
    await fetch(`${baseUrl}/api/v1/auth/logout`, {
      method: "POST",
      headers,
      body: JSON.stringify({ refresh_token: refreshToken ?? null }),
    }).catch(() => undefined);
  }

  const response = NextResponse.json({ logged_out: true }, { status: 200 });
  clearAuthCookies(response);
  return response;
}
