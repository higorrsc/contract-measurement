import { expect, test } from "@playwright/test";

test.describe("Admin Split Routes", () => {
  test("ADMIN navigates /admin redirect, creates supplier, and views cost center & contract pages", async ({
    page,
  }) => {
    await page.goto("/login");
    await page.getByLabel("Email").fill("admin@e2e.local");
    await page.getByLabel("Password").fill("E2ePassword123!");
    await page.getByRole("button", { name: "Sign in" }).click();

    await expect(page).toHaveURL(/\/contracts/);

    await page.goto("/admin");
    await expect(page).toHaveURL(/\/admin\/suppliers/);
    await expect(
      page.getByText("Acme Engineering Ltd").and(page.locator(":visible")).first()
    ).toBeVisible();

    const suffix = Date.now().toString().slice(-6);
    await page.getByLabel("Tax ID (CNPJ/CPF)").fill(`998877${suffix}01`);
    await page.getByLabel("Legal Name").fill(`E2E Supplier ${suffix}`);
    await page.getByRole("button", { name: "Create Supplier" }).click();

    await expect(
      page.getByText(`E2E Supplier ${suffix}`).and(page.locator(":visible")).first()
    ).toBeVisible();

    await page.goto("/admin/cost-centers");
    await expect(
      page.getByText("CC-100").and(page.locator(":visible")).first()
    ).toBeVisible();

    await page.goto("/admin/contracts");
    await expect(
      page.getByText("CT-2026-001").and(page.locator(":visible")).first()
    ).toBeVisible();
  });
});
