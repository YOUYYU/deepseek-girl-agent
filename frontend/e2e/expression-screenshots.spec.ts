import { expect, test } from "@playwright/test";
import { PIXEL_EXPRESSIONS } from "../src/components/avatar/PixelDsChan";
import { installApi } from "./mockApi";

test("capture the complete expression gallery", async ({ page }) => {
  test.skip(
    process.env.EXPRESSION_SCREENSHOTS !== "1",
    "Set EXPRESSION_SCREENSHOTS=1 to refresh the expression gallery.",
  );

  await page.setViewportSize({ width: 1280, height: 720 });
  await installApi(page, { longHistory: false });
  const captures: Array<{ expression: string; png: string }> = [];

  for (const expression of PIXEL_EXPRESSIONS) {
    await page.goto(`/?expression=${expression}`);
    const avatar = page.locator(".avatar-canvas");
    await expect(avatar).toHaveAttribute("data-avatar-ready", "true");
    await expect(avatar).toHaveAttribute("data-avatar-renderer", "pixi");
    await expect(avatar).toHaveAttribute("data-expression", expression);
    await page.locator(".comic-bubble").evaluate((element) => {
      (element as HTMLElement).style.visibility = "hidden";
    });
    const bounds = await avatar.boundingBox();
    expect(bounds).not.toBeNull();
    captures.push({
      expression,
      png: (
        await page.screenshot({
          clip: {
            x: (bounds?.x ?? 0) + (bounds?.width ?? 0) * 0.34,
            y: (bounds?.y ?? 0) + (bounds?.height ?? 0) * 0.1,
            width: (bounds?.width ?? 0) * 0.32,
            height: (bounds?.height ?? 0) * 0.46,
          },
        })
      ).toString("base64"),
    });
  }

  await page.setViewportSize({ width: 1200, height: 1420 });
  await page.setContent(`
    <style>
      * { box-sizing: border-box; }
      body { margin: 0; padding: 24px; color: #f9f4e7; background: #06151a; font-family: Arial, sans-serif; }
      h1 { margin: 0 0 18px; font-size: 28px; letter-spacing: 0; }
      main { display: grid; grid-template-columns: repeat(3, 1fr); gap: 12px; }
      figure { margin: 0; border: 2px solid #2b535d; background: #0d252c; }
      img { display: block; width: 100%; aspect-ratio: 1 / 1; object-fit: cover; object-position: center; image-rendering: pixelated; }
      figcaption { padding: 9px 12px; border-top: 2px solid #2b535d; color: #06151a; background: #f3d34a; font-size: 15px; font-weight: 700; }
    </style>
    <h1>DS酱 / Expression Gallery</h1>
    <main>
      ${captures
        .map(
          ({ expression, png }) =>
            `<figure><img src="data:image/png;base64,${png}" alt="${expression}"><figcaption>${expression}</figcaption></figure>`,
        )
        .join("")}
    </main>
  `);
  await page.screenshot({
    path: "../docs/screenshots/expression-gallery.png",
    fullPage: true,
  });
});
