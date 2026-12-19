export const ACCESS_COOKIE_NAME = "cm_access_token";
export const REFRESH_COOKIE_NAME = "cm_refresh_token";

export function getBackendBaseUrl(): string {
  return process.env.BACKEND_INTERNAL_URL || "http://127.0.0.1:8000";
}

export function isSecureCookieContext(): boolean {
  const appUrl = process.env.NEXT_PUBLIC_APP_URL ?? "";
  return appUrl.startsWith("https://");
}
