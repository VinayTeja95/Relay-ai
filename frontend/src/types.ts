// Mirrors backend/app/schemas.py. Times ending in _local are wall-clock strings
// ("2026-12-31T17:00") that fit straight into date inputs.

export type SourceKind = "email" | "message" | "meeting";
export type OwnerKind = "me" | "other" | "unknown";
export type ActionKind =
  | "send_follow_up"
  | "complete_task"
  | "wait_for_response"
  | "reminder"
  | "clarify";

export interface AnalysisRun {
  id: string;
  provider: string;
  status: "running" | "succeeded" | "failed";
  error_code: string | null;
  error_message: string | null;
  rejected_count: number;
}

export interface Source {
  id: string;
  kind: SourceKind;
  title: string;
  body: string;
  source_occurred_at: string;
  source_timezone: string;
  latest_run: AnalysisRun | null;
  pending_count: number;
}

export interface Deadline {
  due_at: string | null;
  due_at_local: string | null;
  due_date_local: string | null;
  timezone: string;
}

export interface Proposal extends Deadline {
  id: string;
  source_id: string;
  source_title: string;
  source_kind: SourceKind;
  source_occurred_at: string;
  title: string;
  action_kind: ActionKind;
  owner_kind: OwnerKind;
  owner_label: string | null;
  remind_at: string | null;
  remind_at_local: string | null;
  clarification: string | null;
  evidence_quote: string;
  rationale: string;
  status: "pending" | "approved" | "dismissed";
}

export interface SourceDetail extends Source {
  proposals: Proposal[];
}

export interface AnalysisResponse {
  run: AnalysisRun;
  new_proposals: Proposal[];
  duplicate_count: number;
}

export interface NewSource {
  kind: SourceKind;
  title: string;
  body: string;
  source_occurred_at: string;
  source_timezone: string;
}

export interface DemoSample {
  key: string;
  kind: SourceKind;
  title: string;
  body: string;
  source_occurred_at_local: string;
  source_timezone: string;
}

export type TaskStatus = "open" | "waiting" | "done";
export type TaskView = "active" | "today" | "upcoming" | "waiting" | "overdue" | "completed";

export interface Task extends Deadline {
  id: string;
  source_id: string;
  source_title: string;
  evidence_quote: string;
  title: string;
  action_kind: ActionKind;
  owner_kind: OwnerKind;
  owner_label: string | null;
  status: TaskStatus;
  remind_at: string | null;
  remind_at_local: string | null;
  reminder_ack_at: string | null;
  completed_at: string | null;
  is_overdue: boolean;
  is_due_today: boolean;
  is_reminder_due: boolean;
}

export interface Draft {
  id: string;
  subject: string;
  body: string;
  created_at: string;
}

export interface TaskDetail extends Task {
  drafts: Draft[];
}

export interface Attention {
  reminders: Task[];
  overdue: Task[];
  today: Task[];
  waiting: Task[];
  to_review: Proposal[];
}

export interface WorkspaceSettings {
  timezone: string | null;
  now: string;
  demo_clock: boolean;
  local_mode: boolean;
  provider: string;
  provider_is_ai: boolean;
}

/** Fields shared by the proposal and task editors. null clears a value. */
export interface ItemPatch {
  title?: string;
  action_kind?: ActionKind;
  owner_kind?: OwnerKind;
  owner_label?: string | null;
  due_at?: string | null;
  due_date_local?: string | null;
  remind_at?: string | null;
}

export interface ActivityItem {
  id: number;
  entity_type: string;
  entity_id: string | null;
  action: string;
  created_at: string;
  title: string | null;
  can_retry: boolean;
}

export interface AssistantAnswer {
  answer: string;
  tool_calls: string[];
  from_ai: boolean;
}

export interface Usage {
  model: string | null;
  calls_today: number;
  daily_limit: number;
  total_calls: number;
  input_tokens: number;
  output_tokens: number;
  cost_usd: number;
}
