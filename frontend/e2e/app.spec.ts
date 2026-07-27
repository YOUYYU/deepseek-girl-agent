import { expect, test } from "@playwright/test";
import { installApi } from "./mockApi";

const viewports = [
  { name: "phone-390", width: 390, height: 844, peek: true },
  { name: "phone-430", width: 430, height: 932, peek: true },
  { name: "compact-landscape", width: 844, height: 390, peek: true },
  { name: "tablet", width: 768, height: 1024, peek: false },
  { name: "desktop", width: 1280, height: 720, peek: false },
] as const;

for (const viewport of viewports) {
  test(`renders ${viewport.name} without clipped core controls`, async ({
    page,
  }) => {
    await page.setViewportSize(viewport);
    await installApi(page, { longHistory: viewport.width >= 1_000 });
    await page.goto("/");

    await expect(page.locator(".game-screen")).toBeVisible();
    await expect(page.getByRole("button", { name: "新会话" })).toBeVisible();
    await expect(page.getByRole("textbox", { name: "消息" })).toBeVisible();
    const starterRow = page.locator(".starter-row");
    const starterBounds = await starterRow.boundingBox();
    expect(starterBounds).not.toBeNull();
    for (const label of [
      "告诉我一个 DeepSeek V4 冷知识",
      "杭州现在天气怎么样？",
      "搜索今天的 AI 新闻",
    ]) {
      const starter = page.getByRole("button", { name: label });
      await expect(starter).toBeVisible();
      const bounds = await starter.boundingBox();
      expect(bounds).not.toBeNull();
      expect(bounds?.x).toBeGreaterThanOrEqual((starterBounds?.x ?? 0) - 1);
      expect((bounds?.x ?? 0) + (bounds?.width ?? 0)).toBeLessThanOrEqual(
        (starterBounds?.x ?? 0) + (starterBounds?.width ?? 0) + 1,
      );
    }
    await expect(page.locator(".character-id strong")).toHaveText("DS酱");
    const characterScene = await page.locator(".character-scene").boundingBox();
    const characterId = await page.locator(".character-id").boundingBox();
    expect(characterScene).not.toBeNull();
    expect(characterId).not.toBeNull();
    expect(characterId?.y).toBeGreaterThanOrEqual((characterScene?.y ?? 0) - 1);
    expect(
      (characterId?.y ?? 0) + (characterId?.height ?? 0),
    ).toBeLessThanOrEqual(
      (characterScene?.y ?? 0) + (characterScene?.height ?? 0) + 1,
    );
    await expect(page.locator(".avatar-canvas")).toHaveAttribute(
      "data-avatar-ready",
      "true",
    );
    await expect(page.locator(".avatar-canvas")).toHaveAttribute(
      "data-expression",
      "success",
    );
    await expect(page.locator(".avatar-canvas canvas")).toBeVisible();
    await expect(page.locator(".dialogue-stage")).toHaveClass(
      viewport.peek ? /peek/ : /dialogue-stage/,
    );
    await expect(page.locator(".comic-bubble")).toHaveAttribute(
      "data-pointer-direction",
      viewport.peek
        ? "top-left"
        : viewport.width <= 980 || viewport.width >= 1_000
          ? "left"
          : "bottom-left",
    );

    const overflow = await page.evaluate(
      () => document.documentElement.scrollWidth - window.innerWidth,
    );
    expect(overflow).toBeLessThanOrEqual(1);
    const composer = await page.locator(".composer-hud").boundingBox();
    expect(composer).not.toBeNull();
    expect(composer?.y).toBeGreaterThanOrEqual(0);
    expect((composer?.y ?? 0) + (composer?.height ?? 0)).toBeLessThanOrEqual(
      viewport.height + 1,
    );
  });
}

test("first-run tutorial exposes V4 controls and the editable no-Emoji prompt", async ({
  page,
}) => {
  await page.setViewportSize({ width: 1280, height: 720 });
  await installApi(page, { onboarding: false, longHistory: false });
  await page.goto("/");

  const dialog = page.getByRole("dialog", { name: "连接模型" });
  await expect(dialog).toBeVisible();
  await expect(dialog).toContainText("上下文 1,000,000");
  await expect(dialog).not.toContainText("Emoji 开关");
  await page.getByRole("button", { name: /下一步/ }).click();
  await expect(
    page.getByRole("heading", { name: "上下文", exact: true }),
  ).toBeVisible();
  await expect(page.getByRole("button", { name: /长记忆/ })).toBeVisible();
  await page.getByRole("button", { name: /下一步/ }).click();
  await expect(page.getByRole("heading", { name: "角色提示词" })).toBeVisible();
  await expect(page.getByLabel("主提示词")).toHaveValue(/回复中不要使用 Emoji/);
});

