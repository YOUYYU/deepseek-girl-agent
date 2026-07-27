import { describe, expect, it } from "vitest";
import { parseServerEvent } from "./sse";

describe("parseServerEvent", () => {
  it("parses named events and JSON data", () => {
    expect(parseServerEvent('event: token\ndata: {"content":"鲸"}')).toEqual({
      event: "token",
      data: { content: "鲸" },
    });
  });

  it("joins multiline data and ignores heartbeat comments", () => {
    expect(
      parseServerEvent(
        ': keepalive\nevent: meta\ndata: {"request_id":\ndata: "request-1"}',
      ),
    ).toEqual({ event: "meta", data: { request_id: "request-1" } });
  });

  it("uses the message event by default", () => {
    expect(parseServerEvent('data: {"ok":true}')).toEqual({
      event: "message",
      data: { ok: true },
    });
  });

  it("rejects missing, malformed, and scalar data", () => {
    expect(parseServerEvent(": keepalive")).toBeNull();
    expect(parseServerEvent("data: nope")).toBeNull();
    expect(parseServerEvent("data: 42")).toBeNull();
  });
});
