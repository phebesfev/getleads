export type IcpInput = {
  company_name: string;
  product_description: string;
  target_roles: string[];
  target_industries: string[];
  target_geographies: string[];
  company_size?: string;
  extra_criteria?: string;
  customer_org_types?: string[];
  pain_points?: string[];
  opportunity_gaps?: string[];
  google_queries?: string[];
  max_items?: number;
  linkedin_profile_urls: string[];
  search_language?: "english" | "amharic" | "both";
};

export type ExampleOrganization = {
  name?: string;
  why_relevant?: string;
  source_hint?: string;
};

export type SalesStrategy = {
  recommended_approach?: string;
  key_value_propositions?: string[];
  primary_pain_points_to_address?: string[];
  decision_maker_focus?: string;
  timeline_considerations?: string;
};

export type CompanyResearchSource = {
  title?: string;
  url: string;
  query?: string;
  excerpt?: string;
};

export type Prospect = {
  name?: string;
  title?: string;
  company?: string;
  linkedin_url?: string;
  location?: string;
  phone?: string;
  email?: string;
  fit_score?: number;
  fit_reason?: string;
  fit_breakdown?: Record<string, number>;
  fit_evidence?: string[];
  fit_gaps?: string[];
  company_research?: CompanyResearchSource[];
  contact_ready?: boolean;
  readiness_score?: number;
  sales_readiness?: "ready" | "nurture" | "research_more" | string;
  recommended_channel?: "linkedin" | "phone" | "email" | "wait" | string;
  missing_info?: string[];
  recommended_next_steps?: string[];
  sales_strategy?: SalesStrategy;
  talking_points?: string[];
  opener?: string;
  source_kind?: "directory" | "news" | "website" | "linkedin_company" | string;
  source_url?: string;
  source_title?: string;
  lead_kind?: "company" | "person" | string;
  website?: string;
};

export type SalesRun = {
  id: string;
  name: string;
  status: "pending" | "running" | "completed" | "failed";
  icp: IcpInput;
  prospects: Prospect[];
  error?: string;
  created_at: string;
  updated_at: string;
  progress?: {
    step: string;
    detail?: string;
    updated_at?: string;
  };
  source_warnings?: string[];
};

export type IcpSuggestion = {
  website_url: string;
  company_summary: string;
  icp_rationale: string;
  confidence?: number;
  customer_org_types?: string[];
  pain_points?: string[];
  opportunity_gaps?: string[];
  market_summary?: string;
  example_organizations?: ExampleOrganization[];
  google_queries_used?: string[];
  contact_phones?: string[];
  icp: {
    company_name: string;
    product_description: string;
    target_roles: string[];
    target_industries: string[];
    target_geographies: string[];
    company_size?: string;
    extra_criteria?: string;
    customer_org_types?: string[];
    pain_points?: string[];
    opportunity_gaps?: string[];
    search_language?: "english" | "amharic" | "both";
    max_items?: number;
    linkedin_profile_urls?: string[];
  };
};

export type IcpJobStep = { id: string; label: string };

export type IcpJob = {
  id: string;
  status: "running" | "completed" | "failed" | "cancelled";
  step: string;
  step_label: string;
  steps: IcpJobStep[];
  detail?: string;
  result?: IcpSuggestion | null;
  error?: string | null;
  created_at: string;
  updated_at: string;
};

export type SavedIcp = {
  id: string;
  name: string;
  website_url?: string;
  company_summary?: string;
  icp_rationale?: string;
  customer_org_types?: string[];
  pain_points?: string[];
  contact_phones?: string[];
  icp: IcpInput;
  created_at: string;
  updated_at: string;
};

export type OutreachChannel = "linkedin" | "email" | "phone" | "sms";

export type OutreachDraft = {
  channel: OutreachChannel | string;
  subject?: string | null;
  message: string;
  angle?: string | null;
  checklist?: string[];
  used_knowledge_count?: number;
};

export type KnowledgeEntry = {
  id: string;
  observation: string;
  category: string;
  example_do?: string | null;
  example_dont?: string | null;
  outcome?: string | null;
  source?: string;
  prospect_name?: string | null;
  prospect_title?: string | null;
  prospect_company?: string | null;
  channel?: string | null;
  our_message?: string | null;
  reply_text?: string | null;
  tags?: string[];
  created_at: string;
  updated_at: string;
};

export type ReplyOutcome =
  | "interested"
  | "objection"
  | "not_now"
  | "wrong_person"
  | "booked"
  | "no_reply"
  | "other";

export type ContactStatus =
  | "drafted"
  | "contacted"
  | "awaiting_reply"
  | "follow_up_due"
  | "replied"
  | "interested"
  | "booked"
  | "closed"
  | "do_not_contact"
  | string;

export type AppSettings = {
  follow_up_days: number;
  sender_name?: string;
  sender_linkedin?: string;
  sender_email?: string;
  sender_phone?: string;
};

export type TrackedContact = {
  id: string;
  name: string;
  title?: string | null;
  company?: string | null;
  linkedin_url?: string | null;
  email?: string | null;
  phone?: string | null;
  channel?: string;
  status: ContactStatus;
  first_message?: string | null;
  last_message?: string | null;
  reply_text?: string | null;
  notes?: string | null;
  contacted_at?: string | null;
  follow_up_at?: string | null;
  follow_up_count?: number;
  run_id?: string | null;
  prospect_index?: number | null;
  created_at: string;
  updated_at: string;
};

