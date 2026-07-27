import { type FormEvent, useState } from "react";
import { readApiError } from "../api";
import {
  AVATAR_RENDER_REVISION,
  AvatarCanvas,
} from "../components/AvatarCanvas";
import { useAuthStore } from "../stores/authStore";
import type { AuthResponse } from "../types";

type AuthMode = "login" | "register";

export function LoginPage() {
  const startupError = useAuthStore((state) => state.startupError);
  const setSession = useAuthStore((state) => state.setSession);
  const [mode, setMode] = useState<AuthMode>("login");
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const submit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (busy) return;
    if (mode === "register" && password !== confirmPassword) {
      setError("两次输入的密码不一致。");
      return;
    }
    setBusy(true);
    setError("");
    try {
      const response = await fetch(`/api/auth/${mode}`, {
        method: "POST",
        credentials: "include",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ username, password }),
      });
      if (!response.ok) throw new Error(await readApiError(response));
      setSession((await response.json()) as AuthResponse);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "认证失败，请重试。");
    } finally {
      setBusy(false);
    }
  };

  const switchMode = (next: AuthMode) => {
    setMode(next);
    setError("");
    setConfirmPassword("");
  };

  return (
    <main className="auth-screen">
      <div className="pixel-grid" aria-hidden="true" />
      <header className="auth-brand">
        <span className="brand-kicker">WHALE SIGNAL / 01</span>
        <strong>鲸语终端</strong>
      </header>

      <section className="auth-character" aria-label="像素 DS酱角色">
        <AvatarCanvas key={AVATAR_RENDER_REVISION} />
        <div className="character-tag">
          <span>ONLINE</span>
          <strong>DS酱</strong>
        </div>
      </section>

      <section className="auth-console" aria-labelledby="auth-title">
        <div className="mode-tabs">
          <button
            type="button"
            aria-pressed={mode === "login"}
            className={mode === "login" ? "active" : ""}
            disabled={busy}
            onClick={() => switchMode("login")}
          >
            继续会话
          </button>
          <button
            type="button"
            aria-pressed={mode === "register"}
            className={mode === "register" ? "active" : ""}
            disabled={busy}
            onClick={() => switchMode("register")}
          >
            新建档案
          </button>
        </div>

        <form onSubmit={submit}>
          <p className="panel-index">ACCESS CHANNEL</p>
          <h1 id="auth-title">
            {mode === "login" ? "重新连接" : "建立新频道"}
          </h1>
          <label>
            用户名
            <input
              value={username}
              onChange={(event) => setUsername(event.target.value)}
              autoComplete="username"
              minLength={3}
              maxLength={32}
              pattern="[a-zA-Z0-9_]+"
              required
              placeholder="ocean_user"
            />
          </label>
          <label>
            密码
            <input
              type="password"
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              autoComplete={
                mode === "login" ? "current-password" : "new-password"
              }
              minLength={8}
              maxLength={128}
              required
              placeholder="至少 8 个字符"
            />
          </label>
          {mode === "register" && (
            <label>
              确认密码
              <input
                type="password"
                value={confirmPassword}
                onChange={(event) => setConfirmPassword(event.target.value)}
                autoComplete="new-password"
                minLength={8}
                maxLength={128}
                required
              />
            </label>
          )}
          {(error || startupError) && (
            <p className="form-error" role="alert">
              {error || startupError}
            </p>
          )}
          <button className="confirm-button" type="submit" disabled={busy}>
            {busy ? "连接中..." : mode === "login" ? "进入频道" : "创建并进入"}
          </button>
        </form>
        <p className="auth-fine-print">
          不收集邮箱，也不提供密码找回；用户名与密码只用于当前实例登录。
        </p>
      </section>
    </main>
  );
}
