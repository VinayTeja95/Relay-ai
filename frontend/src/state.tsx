import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useRef,
  useState,
  type ReactNode,
} from "react";
import { api } from "./api";

const POLL_MS = 20_000;

interface AppState {
  /** Goes up whenever data may have changed; useData refetches when it does. */
  version: number;
  refresh: () => void;
  notify: (message: string, tone?: "ok" | "error") => void;
}

const AppContext = createContext<AppState | null>(null);

export function useApp(): AppState {
  const state = useContext(AppContext);
  if (!state) throw new Error("useApp needs AppProvider");
  return state;
}

export function AppProvider({ children }: { children: ReactNode }) {
  const [version, setVersion] = useState(0);
  const [toast, setToast] = useState<{ message: string; tone: "ok" | "error" } | null>(null);
  const refresh = useCallback(() => setVersion((v) => v + 1), []);
  const notify = useCallback(
    (message: string, tone: "ok" | "error" = "ok") => setToast({ message, tone }),
    [],
  );

  // Polling only reads local data. It never triggers an analysis or a draft.
  useEffect(() => {
    const timer = setInterval(() => {
      if (!document.hidden) refresh();
    }, POLL_MS);
    return () => clearInterval(timer);
  }, [refresh]);

  useEffect(() => {
    if (!toast) return;
    const timer = setTimeout(() => setToast(null), 5000);
    return () => clearTimeout(timer);
  }, [toast]);

  return (
    <AppContext.Provider value={{ version, refresh, notify }}>
      {children}
      <div className="toast-area" role="status" aria-live="polite">
        {toast && <div className={`toast ${toast.tone}`}>{toast.message}</div>}
      </div>
    </AppContext.Provider>
  );
}

/** True when a real model is in use, so actions that reach it can say so. */
export function useUsesAI(): boolean {
  return useData("settings", api.settings).data?.provider_is_ai ?? false;
}

/** Loads data for `key` and reloads on refresh. Old data stays visible while reloading. */
export function useData<T>(key: string, load: () => Promise<T>, keepPrevious = false) {
  const { version } = useApp();
  const [state, setState] = useState<{ key: string; data?: T; error?: string }>({ key });
  const loadRef = useRef(load);
  loadRef.current = load;
  useEffect(() => {
    let current = true; // ignore a slow answer to an outdated question
    loadRef
      .current()
      .then((data) => current && setState({ key, data }))
      .catch(
        (error: Error) =>
          current &&
          setState((old) => ({
            key,
            data: old.key === key ? old.data : undefined,
            error: error.message,
          })),
      );
    return () => {
      current = false;
    };
  }, [key, version]);
  if (state.key === key) return { data: state.data, error: state.error };
  // A filtered list keeps showing its last result while the next one loads.
  return keepPrevious ? { data: state.data } : {};
}

/** Runs one action at a time: disables buttons while busy, reports errors, then refreshes. */
export function useAction() {
  const { notify, refresh } = useApp();
  const [busy, setBusy] = useState(false);
  const running = useRef(false);
  async function run(action: () => Promise<void>) {
    if (running.current) return;
    running.current = true;
    setBusy(true);
    try {
      await action();
    } catch (error) {
      notify((error as Error).message, "error");
    } finally {
      running.current = false;
      setBusy(false);
      refresh();
    }
  }
  return { busy, run };
}

/** The address is the part after "#", e.g. #/inbox/123 -> ["inbox", "123"]. */
export function useRoute(): string[] {
  const read = () => window.location.hash.replace(/^#\/?/, "").split("/").filter(Boolean);
  const [route, setRoute] = useState(read);
  useEffect(() => {
    const onChange = () => setRoute(read());
    window.addEventListener("hashchange", onChange);
    return () => window.removeEventListener("hashchange", onChange);
  }, []);
  return route;
}

export const go = (path: string) => {
  window.location.hash = `/${path}`;
};
