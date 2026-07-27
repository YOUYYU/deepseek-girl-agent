import { describe, expect, it } from "vitest";
import { detectExpression } from "./useSentiment";

describe("detectExpression", () => {
  it.each([
    ["哼，这点小事早就知道了", "smug"],
    ["这个结果不太对，仍然存疑", "skeptical"],
    ["这件事有些棘手，麻烦了", "bitter"],
    ["没想到竟然是这个结果", "surprised"],
    ["让我想想，再梳理一下", "thinking"],
    ["太棒了！！", "excited"],
    ["谢谢，我很喜欢", "happy"],
    ["很抱歉，这有点遗憾", "sad"],
    ["为什么会这样？", "curious"],
    ["这里是查询结果。", "neutral"],
  ] as const)("maps %s to %s", (text, expression) => {
    expect(detectExpression(text)).toBe(expression);
  });
});
