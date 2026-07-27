import { useCallback, useEffect, useRef, useState } from "react";
import { authorizedFetch, readApiError } from "../api";
import { resolveApiErrorMessage } from "../errorMessages";
import { parseServerEvent } from "../sse";
import { useChatStore } from "../stores/chatStore";

type Typewriter = {
  enqueue: (requestId: string, text: string) => Promise<void>;
  flush: () => Promise<void>;
  clear: () => void;
};

export type FailedRequest = {
  requestId: string;
  conversationId: string;
  message: string;
} | null;

export function useChatStream(typewriter: Typewriter) {
  const { enqueue, flush, clear } = typewriter;
  const controllerRef = useRef<AbortController | null>(null);
  const [error, setError] = useState("");
  const [contextNotice, setContextNotice] = useState("");
  const [failedRequest, setFailedRequest] = useState<FailedRequest>(null);

  useEffect(
    () => () => {
      controllerRef.current?.abort();
      clear();
    },
    [clear],
  );

  const send = useCallback(
    async (
      message: string,
      requestId: string = crypto.randomUUID(),
      conversationId: string | null = useChatStore.getState()
        .activeConversationId,
    ) => {
      const normalized = message.trim();
      if (!normalized || !conversationId || useChatStore.getState().isStreaming)
        return false;

      setError("");
      setContextNotice("");
      setFailedRequest(null);
      useChatStore.getState().startRequest(requestId, normalized);
      const controller = new AbortController();
      controllerRef.current = controller;
      let receivedDone = false;

      try {
        const response = await authorizedFetch("/api/chat/stream", {
          method: "POST",
          signal: controller.signal,
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            conversation_id: conversationId,
            message: normalized,
            request_id: requestId,
          }),
        });
        if (!response.ok) throw new Error(await readApiError(response));
        if (!response.body) throw new Error("回复流不可用，请稍后重试。");

        const reader = response.body.getReader();
        const decoder = new TextDecoder();
        let buffer = "";
        while (true) {
          const result = await reader.read();
          buffer += decoder.decode(result.value, { stream: !result.done });
          buffer = buffer.replaceAll("\r\n", "\n");
          let boundary = buffer.indexOf("\n\n");
          while (boundary >= 0) {
            const block = buffer.slice(0, boundary);
            buffer = buffer.slice(boundary + 2);
            const event = parseServerEvent(block);
            if (event?.event === "meta") {
              const eventRequestId = event.data.request_id;
              if (eventRequestId !== requestId) {
                throw new Error("回复标识不匹配，已停止当前请求。");
              }
            }
            if (event?.event === "token") {
              const content = event.data.content;
              if (typeof content === "string") {
                await enqueue(requestId, content);
              }
            }
            if (event?.event === "context_notice") {
              const trimmedMessages = event.data.trimmed_messages;
              if (typeof trimmedMessages === "number" && trimmedMessages > 0) {
                setContextNotice(
                  `本次模型输入临时省略了最早的 ${trimmedMessages} 条消息；数据库历史未删除。`,
                );
              }
            }
            if (event?.event === "done") receivedDone = true;
            if (event?.event === "error") {
              const code = event.data.code;
              const message = event.data.message;
              throw new Error(
                resolveApiErrorMessage(
                  typeof code === "string" ? code : undefined,
                  typeof message === "string" ? message : undefined,
                  "回复中断，请显式重试。",
                ),
              );
            }
            boundary = buffer.indexOf("\n\n");
          }
          if (result.done) break;
        }
        if (!receivedDone) throw new Error("连接提前断开，请重试这条消息。");
        await flush();
        useChatStore.getState().finishRequest(requestId);
        return true;
      } catch (cause) {
        clear();
        useChatStore.getState().failRequest(requestId);
        const messageText =
          cause instanceof DOMException && cause.name === "AbortError"
            ? "请求已取消。"
            : cause instanceof Error
              ? cause.message
              : "消息发送失败。";
        setError(messageText);
        setFailedRequest({ requestId, conversationId, message: normalized });
        return false;
      } finally {
        controllerRef.current = null;
      }
    },
    [clear, enqueue, flush],
  );

  const cancel = useCallback(() => controllerRef.current?.abort(), []);

  return { send, cancel, error, contextNotice, failedRequest };
}
