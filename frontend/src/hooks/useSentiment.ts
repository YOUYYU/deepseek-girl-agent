import type { PixelExpression } from "../components/avatar/PixelDsChan";

const RULES: Array<[PixelExpression, RegExp]> = [
  ["smug", /哼|这点小事|小菜一碟|果然|早就知道|轻轻松松|as expected|too easy/i],
  [
    "skeptical",
    /真的吗|不太对|可疑|怀疑|确定吗|未必|存疑|suspicious|really\?/i,
  ],
  ["bitter", /难办|棘手|头疼|麻烦了|苦涩|糟糕|难受|rough|tricky/i],
  ["surprised", /竟然|没想到|意外|原来如此|居然|wow|unexpected/i],
  ["thinking", /让我想想|分析一下|梳理一下|推理一下|思考一下|let me think/i],
  ["excited", /太棒|厉害|好耶|!!|！！|excellent|amazing/i],
  ["happy", /哈哈|开心|喜欢|谢谢|高兴|great|glad|love/i],
  ["sad", /难过|可惜|抱歉|呜呜|遗憾|sorry|sad/i],
  ["curious", /为什么|好奇|怎么|[?？]|wonder|why/i],
];

export function detectExpression(text: string): PixelExpression {
  for (const [expression, pattern] of RULES) {
    if (pattern.test(text)) return expression;
  }
  return "neutral";
}