test("settings expose all five sections and preserve the long-reply stage", async ({
  page,
}) => {
  await page.setViewportSize({ width: 1280, height: 720 });
  await installApi(page);
  await page.goto("/");
  await page.getByRole("button", { name: /切换模型，当前/ }).click();

  const settings = page.getByRole("dialog", { name: "频道设置" });
  await expect(settings).toBeVisible();
  for (const name of ["模型", "上下文", "角色预设", "界面", "数据控制"]) {
    await expect(
      settings.getByRole("button", { name, exact: true }),
    ).toBeVisible();
  }
  await settings.getByRole("button", { name: "上下文", exact: true }).click();
  await expect(
    settings.getByText("DeepSeek V4：1M 上下文", { exact: false }),
  ).toBeVisible();
  await settings.getByRole("button", { name: "角色预设", exact: true }).click();
  await expect(settings.getByLabel("主提示词")).toHaveValue(/不要使用 Emoji/);
});

test("keeps the avatar visible when canvas rendering is unavailable", async ({
  page,
}) => {
  await page.addInitScript(() => {
    Object.defineProperty(HTMLCanvasElement.prototype, "getContext", {
      configurable: true,
      value: () => null,
    });
  });
  await page.setViewportSize({ width: 1280, height: 720 });
  await installApi(page, {
    longHistory: false,
    assistantReply: "这个结论不太对，我对它仍然存疑。",
  });
  await page.goto("/");

  await expect(page.locator(".avatar-canvas")).toHaveAttribute(
    "data-avatar-renderer",
    "dom",
  );
  await expect(page.locator(".avatar-fallback-body")).toBeVisible();
  await expect(page.locator(".avatar-fallback-eye-left")).toHaveCSS(
    "background-color",
    "rgb(255, 255, 255)",
  );
  await expect(page.locator(".avatar-canvas")).toHaveAttribute(
    "data-expression",
    "skeptical",
  );
  await expect(page.locator(".avatar-fallback")).toHaveAttribute(
    "data-expression",
    "skeptical",
  );
});

test("keeps curious and excited visually distinct in the DOM fallback", async ({
  page,
}) => {
  await page.addInitScript(() => {
    Object.defineProperty(HTMLCanvasElement.prototype, "getContext", {
      configurable: true,
      value: () => null,
    });
  });
  await page.setViewportSize({ width: 1280, height: 720 });
  await installApi(page, { longHistory: false });

  await page.goto("/?expression=excited");
  const fallback = page.locator(".avatar-fallback");
  await expect(fallback).toHaveAttribute("data-expression", "excited");
  await expect(page.locator(".avatar-fallback-sparkle")).toHaveCSS(
    "display",
    "block",
  );
  const excitedMouthWidth = await page
    .locator(".avatar-fallback-mouth")
    .evaluate((element) => element.getBoundingClientRect().width);

  await page.goto("/?expression=curious");
  await expect(fallback).toHaveAttribute("data-expression", "curious");
  await expect(page.locator(".avatar-fallback-sparkle")).toHaveCSS(
    "display",
    "none",
  );
  const curiousMouthWidth = await page
    .locator(".avatar-fallback-mouth")
    .evaluate((element) => element.getBoundingClientRect().width);
  expect(curiousMouthWidth).toBeLessThan(excitedMouthWidth * 0.6);
  await expect(fallback).not.toHaveCSS("transform", "none");
});

