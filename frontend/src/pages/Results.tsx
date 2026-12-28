import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";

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

const storageKey = "getleads_search_history";

export default function Results() {
  const navigate = useNavigate();

  const [history, setHistory] = useState<SearchHistoryItem[]>(() => {
    try {
      const saved = JSON.parse(localStorage.getItem(storageKey) || "[]") as unknown;
      return Array.isArray(saved) ? (saved as SearchHistoryItem[]) : [];
    } catch {
      return [];
    }
  });
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const selectedRun = history[0];

  useEffect(() => {
    localStorage.setItem(storageKey, JSON.stringify(history));
  }, [history]);

  useEffect(() => {
    if (!selectedRun?.runId) return;

    const controller = new AbortController();

    async function refreshLeads() {
      setLoading(true);
      setError("");

      try {
        const token = localStorage.getItem("access_token");
        if (!token) throw new Error("You are not logged in. Please sign in again.");

        const response = await fetch(`/api/v1/searches/${selectedRun.runId}/leads`, {
          headers: { Authorization: `Bearer ${token}` },
          signal: controller.signal,
        });

        if (!response.ok) {
          const message = await response.text();
          throw new Error(`Unable to load prospects (${response.status}): ${message}`);
        }

        const leads = (await response.json()) as ProspectLead[];
        setHistory((current) =>
          current.map((item) =>
            item.runId === selectedRun.runId ? { ...item, leads } : item,
          ),
        );
      } catch (caughtError) {
        if (caughtError instanceof Error && caughtError.name === "AbortError") return;
        setError(caughtError instanceof Error ? caughtError.message : "Something went wrong while loading prospects.");
      } finally {
        if (!controller.signal.aborted) setLoading(false);
      }
    }

    void refreshLeads();
    return () => controller.abort();
  }, [selectedRun?.runId]);

  return (
    <main className="page results-page">
      <div className="page-header results-page-header">
        <div>
          <h1>Search History</h1>
          <p className="hint">Review prospect searches and export the leads you found.</p>
        </div>
        {selectedRun && (
          <button
            type="button"
            disabled={selectedRun.leads.length === 0}
            onClick={() => {
              const header = ["Name", "Role", "Company", "LinkedIn", "Fit score"];
              const rows = selectedRun.leads.map((lead) => [lead.name, lead.role, lead.company_name, lead.linkedin_url, lead.fit_score ?? ""]);
              const csv = [header, ...rows].map((row) => row.map((value) => `"${String(value).replaceAll('"', '""')}"`).join(",")).join("\n");
              const url = URL.createObjectURL(new Blob([csv], { type: "text/csv" }));
              const link = document.createElement("a");
              link.href = url;
              link.download = "prospects.csv";
              link.click();
              URL.revokeObjectURL(url);
            }}
            className="btn btn-primary"
          >
            Export CSV
          </button>
        )}
      </div>

      <section>
        {selectedRun ? (
          <>
            {loading && <p className="mb-4 text-[12px] text-[var(--accent)]">Loading prospects from the server...</p>}
            {error && <div className="mb-4 rounded-xl border border-red-300 bg-white px-4 py-3 text-[12px] text-red-700">{error}</div>}

            {!loading && !error && selectedRun.leads.length === 0 ? (
              <div className="rounded-xl border border-[#696d69] bg-white px-4 py-4 text-[12px]">
                <span className="mr-2 inline-flex h-5 w-5 items-center justify-center rounded-full bg-[#eadfdc] text-[11px] font-bold text-[#a56c61]">!</span>
                No prospects were returned by this search.
              </div>
            ) : (
              <div className="grid gap-4">
                {selectedRun.leads.map((lead) => (
                  <article key={lead.id} className="panel grid grid-cols-[1.55fr_0.45fr_90px] items-center gap-4 px-5 py-4 max-md:grid-cols-[1fr_auto]">
                    <div className="flex items-center gap-3">
                      <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-[#eef1ee] text-[10px] font-bold text-[#6e7774]">
                        {(lead.name || "?").split(" ").map((part) => part[0]).join("").slice(0, 2).toUpperCase()}
                      </div>
                      <div className="min-w-0">
                        <p className="truncate text-[12px] font-bold">
                          {lead.name} <span className="font-normal text-[var(--muted)]">{lead.role}</span>
                        </p>
                        <p className="mt-1 truncate text-[11px] text-[var(--muted)]">
                          {lead.company_name || "Company unknown"}
                          {lead.linkedin_url && (
                            <>
                              {" · "}
                              <a href={lead.linkedin_url} target="_blank" rel="noreferrer" className="text-[var(--accent)] underline">
                                LinkedIn profile
                              </a>
                            </>
                          )}
                        </p>
                      </div>
                    </div>
                    <p className="text-right text-[11px] font-bold text-[var(--ink)]">
                      {lead.fit_score == null ? "—" : `${Math.round(lead.fit_score)} fit`}
                    </p>
                    <button type="button" onClick={() => navigate("/outreach", { state: { runId: selectedRun.runId, leadId: lead.id } })} className="h-10 rounded-md border border-[var(--line)] bg-white px-4 text-[11px] font-semibold text-[var(--ink)]">
                      Shortlist
                    </button>
                  </article>
                ))}
              </div>
            )}
          </>
        ) : (
          <section className="rounded-xl border border-[var(--line)] bg-[var(--surface)] px-6 py-10 text-center">
            <h1 className="text-[28px]">Search history</h1>
            <p className="mt-2 text-[12px] text-[var(--muted)]">Your completed prospect searches will appear here.</p>
          </section>
        )}
      </section>
    </main>
  );
}