const BASE = String(import.meta.env.VITE_API_BASE || "").replace(/\/$/, "");

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    headers: { "Content-Type": "application/json", ...(init?.headers || {}) },
    ...init,
  });
  if (!res.ok) {
    const text = await res.text();
    try {
      const parsed = JSON.parse(text) as { detail?: string };
      throw new Error(parsed.detail || text || res.statusText);
    } catch (err) {
      if (err instanceof Error && err.message !== text) throw err;
      throw new Error(text || res.statusText);
    }
  }
  return res.json() as Promise<T>;
}

export const api = {
  health: () =>
    request<{
      status: string;
      deepseek_configured: boolean;
      openai_configured: boolean;
      apify_configured: boolean;
      llm_work_provider?: string;
      llm_guide_provider?: string;
      smtp_configured?: boolean;
    }>("/health"),
  startIcpFromWebsite: (url: string, search_language: IcpInput["search_language"] = "both") =>
    request<IcpJob>("/api/icp/from-website", {
      method: "POST",
      body: JSON.stringify({ url, search_language }),
    }),
  getIcpJob: (id: string) => request<IcpJob>(`/api/icp/jobs/${id}`),
  cancelIcpJob: (id: string) =>
    request<IcpJob>(`/api/icp/jobs/${id}/cancel`, { method: "POST", body: "{}" }),
  listSavedIcps: () => request<SavedIcp[]>("/api/icps"),
  getSavedIcp: (id: string) => request<SavedIcp>(`/api/icps/${id}`),
  saveIcp: (payload: {
    name?: string;
    website_url?: string;
    company_summary?: string;
    icp_rationale?: string;
    customer_org_types?: string[];
    pain_points?: string[];
    contact_phones?: string[];
    icp: IcpInput;
  }) =>
    request<SavedIcp>("/api/icps", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  deleteSavedIcp: (id: string) =>
    request<{ ok: boolean }>(`/api/icps/${id}`, { method: "DELETE" }),
  createRun: (icp: IcpInput, name?: string, options?: { exclude_previous_for_icp?: boolean }) =>
    request<SalesRun>("/api/sales/runs", {
      method: "POST",
      body: JSON.stringify({ icp, name, ...options }),
    }),
  listRuns: () => request<SalesRun[]>("/api/sales/runs"),
  getRun: (id: string) => request<SalesRun>(`/api/sales/runs/${id}`),
  deleteRun: (id: string) =>
    request<{ ok: boolean; id?: string }>(`/api/sales/runs/${id}`, {
      method: "DELETE",
    }),
  sendOutreach: (payload: {
    channel?: string;
    to?: string;
    email?: string;
    subject?: string;
    message: string;
    prospect?: Partial<Prospect>;
    name?: string;
    title?: string | null;
    company?: string | null;
    linkedin_url?: string | null;
    phone?: string | null;
    run_id?: string | null;
    prospect_index?: number | null;
    contact_id?: string;
    bump_follow_up?: boolean;
  }) =>
    request<{ sent: boolean; to: string; contact: TrackedContact }>("/api/outreach/send", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  composeOutreach: (payload: {
    prospect: Prospect;
    icp?: IcpInput;
    channel?: OutreachChannel | string;
    language?: "english" | "amharic";
    notes?: string;
    existing_message?: string;
  }) =>
    request<OutreachDraft>("/api/outreach/compose", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  listKnowledge: () => request<KnowledgeEntry[]>("/api/knowledge"),
  addKnowledge: (payload: {
    observation: string;
    category?: string;
    example_do?: string;
    example_dont?: string;
    outcome?: string;
    tags?: string[];
  }) =>
    request<KnowledgeEntry>("/api/knowledge", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  learnFromReply: (payload: {
    reply_text: string;
    outcome: ReplyOutcome | string;
    our_message?: string;
    channel?: string;
    prospect?: Partial<Prospect>;
  }) =>
    request<{ learning: KnowledgeEntry; outcome: string; contact?: TrackedContact | null }>(
      "/api/knowledge/from-reply",
      {
        method: "POST",
        body: JSON.stringify(payload),
      },
    ),
  deleteKnowledge: (id: string) =>
    request<{ ok: boolean }>(`/api/knowledge/${id}`, { method: "DELETE" }),
  listContacts: () => request<TrackedContact[]>("/api/contacts"),
  upsertContact: (payload: Partial<TrackedContact> & { follow_up_days?: number; bump_follow_up?: boolean }) =>
    request<TrackedContact>("/api/contacts", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  updateContact: (id: string, payload: Partial<TrackedContact> & { follow_up_days?: number; bump_follow_up?: boolean }) =>
    request<TrackedContact>(`/api/contacts/${id}`, {
      method: "PUT",
      body: JSON.stringify(payload),
    }),
  deleteContact: (id: string) =>
    request<{ ok: boolean }>(`/api/contacts/${id}`, { method: "DELETE" }),
  composeFollowUp: (payload: {
    contact_id?: string;
    contact?: Partial<TrackedContact>;
    channel?: string;
    language?: "english" | "amharic";
    first_message?: string;
    days_waiting?: number;
  }) =>
    request<OutreachDraft & { follow_up_number?: number; days_waiting?: number }>("/api/outreach/follow-up", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  getSettings: () => request<AppSettings>("/api/settings"),
  updateSettings: (payload: Partial<AppSettings>) =>
    request<AppSettings>("/api/settings", {
      method: "PUT",
      body: JSON.stringify(payload),
    }),
};

export function splitCsv(value: string): string[] {
  return value
    .split(/[,;\n]/)
    .map((s) => s.trim())
    .filter(Boolean);
}
