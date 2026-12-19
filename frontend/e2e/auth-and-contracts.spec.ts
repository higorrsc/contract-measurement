import { expect, test } from "@playwright/test";

test.describe("Auth, RBAC & Contract Health", () => {
  test("logs in as OPERATOR, views contract health & cost center tree, and blocks /admin", async ({
    page,
  }) => {
    await page.goto("/login");
    await page.getByLabel("Email").fill("operator@e2e.local");
    await page.getByLabel("Password").fill("E2ePassword123!");
    await page.getByRole("button", { name: "Sign in" }).click();

    await expect(page).toHaveURL(/\/contracts/);
    await expect(page.getByText("CT-2026-001")).toBeVisible();
    await expect(page.getByText("Acme Engineering Ltd")).toBeVisible();
    await expect(page.getByText("CC-100").and(page.locator(":visible")).first()).toBeVisible();
    await expect(page.getByText("CC-110").and(page.locator(":visible")).first()).toBeVisible();

    await page.goto("/admin/suppliers");
    await expect(page.getByText("Access Denied (403)")).toBeVisible();
  });
});
