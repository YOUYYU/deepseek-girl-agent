import { expect, test } from "@playwright/test";
import { installApi } from "./mockApi";

test.describe("README screenshots", () => {
  test.describe.configure({ mode: "serial" });
  test.skip(
    process.env.README_SCREENSHOTS !== "1",
    "Set README_SCREENSHOTS=1 to refresh committed documentation images.",
  );

  test("desktop long reply", async ({ page }) => {
    await page.setViewportSize({ width: 1280, height: 720 });
    await installApi(page);
    await page.goto("/");
    await expect(page.locator(".comic-bubble.expanded")).toBeVisible();
    await expect(page.locator(".avatar-canvas")).toHaveAttribute(
      "data-avatar-ready",
      "true",
    );
    await page.locator(".avatar-canvas canvas").screenshot();
    await page.screenshot({
      path: "../docs/screenshots/desktop-long-reply.png",
      animations: "disabled",
    });
  });

  test("context and preset settings", async ({ page }) => {
    await page.setViewportSize({ width: 1280, height: 720 });
    await installApi(page, { longHistory: false });
    await page.goto("/");
    await expect(page.locator(".avatar-canvas")).toHaveAttribute(
      "data-avatar-ready",
      "true",
    );
    await page.getByRole("button", { name: "设置", exact: true }).click();
    const settings = page.getByRole("dialog", { name: "频道设置" });
    await settings.getByRole("button", { name: "上下文", exact: true }).click();
    await expect(
      settings.getByRole("heading", { name: "上下文策略" }),
    ).toBeVisible();
    await page.screenshot({
      path: "../docs/screenshots/settings-context-presets.png",
      animations: "disabled",
    });
  });

  test("mobile peek layout", async ({ page }) => {
    await page.setViewportSize({ width: 390, height: 844 });
    await installApi(page, { longHistory: false });
    await page.goto("/");
    await expect(page.locator(".dialogue-stage.peek")).toBeVisible();
    await expect(page.locator(".avatar-canvas")).toHaveAttribute(
      "data-avatar-ready",
      "true",
    );
    await expect(page.locator(".comic-bubble")).toHaveAttribute(
      "data-pointer-direction",
      "top-left",
    );
    await page.screenshot({
      path: "../docs/screenshots/mobile-peek.png",
      animations: "disabled",
    });
  });
});
