import { NextRequest, NextResponse } from "next/server";
import {
  ACCESS_COOKIE_NAME,
  REFRESH_COOKIE_NAME,
  getBackendBaseUrl,
} from "@/lib/bff/config";
import {
  AuthTokenPayload,
  attachAuthCookies,
  clearAuthCookies,
} from "@/lib/bff/cookies";
import { verifySameOrigin } from "@/lib/bff/csrf";
import { buildBackendUrl, buildForwardHeaders } from "@/lib/bff/backend";

async function proxyRequest(
  request: NextRequest,
  context: { params: Promise<{ path: string[] }> }
): Promise<NextResponse> {
  const csrfError = verifySameOrigin(request);
  if (csrfError) {
    return csrfError;
  }

  const { path } = await context.params;
  const targetUrl = buildBackendUrl(path, request.nextUrl.search);
  const accessToken = request.cookies.get(ACCESS_COOKIE_NAME)?.value;
  const refreshToken = request.cookies.get(REFRESH_COOKIE_NAME)?.value;

  const hasBody = !["GET", "HEAD"].includes(request.method.toUpperCase());
  const bodyBuffer = hasBody ? await request.arrayBuffer() : undefined;

  let backendRes = await fetch(targetUrl, {
    method: request.method,
    headers: buildForwardHeaders(request, accessToken),
    body: bodyBuffer,
  });

  let rotatedTokens: AuthTokenPayload | null = null;
  if (backendRes.status === 401 && refreshToken) {
    const baseUrl = getBackendBaseUrl().replace(/\/+$/, "");
    const refreshHeaders = buildForwardHeaders(request);
    refreshHeaders.set("Content-Type", "application/json");
    const refreshRes = await fetch(`${baseUrl}/api/v1/auth/refresh`, {
      method: "POST",
      headers: refreshHeaders,
      body: JSON.stringify({ refresh_token: refreshToken }),
    });

    if (refreshRes.ok) {
      rotatedTokens = (await refreshRes.json()) as AuthTokenPayload;
      backendRes = await fetch(targetUrl, {
        method: request.method,
        headers: buildForwardHeaders(request, rotatedTokens.access_token),
        body: bodyBuffer,
      });
    }
  }

  const payload = await backendRes.arrayBuffer();
  const response = new NextResponse(payload.byteLength > 0 ? payload : null, {
    status: backendRes.status,
  });

  const contentType = backendRes.headers.get("content-type");
  if (contentType) {
    response.headers.set("Content-Type", contentType);
  }
  const requestId = backendRes.headers.get("x-request-id");
  if (requestId) {
    response.headers.set("X-Request-ID", requestId);
  }

  if (rotatedTokens) {
    attachAuthCookies(response, rotatedTokens);
  } else if (backendRes.status === 401) {
    clearAuthCookies(response);
  }

  return response;
}

export async function GET(
  req: NextRequest,
  ctx: { params: Promise<{ path: string[] }> }
): Promise<NextResponse> {
  return proxyRequest(req, ctx);
}

export async function POST(
  req: NextRequest,
  ctx: { params: Promise<{ path: string[] }> }
): Promise<NextResponse> {
  return proxyRequest(req, ctx);
}

export async function PUT(
  req: NextRequest,
  ctx: { params: Promise<{ path: string[] }> }
): Promise<NextResponse> {
  return proxyRequest(req, ctx);
}

export async function PATCH(
  req: NextRequest,
  ctx: { params: Promise<{ path: string[] }> }
): Promise<NextResponse> {
  return proxyRequest(req, ctx);
}

export async function DELETE(
  req: NextRequest,
  ctx: { params: Promise<{ path: string[] }> }
): Promise<NextResponse> {
  return proxyRequest(req, ctx);
}
