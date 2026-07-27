import { useEffect } from "react";
import { refreshSession } from "./api";
import { LoginPage } from "./pages/LoginPage";
import { MainPage } from "./pages/MainPage";
import { useAuthStore } from "./stores/authStore";

function BootScreen() {
  return (
    <main className="boot-screen">
      <div className="pixel-loader" aria-hidden="true">
        <span />
        <span />
        <span />
      </div>
      <p>正在接入深海频道...</p>
    </main>
  );
}

export default function App() {
  const setSession = useAuthStore((state) => state.setSession);
  const finishBootstrap = useAuthStore((state) => state.finishBootstrap);
  const bootstrapping = useAuthStore((state) => state.bootstrapping);
  const accessToken = useAuthStore((state) => state.accessToken);
  const user = useAuthStore((state) => state.user);
  const authenticated = Boolean(accessToken && user);

  useEffect(() => {
    let active = true;
    let bootstrapError = "";
    void refreshSession()
      .then((session) => {
        if (active && session) setSession(session);
      })
      .catch((cause) => {
        if (!active) return;
        bootstrapError =
          cause instanceof Error ? cause.message : "服务暂时无法连接。";
      })
      .finally(() => {
        if (active) finishBootstrap(bootstrapError);
      });
    return () => {
      active = false;
    };
  }, [finishBootstrap, setSession]);

  useEffect(() => {
    if (bootstrapping) return;
    const target = authenticated ? "/" : "/login";
    if (window.location.pathname !== target) {
      window.history.replaceState(null, "", target);
    }
  }, [authenticated, bootstrapping]);

  if (bootstrapping) return <BootScreen />;
  return authenticated ? <MainPage /> : <LoginPage />;
}
