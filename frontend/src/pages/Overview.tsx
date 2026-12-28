import { useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";

interface CustomerProfile {
  id: string;
  company_name: string;
  website_url: string;
  summary: string;
  product_description: string;
  target_roles: string[];
  value_proposition: string;
  pain_points: string[];
  is_reviewed: boolean;
}

interface ProspectLead {
  id: string;
  company_name: string;
  name: string;
  role: string;
  linkedin_url: string;
  fit_score: number | null;
  fit_reason: string | null;
}

interface SearchHistoryItem {
  runId: string;
  title: string;
  searchLanguage: string;
  createdAt: string;
  leads: ProspectLead[];
}

interface CurrentUser {
  full_name: string;
}

interface BackendJob {
  id: string;
  job_type: string;
  status: "pending" | "running" | "succeeded" | "failed";
  payload: Record<string, unknown>;
  created_at: string;
}

interface SearchRun {
  id: string;
  status: string;
  search_language: string;
  max_items: number;
  created_at: string;
}

interface BackendContact {
  id: string;
  lead_id: string;
  status: string;
}

interface BackendReply {
  id: string;
}

export default function Overview() {
  const navigate = useNavigate();
  const [firstName, setFirstName] = useState("there");
  const [profiles, setProfiles] = useState<CustomerProfile[]>([]);
  const [history, setHistory] = useState<SearchHistoryItem[]>([]);
  const [sentCount, setSentCount] = useState(0);
  const [replyCount, setReplyCount] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    const controller = new AbortController();

    async function loadOverview() {
      const token = localStorage.getItem("access_token");
      if (!token) {
        setError("Please sign in again.");
        setLoading(false);
        return;
      }

      const headers = { Authorization: `Bearer ${token}` };

      try {
        const [meResponse, profilesResponse, contactsResponse, repliesResponse, jobsResponse] = await Promise.all([
          fetch("/api/v1/auth/me", { headers, signal: controller.signal }),
          fetch("/api/v1/profiles", { headers, signal: controller.signal }),
          fetch("/api/v1/contacts", { headers, signal: controller.signal }),
          fetch("/api/v1/replies", { headers, signal: controller.signal }),
          fetch("/api/v1/jobs", { headers, signal: controller.signal }),
        ]);

        if (meResponse.ok) {
          const me = (await meResponse.json()) as CurrentUser;
          setFirstName(me.full_name.trim().split(/\s+/)[0] || "there");
        }

        if (!profilesResponse.ok) throw new Error("Unable to load customer profiles.");
        setProfiles((await profilesResponse.json()) as CustomerProfile[]);

        if (contactsResponse.ok) {
          const contacts = (await contactsResponse.json()) as BackendContact[];
          setSentCount(contacts.filter((contact) => contact.status === "sent" || contact.status === "replied").length);
        } else {
          setSentCount(0);
        }

        if (repliesResponse.ok) {
          const replies = (await repliesResponse.json()) as BackendReply[];
          setReplyCount(replies.length);
        } else {
          setReplyCount(0);
        }

        if (!jobsResponse.ok) throw new Error("Unable to load search history.");
        const jobs = (await jobsResponse.json()) as BackendJob[];
        const searchJobs = jobs
          .filter((job) => job.job_type === "lead_search" && job.status === "succeeded" && typeof job.payload.run_id === "string")
          .sort((left, right) => right.created_at.localeCompare(left.created_at));

        const refreshed = await Promise.all(
          searchJobs.map(async (job) => {
            const runId = String(job.payload.run_id);
            try {
              const [runResponse, leadsResponse] = await Promise.all([
                fetch(`/api/v1/searches/${runId}`, { headers, signal: controller.signal }),
                fetch(`/api/v1/searches/${runId}/leads`, { headers, signal: controller.signal }),
              ]);

              if (!runResponse.ok || !leadsResponse.ok) return null;

              const run = (await runResponse.json()) as SearchRun;
              const leads = (await leadsResponse.json()) as ProspectLead[];
              if (run.status !== "succeeded") return null;

              return {
                runId,
                title: `Prospect search ${run.max_items}`,
                searchLanguage: run.search_language,
                createdAt: run.created_at,
                leads,
              } satisfies SearchHistoryItem;
            } catch (caughtError) {
              if (caughtError instanceof Error && caughtError.name === "AbortError") throw caughtError;
              return null;
            }
          }),
        );

        const completedHistory = refreshed.filter((item): item is SearchHistoryItem => item !== null);
        setHistory(completedHistory);
        localStorage.setItem("getleads_search_history", JSON.stringify(completedHistory));
      } catch (caughtError) {
        if (caughtError instanceof Error && caughtError.name !== "AbortError") {
          setError(caughtError.message);
        }
      } finally {
        if (!controller.signal.aborted) setLoading(false);
      }
    }

    void loadOverview();
    return () => controller.abort();
  }, []);

  const allLeads = useMemo(() => {
    const seen = new Set<string>();
    return history.flatMap((item) => item.leads).filter((lead) => {
      const key = lead.id || `${lead.name}-${lead.company_name}`;
      if (seen.has(key)) return false;
      seen.add(key);
      return true;
    });
  }, [history]);

  const rankedLeads = useMemo(
    () => [...allLeads].sort((left, right) => (right.fit_score ?? 0) - (left.fit_score ?? 0)),
    [allLeads],
  );

  const bestLead = rankedLeads[0];
  const replyRate = sentCount > 0 ? `${Math.round((replyCount / sentCount) * 100)}%` : "0%";

  const hour = new Date().getHours();
  const greeting = hour < 12 ? "Good morning" : hour < 18 ? "Good afternoon" : "Good evening";

  return (
    <main>
      <section>
        <div className="mx-auto max-w-[1040px] px-8 py-7 max-md:px-4 max-md:py-5">
          <h2 className="mb-6 text-[29px] leading-none tracking-[-0.02em] text-[var(--ink)]">
            {greeting}, {firstName}.
          </h2>

          {loading && (
            <p className="mb-4 rounded-md border border-[var(--line)] bg-white px-4 py-3 text-[12px] text-[var(--muted)]">
              Loading overview from your account...
            </p>
          )}

          {error && (
            <p className="mb-4 rounded-md border border-red-300 bg-white px-4 py-3 text-[12px] text-red-700">
              {error}
            </p>
          )}

          <section className="mb-6 min-h-[265px] rounded-xl border border-[var(--line)] bg-[var(--surface)] px-8 py-6 max-md:px-5">
            <p className="mb-3 text-[10px] font-bold uppercase tracking-[0.06em] text-[var(--muted)]">
              Best person to contact now
            </p>
            {bestLead ? (
              <>
                <h3 className="mb-2 text-[44px] leading-none tracking-[-0.03em] text-[var(--ink)] max-md:text-[38px]">
                  {bestLead.name}
                </h3>
                <p className="mb-8 text-[12px] text-[#747b79]">
                  {bestLead.role || "Role unknown"}
                  {bestLead.company_name ? `, ${bestLead.company_name}` : ""} ·{" "}
                  <span className="font-bold text-[var(--accent)]">
                    {bestLead.fit_score == null ? "No fit score" : `${Math.round(bestLead.fit_score)} fit`}
                  </span>
                </p>
                <p className="mb-7 max-w-[540px] text-[12px] leading-[1.7] text-[var(--ink)]">
                  {bestLead.fit_reason || "This lead has the strongest available match for your recent prospect searches."}
                </p>
              </>
            ) : (
              <>
                <h3 className="mb-2 text-[44px] leading-none tracking-[-0.03em] text-[var(--ink)] max-md:text-[38px]">
                  No prospects yet
                </h3>
                <p className="mb-8 text-[12px] text-[#747b79]">Run a prospect search to find your best contact.</p>
                <p className="mb-7 max-w-[540px] text-[12px] leading-[1.7] text-[var(--ink)]">
                  Your best matched person will appear after a completed search.
                </p>
              </>
            )}
            <div className="flex gap-3 max-sm:flex-col">
              <button
                type="button"
                onClick={() => navigate(bestLead ? "/results" : "/find")}
                className="h-10 rounded-md bg-[var(--accent)] px-5 text-[12px] font-semibold text-white"
              >
                {bestLead ? "Draft message" : "Find prospects"}
              </button>
              <button
                type="button"
                onClick={() => navigate("/icps")}
                className="h-10 rounded-md border border-[var(--line)] bg-white px-5 text-[12px] font-semibold text-[var(--ink)]"
              >
                View profiles
              </button>
            </div>
          </section>

          <section className="mb-6 grid grid-cols-4 gap-4 max-md:grid-cols-2">
            {[
              ["Profiles", profiles.length],
              ["Completed searches", history.length],
              ["People found", allLeads.length],
              ["Reply rate", replyRate],
            ].map(([label, value]) => (
              <div key={label} className="h-[78px] rounded-lg border border-[var(--line)] bg-[var(--surface)] px-4 py-3">
                <p className="mb-1 text-[10px] font-bold uppercase tracking-[0.04em] text-[var(--muted)]">{label}</p>
                <p className="text-[27px] leading-none text-[var(--ink)]">{value}</p>
              </div>
            ))}
          </section>

          <section className="grid grid-cols-[minmax(0,1fr)_minmax(280px,220px)] gap-5 max-lg:grid-cols-1">
            <div>
              <div className="mb-5 flex items-end justify-between">
                <h3 className="text-[15px] font-semibold">Sales pipeline</h3>
                <p className="text-[10px] text-[#929993]">From first match to reply</p>
              </div>

              <div className="grid grid-cols-[repeat(3,1fr)] gap-4 max-md:grid-cols-1">
                <div>
                  <div className="mb-3 flex justify-between text-[10px] uppercase tracking-[0.04em] text-[var(--muted)]">
                    <span>Found · {allLeads.length}</span>
                  </div>
                  {rankedLeads.slice(0, 3).map((person) => (
                    <article key={person.id} className="mb-3 rounded-lg border border-[var(--line)] bg-[var(--surface)] p-3">
                      <h4 className="mb-1 text-[12px] font-bold">{person.name}</h4>
                      <p className="mb-2 text-[11px] leading-[1.45] text-[#747b79]">{person.role}</p>
                      <p className="text-[11px] font-bold text-[var(--accent)]">
                        {person.fit_score == null ? "No fit score" : `${Math.round(person.fit_score)} fit`}
                      </p>
                    </article>
                  ))}
                </div>

                <div>
                  <div className="mb-3 flex justify-between text-[10px] uppercase tracking-[0.04em] text-[var(--muted)]">
                    <span>Sent · {sentCount}</span>
                  </div>
                  <article className="min-h-[92px] rounded-lg border border-[var(--line)] bg-[var(--surface)] p-3">
                    <p className="text-[11px] leading-[1.45] text-[#747b79]">
                      {sentCount > 0 ? `${sentCount} contacts marked as sent or replied.` : "No messages sent yet."}
                    </p>
                  </article>
                </div>

                <div>
                  <div className="mb-3 flex justify-between text-[10px] uppercase tracking-[0.04em] text-[var(--muted)]">
                    <span>Replied · {replyCount}</span>
                  </div>
                  <article className="min-h-[92px] rounded-lg border border-[var(--line)] bg-[var(--surface)] p-3">
                    <p className="text-[11px] leading-[1.45] text-[#747b79]">
                      {replyCount > 0 ? `${replyCount} replies received.` : "Email replies land here on their own. Nothing yet."}
                    </p>
                  </article>
                </div>
              </div>
            </div>
            <div className="hidden lg:block" />
          </section>
        </div>
      </section>
    </main>
  );
}
