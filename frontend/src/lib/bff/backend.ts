import { NextRequest } from "next/server";
import { getBackendBaseUrl } from "./config";

export function buildForwardHeaders(
  request: NextRequest,
  accessToken?: string
): Headers {
  const headers = new Headers();
  const requestId = request.headers.get("x-request-id") ?? crypto.randomUUID();
  headers.set("X-Request-ID", requestId);

  const traceparent = request.headers.get("traceparent");
  if (traceparent) {
    headers.set("traceparent", traceparent);
  }

  const contentType = request.headers.get("content-type");
  if (contentType) {
    headers.set("Content-Type", contentType);
  }

  if (accessToken) {
    headers.set("Authorization", `Bearer ${accessToken}`);
  }

  return headers;
}

export function buildBackendUrl(pathSegments: string[], search: string): string {
  const base = getBackendBaseUrl().replace(/\/+$/, "");
  const cleanPath = pathSegments.map((s) => encodeURIComponent(s)).join("/");
  return `${base}/api/v1/${cleanPath}${search}`;
}
