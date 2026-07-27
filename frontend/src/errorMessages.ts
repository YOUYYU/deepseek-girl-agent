const API_ERROR_MESSAGES: Record<string, string> = {
  INVALID_USERNAME: "用户名只能包含 3-32 个小写字母、数字或下划线。",
  WEAK_PASSWORD: "密码长度必须为 8-128 个字符。",
  USERNAME_TAKEN: "这个用户名已被占用。",
  REGISTRATION_CAPACITY_REACHED: "当前注册名额已满，请稍后再试。",
  INVALID_CREDENTIALS: "用户名或密码不正确。",
  AUTHENTICATION_REQUIRED: "登录状态已失效，请重新登录。",
  INVALID_ACCESS_TOKEN: "登录状态已失效，请重新登录。",
  INVALID_REFRESH_TOKEN: "登录状态已失效，请重新登录。",
  RATE_LIMITED: "请求过于频繁，请稍后再试。",
  RATE_LIMIT_UNAVAILABLE: "请求保护服务暂时不可用，请稍后再试。",
  INVALID_ORIGIN: "当前访问地址不在允许范围内。",
  VALIDATION_ERROR: "提交的内容格式不正确。",
  API_KEY_REQUIRED: "请先配置 DeepSeek API Key。",
  INVALID_API_KEY: "API Key 格式不正确。",
  API_KEY_DECRYPTION_FAILED: "已保存的 API Key 暂时无法读取。",
  MODEL_NOT_ALLOWED: "请选择服务端允许的模型。",
  DEEPSEEK_KEY_REJECTED: "DeepSeek 拒绝了这个 API Key，请检查后重新保存。",
  DEEPSEEK_BALANCE_REQUIRED: "DeepSeek 账户余额不足。",
  DEEPSEEK_RATE_LIMITED: "DeepSeek 请求过于频繁，请稍后再试。",
  DEEPSEEK_REQUEST_REJECTED: "DeepSeek 拒绝了本次请求。",
  DEEPSEEK_REQUEST_FAILED: "DeepSeek 请求失败，请稍后重试。",
  DEEPSEEK_UNAVAILABLE: "暂时无法连接 DeepSeek，请稍后重试。",
  INVALID_MESSAGE: "消息为空或长度超出限制。",
  REQUEST_ALREADY_RUNNING: "这条请求仍在处理中。",
  CHAT_ALREADY_RUNNING: "请等待当前对话完成。",
  CHAT_CAPACITY_REACHED: "当前对话服务繁忙，请稍后重试。",
  CHAT_LOCK_UNAVAILABLE: "对话保护服务暂时不可用，请稍后重试。",
  EMPTY_MODEL_RESPONSE: "模型没有返回可显示的内容。",
  STREAM_INTERRUPTED: "回复流意外中断，请使用同一请求重试。",
  INTERNAL_ERROR: "请求暂时无法完成，请稍后重试。",
};

export function resolveApiErrorMessage(
  code: string | undefined,
  serverMessage: string | undefined,
  fallback: string,
) {
  if (code && API_ERROR_MESSAGES[code]) return API_ERROR_MESSAGES[code];
  return serverMessage?.trim() || fallback;
}