test("keeps happy, excited, and success distinct in the DOM fallback", async ({
  page,
}) => {
  await page.addInitScript(() => {
    Object.defineProperty(HTMLCanvasElement.prototype, "getContext", {
      configurable: true,
      value: () => null,
    });
  });
  await page.setViewportSize({ width: 1280, height: 720 });
  await installApi(page, { longHistory: false });

  await page.goto("/?expression=happy");
  const fallback = page.locator(".avatar-fallback");
  const eye = page.locator(".avatar-fallback-eye-left");
  const mouth = page.locator(".avatar-fallback-mouth");
  await expect(fallback).toHaveAttribute("data-expression", "happy");
  const happyEyeHeight = await eye.evaluate(
    (element) => element.getBoundingClientRect().height,
  );
  const happyMouthWidth = await mouth.evaluate(
    (element) => element.getBoundingClientRect().width,
  );

  await page.goto("/?expression=excited");
  await expect(fallback).toHaveAttribute("data-expression", "excited");
  await expect(page.locator(".avatar-fallback-sparkle")).toHaveCSS(
    "display",
    "block",
  );
  const excitedEyeHeight = await eye.evaluate(
    (element) => element.getBoundingClientRect().height,
  );
  const excitedMouthWidth = await mouth.evaluate(
    (element) => element.getBoundingClientRect().width,
  );
  await expect(mouth).toHaveCSS("background-color", "rgb(19, 20, 36)");
  expect(excitedEyeHeight).toBeGreaterThan(happyEyeHeight * 1.15);
  expect(excitedMouthWidth).toBeGreaterThan(happyMouthWidth * 1.2);

  await page.goto("/?expression=success");
  await expect(fallback).toHaveAttribute("data-expression", "success");
  await expect(page.locator(".avatar-fallback-sparkle")).toHaveCSS(
    "display",
    "none",
  );
  await expect(eye).toHaveCSS("background-color", "rgb(255, 255, 255)");
  const successEyeMark = await eye.evaluate(
    (element) => getComputedStyle(element, "::before").content,
  );
  const successEyeHeight = await eye.evaluate(
    (element) => element.getBoundingClientRect().height,
  );
  await expect(eye.locator("i")).toHaveCSS("display", "block");
  const successMouthWidth = await mouth.evaluate(
    (element) => element.getBoundingClientRect().width,
  );
  expect(successEyeMark).toBe("none");
  expect(successEyeHeight).toBeGreaterThan(happyEyeHeight * 1.05);
  expect(successEyeHeight).toBeLessThan(excitedEyeHeight * 0.95);
  expect(successMouthWidth).toBeLessThan(excitedMouthWidth * 0.8);
});

test("renders different Pixi frames for happy, excited, curious, and success", async ({
  page,
}) => {
  await page.addInitScript(() => {
    window.localStorage.setItem("whale-reduced-motion", "true");
  });
  await page.setViewportSize({ width: 1280, height: 720 });
  await installApi(page, { longHistory: false });

  await page.goto("/?expression=happy");
  const avatar = page.locator(".avatar-canvas");
  await expect(avatar).toHaveAttribute("data-avatar-renderer", "pixi");
  await expect(avatar).toHaveAttribute("data-expression", "happy");
  const happy = await avatar.screenshot();

  await page.goto("/?expression=excited");
  await expect(avatar).toHaveAttribute("data-expression", "excited");
  const excited = await avatar.screenshot();

  await page.goto("/?expression=curious");
  await expect(avatar).toHaveAttribute("data-expression", "curious");
  const curious = await avatar.screenshot();
  await page.goto("/?expression=success");
  await expect(avatar).toHaveAttribute("data-expression", "success");
  const success = await avatar.screenshot();
  expect(happy.equals(excited)).toBe(false);
  expect(curious.equals(excited)).toBe(false);
  expect(success.equals(happy)).toBe(false);
  expect(success.equals(excited)).toBe(false);
});

test("selects the smug differential expression from reply copy", async ({
  page,
}) => {
  await page.setViewportSize({ width: 1280, height: 720 });
  await installApi(page, {
    assistantReply: "哼，这点小事果然轻轻松松。",
  });
  await page.goto("/");

  await expect(page.locator(".avatar-canvas")).toHaveAttribute(
    "data-expression",
    "smug",
  );
});

test("selects the bitter differential expression from reply copy", async ({
  page,
}) => {
  await page.setViewportSize({ width: 1280, height: 720 });
  await installApi(page, {
    assistantReply: "这件事确实有些棘手，处理起来很麻烦。",
  });
  await page.goto("/");

  await expect(page.locator(".avatar-canvas")).toHaveAttribute(
    "data-expression",
    "bitter",
  );
});
