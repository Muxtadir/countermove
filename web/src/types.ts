// Shapes returned by the Countermove API. Kept narrow to what the UI renders.

export interface QueueDeal {
  sector?: string;
  amount?: number | null;
  basis?: string;
  latest?: string;
  signed?: SignedBooking | null;
  deal_id: string;
  creator: string;
  brand: string;
  headline: string;
  next_owner: string;
  rank: number;
  campaign: string;
  steps: string[];
  current: number;
}

export interface Evidence {
  message_id: string;
  quote: string;
}

export interface ThreadMessage {
  id: string;
  speaker: string;
  timestamp: string;
  text: string;
  visibility: "external" | "internal";
  deal_id: string;
}

export interface Term {
  kind: string;
  state: string;
  value: string | null;
  min_value: number | null;
  max_value: number | null;
  superseded_by: string | null;
  evidence: Evidence[];
}

export interface Counteroffer {
  exclusivity_days: number;
  launch: string;
  fee: number;
  exclusivity_end_inclusive: string;
  first_free_day: string;
  changed_from_request: Record<string, string>;
}

export interface Feasibility {
  requested_days: number;
  min_days: number;
  feasible_days: number[];
  best: Counteroffer | null;
  selected: Counteroffer | null;
  hard_limits: { description: string; source: Evidence }[];
  conflicting_facts: string[];
  suppress_draft: boolean;
}

export interface Draft {
  status: "ready_for_review" | "suppressed" | "invalidated";
  input_version: string;
  brand_facing_text: string;
  internal_explanation: string;
  allowed_fields: string[];
  reason_if_blocked: string | null;
}

export interface SignedBooking {
  exclusivity_days: number;
  brand: string;
  category: string;
  launch: string;
  fee: number;
  visibility: string;
}

export interface Analysis {
  input_version: string;
  is_live: boolean;
  provider: Provider | "codex_cli" | null;
  scenario: string | null;
  has_saved: boolean;
  inference: {
    model: string;
    elapsed_ms: number;
    http_status: number;
    finished: string;
    cached: boolean;
    ai_wording: boolean;
  } | null;
  review: {
    model: string;
    finished: string;
    elapsed_ms: number;
    strategies: string[];
    risks: string[];
    missing: string[];
  } | null;
  timing: { due: string; checked: string; follow_up: string; last: string } | null;
  backend: string;
  label: string;
  thread: ThreadMessage[];
  diagnosis: {
    blocker: string;
    summary: string;
    owed_by: string;
    evidence: Evidence[];
    unknowns: string[];
  };
  terms: Term[];
  supersessions: string[][];
  feasibility: Feasibility;
  draft: Draft;
  signed_booking: SignedBooking | null;
  rejected_quotes: number;
  step: number;
  action: string | null;
  deal_id: string;
}

export interface ScenarioState {
  step: number;
  signed_launch?: string;
  review_date?: string;
  selected_days?: number;
}

export type Provider = "openai" | "anthropic" | "ollama" | "groq";
export type LiveApproval = { approved: true; provider: Provider; messages: Record<string, string> };

export interface CustomThread {
  brand: string;
  creator: string;
  as_of: string;
  turns: { speaker: "brand" | "manager"; text: string }[];
  booking: {
    brand: string;
    category: string;
    launch: string;
    fee: number;
    exclusivity_days: number;
  } | null;
}

export type Experiment = {
  launch: string;
  fee: number;
  scope: string;
  quantity: number;
  category: string;
  requested: number;
  floor: number;
  mandatory: boolean;
  booking: CustomThread["booking"];
};
export type Simulation = {
  best: Counteroffer | null;
  minimum: number;
  choices: number;
  conflicts: string[];
  per_unit: number;
  scope: string;
};
