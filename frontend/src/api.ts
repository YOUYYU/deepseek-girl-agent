import { resolveApiErrorMessage } from "./errorMessages";
import { useAuthStore } from "./stores/authStore";
import type { AuthResponse, User } from "./types";

type ApiErrorBody = {
  error?: {
    code?: string;
    message?: string;
  };
};

let refreshInFlight: Promise<AuthResponse | null> | null = null;

export async function readApiError(response: Response): Promise<string> {
  const fallback = `请求失败（${response.status}）。`;
  try {
    const body = (await response.json()) as ApiErrorBody;
    return resolveApiErrorMessage(
      body.error?.code,
      body.error?.message,
      fallback,
    );
  } catch {
    return fallback;
  }
}

export function refreshSession(): Promise<AuthResponse | null> {
  if (refreshInFlight) return refreshInFlight;
  refreshInFlight = fetch("/api/auth/refresh", {
    method: "POST",
    credentials: "include",
  })
    .then(async (response) => {
      if (response.status === 401) return null;
      if (!response.ok) throw new Error(await readApiError(response));
      const session = (await response.json()) as AuthResponse;
      const me = await fetch("/api/auth/me", {
        credentials: "include",
        headers: { Authorization: `Bearer ${session.access_token}` },
      });
      if (!me.ok) throw new Error(await readApiError(me));
      return { ...session, user: (await me.json()) as User };
    })
    .finally(() => {
      refreshInFlight = null;
    });
  return refreshInFlight;
}

function mergeHeaders(token: string | null, headers?: HeadersInit): Headers {
  const result = new Headers(headers);
  if (token) result.set("Authorization", `Bearer ${token}`);
  return result;
}

export async function authorizedFetch(
  path: string,
  init: RequestInit = {},
): Promise<Response> {
  const send = (token: string | null) =>
    fetch(path, {
      ...init,
      credentials: "include",
      headers: mergeHeaders(token, init.headers),
    });

  let response = await send(useAuthStore.getState().accessToken);
  if (response.status !== 401) return response;

  const session = await refreshSession();
  if (!session) {
    useAuthStore.getState().clearSession();
    return response;
  }
  useAuthStore.getState().setSession(session);
  response = await send(session.access_token);
  return response;
}
