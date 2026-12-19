import { expect, test } from "@playwright/test";

test.describe("Bulletin Lifecycle", () => {
  test("OPERATOR creates and submits a draft, APPROVER approves and completes it", async ({
    page,
  }) => {
    const bulletinCode = `BM-E2E-${Date.now().toString().slice(-5)}`;

    // 1. OPERATOR creates & submits draft
    await page.goto("/login");
    await page.getByLabel("Email").fill("operator@e2e.local");
    await page.getByLabel("Password").fill("E2ePassword123!");
    await page.getByRole("button", { name: "Sign in" }).click();
    await expect(page).toHaveURL(/\/contracts/);

    await page.goto("/bulletins");
    await page.getByLabel("Bulletin Number").fill(bulletinCode);
    await page.getByLabel("Total Amount").fill("2500.00");

    // Select cost center CC-111
    await page.getByLabel("Cost center row 1").click();
    await page.getByRole("option", { name: /CC-111/ }).click();

    await page.getByRole("button", { name: "Create Draft" }).click();
    await expect(
      page.getByText(bulletinCode).and(page.locator(":visible")).first()
    ).toBeVisible();

    // Submit the created draft
    await page.getByRole("button", { name: "Submit" }).and(page.locator(":visible")).first().click();
    await expect(
      page.getByText("SUBMITTED").and(page.locator(":visible")).first()
    ).toBeVisible();

    // 2. Sign out and sign in as APPROVER
    const signOutBtn = page.getByRole("button", { name: "Sign out" });
    if (await signOutBtn.isVisible()) {
      await signOutBtn.click();
    } else {
      await page.getByRole("button", { name: "Open navigation menu" }).click();
      await page.getByRole("button", { name: "Sign out" }).click();
    }

    await expect(page).toHaveURL(/\/login/);
    await page.getByLabel("Email").fill("approver@e2e.local");
    await page.getByLabel("Password").fill("E2ePassword123!");
    await page.getByRole("button", { name: "Sign in" }).click();
    await expect(page).toHaveURL(/\/contracts/);

    await page.goto("/approvals");
    await expect(
      page.getByText(bulletinCode).and(page.locator(":visible")).first()
    ).toBeVisible();

    await page.getByRole("button", { name: "Approve" }).and(page.locator(":visible")).first().click();
    await expect(
      page.getByRole("button", { name: "Complete" }).and(page.locator(":visible")).first()
    ).toBeVisible();

    await page.getByRole("button", { name: "Complete" }).and(page.locator(":visible")).first().click();
    await page.getByLabel("Fiscal Invoice Number").fill(`NF-${Date.now().toString().slice(-5)}`);
    await page.getByRole("button", { name: "Confirm Complete" }).click();

    await expect(page.getByText(bulletinCode)).toHaveCount(0);
  });
});
