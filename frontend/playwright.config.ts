import { defineConfig, devices } from "@playwright/test";

const E2E_DATABASE_URL =
  process.env.E2E_DATABASE_URL ??
  "postgresql+asyncpg://contract_user:change_me_postgres_password@127.0.0.1:5432/contract_measurement_e2e";

export default defineConfig({
  testDir: "./e2e",
  fullyParallel: false,
  workers: 1,
  retries: process.env.CI ? 1 : 0,
  reporter: "list",
  use: {
    baseURL: "http://127.0.0.1:3000",
    trace: "on-first-retry",
  },
  projects: [
    {
      name: "desktop",
      use: {
        ...devices["Desktop Chrome"],
        viewport: { width: 1280, height: 720 },
      },
    },
    {
      name: "mobile",
      use: {
        ...devices["Pixel 5"],
        viewport: { width: 390, height: 844 },
      },
    },
  ],
  webServer: [
    {
      command:
        "cd ../backend && uv run python -m src.infrastructure.seed_e2e && uv run uvicorn src.main:app --host 127.0.0.1 --port 8000",
      url: "http://127.0.0.1:8000/health/ready",
      reuseExistingServer: !process.env.CI,
      env: {
        DATABASE_URL: E2E_DATABASE_URL,
        E2E_DATABASE_URL,
        JWT_SECRET_KEY: "e2e_jwt_secret_key_at_least_32_bytes_long",
      },
    },
    {
      command: "npm run dev -- --hostname 127.0.0.1 --port 3000",
      url: "http://127.0.0.1:3000/login",
      reuseExistingServer: !process.env.CI,
      env: {
        NEXT_PUBLIC_APP_URL: "http://127.0.0.1:3000",
        BACKEND_INTERNAL_URL: "http://127.0.0.1:8000",
        SESSION_COOKIE_SECRET: "e2e_session_cookie_secret_32_bytes_long",
      },
    },
  ],
});
