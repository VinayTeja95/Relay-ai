import type {
  ActivityItem,
  AnalysisResponse,
  AssistantAnswer,
  Attention,
  DemoSample,
  Draft,
  ItemPatch,
  NewSource,
  Proposal,
  Source,
  SourceDetail,
  Task,
  TaskDetail,
  TaskStatus,
  TaskView,
  Usage,
  WorkspaceSettings,
} from "./types";

export class ApiError extends Error {
  code: string;
  constructor(code: string, message: string) {
    super(message);
    this.code = code;
  }
}

async function request<T>(method: string, path: string, body?: unknown): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`/api${path}`, {
      method,
      headers: method === "GET" ? {} : { "Content-Type": "application/json" },
      body: method === "GET" ? undefined : JSON.stringify(body ?? {}),
    });
  } catch {
    throw new ApiError("offline", "Relay's API is not reachable. Is the backend running?");
  }
  const data = await response.json().catch(() => null);
  if (!response.ok || data === null) {
    throw new ApiError(
      data?.error?.code ?? "unavailable",
      data?.error?.message ?? "Relay's API did not respond. Is the backend running?",
    );
  }
  return data as T;
}

const get = <T>(path: string) => request<T>("GET", path);
const post = <T>(path: string, body?: unknown) => request<T>("POST", path, body);

const patch = <T>(path: string, body: unknown) => request<T>("PATCH", path, body);

export const api = {
  attention: () => get<Attention>("/attention"),
  sources: () => get<Source[]>("/sources?limit=100"),
  source: (id: string) => get<SourceDetail>(`/sources/${id}`),
  createSource: (data: NewSource) => post<Source>("/sources", data),
  analyze: (id: string) => post<AnalysisResponse>(`/sources/${id}/analyze`),
  pendingProposals: () => get<Proposal[]>("/proposals?status=pending"),
  editProposal: (id: string, data: ItemPatch) => patch<Proposal>(`/proposals/${id}`, data),
  approve: (id: string, confirmIncomplete: boolean) =>
    post<Task>(`/proposals/${id}/approve`, { confirm_incomplete: confirmIncomplete }),
  dismiss: (id: string) => post<Proposal>(`/proposals/${id}/dismiss`),
  tasks: (view: TaskView, search: string) =>
    get<Task[]>(`/tasks?${new URLSearchParams({ view, q: search })}`),
  task: (id: string) => get<TaskDetail>(`/tasks/${id}`),
  editTask: (id: string, data: ItemPatch & { status?: TaskStatus }) =>
    patch<Task>(`/tasks/${id}`, data),
  activity: (limit: number, offset: number) =>
    get<ActivityItem[]>(`/activity?limit=${limit}&offset=${offset}`),
  snooze: (id: string, remindAt: string) =>
    post<Task>(`/tasks/${id}/snooze`, { remind_at: remindAt }),
  acknowledge: (id: string) => post<Task>(`/tasks/${id}/acknowledge-reminder`),
  createDraft: (taskId: string) => post<Draft>(`/tasks/${taskId}/drafts`),
  editDraft: (id: string, subject: string, body: string) =>
    patch<Draft>(`/drafts/${id}`, { subject, body }),
  markCopied: (id: string) => post<Draft>(`/drafts/${id}/mark-copied`),
  settings: () => get<WorkspaceSettings>("/settings"),
  setTimezone: (timezone: string) => patch<WorkspaceSettings>("/settings", { timezone }),
  moveClock: (minutes: number | null) => post("/demo/clock", { advance_minutes: minutes }),
  erase: () => post("/local/reset", { confirm: "ERASE" }),
  ask: (question: string) => post<AssistantAnswer>("/assistant", { question }),
  usage: () => get<Usage>("/usage"),
  samples: () => get<DemoSample[]>("/demo/samples"),
  loadDemo: () => post<Source[]>("/demo/load"),
};
