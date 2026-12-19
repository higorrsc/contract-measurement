import { NextRequest, NextResponse } from "next/server";
import { getBackendBaseUrl } from "@/lib/bff/config";
import { AuthTokenPayload, attachAuthCookies } from "@/lib/bff/cookies";
import { verifySameOrigin } from "@/lib/bff/csrf";
import { buildForwardHeaders } from "@/lib/bff/backend";

export async function POST(request: NextRequest): Promise<NextResponse> {
  const csrfError = verifySameOrigin(request);
  if (csrfError) {
    return csrfError;
  }

  const body = await request.text();
  const baseUrl = getBackendBaseUrl().replace(/\/+$/, "");
  const headers = buildForwardHeaders(request);
  headers.set("Content-Type", "application/json");

  const tokenRes = await fetch(`${baseUrl}/api/v1/auth/token`, {
    method: "POST",
    headers,
    body,
  });

  const responseText = await tokenRes.text();
  if (!tokenRes.ok) {
    return new NextResponse(responseText, {
      status: tokenRes.status,
      headers: {
        "Content-Type":
          tokenRes.headers.get("content-type") ?? "application/json",
      },
    });
  }

  const tokens = JSON.parse(responseText) as AuthTokenPayload;
  const meRes = await fetch(`${baseUrl}/api/v1/auth/me`, {
    method: "GET",
    headers: buildForwardHeaders(request, tokens.access_token),
  });

  const mePayload = meRes.ok ? await meRes.json() : { authenticated: true };
  const response = NextResponse.json(mePayload, { status: 200 });
  attachAuthCookies(response, tokens);
  return response;
}
