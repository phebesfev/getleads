import { useEffect, useMemo, useState } from "react";
import Sidebar from "../components/sidebar";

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

export default function History() {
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

  const uniqueCompanies = useMemo(() => {
    if (!selectedRun) return 0;
    return new Set(selectedRun.leads.map((lead) => lead.company_name).filter(Boolean)).size;
  }, [selectedRun]);

  return (
    <main className="min-h-screen bg-[#f4f1e9] text-[#202a2d]">
      <Sidebar />
      <section className="ml-[180px] max-lg:ml-0">
        <div className="mx-auto max-w-[1040px] px-8 py-12 max-md:px-4 max-md:py-8">
          {selectedRun ? (
            <>
              <p className="mb-3 text-[10px] font-bold uppercase tracking-[0.08em] text-[#9b9b94]">Search history</p>
              <div className="mb-5 flex items-start justify-between gap-4">
                <div>
                  <h1 className="font-serif text-[30px] leading-tight tracking-[-0.02em] text-[#20282a]">
                    {selectedRun.title || "Prospect search"}
                  </h1>
                  <p className="mt-2 text-[12px] text-[#969994]">
                    {selectedRun.leads.length} people at {uniqueCompanies} companies. Duplicates removed.
                  </p>
                </div>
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
                  className="h-10 shrink-0 rounded-md border border-[#dfe4df] bg-[#fcfaf7] px-5 text-[12px] font-semibold text-[#343c3b] disabled:opacity-50"
                >
                  Export CSV
                </button>
              </div>

              <div className="mb-5 flex gap-2">
                <span className="rounded-full border border-[#08706d] px-3 py-1 text-[10px] text-[#08706d]">
                  {selectedRun.leads.length >= 20 ? "At 20" : `${selectedRun.leads.length} found`}
                </span>
                <span className="rounded-full border border-[#dfe4df] bg-white px-3 py-1 text-[10px] text-[#08706d]">
                  {selectedRun.searchLanguage.toUpperCase()}
                </span>
              </div>

              {loading && <p className="mb-4 text-[12px] text-[#08706d]">Loading prospects from the server...</p>}
              {error && <div className="mb-4 rounded-xl border border-red-300 bg-white px-4 py-3 text-[12px] text-red-700">{error}</div>}

              {!loading && !error && selectedRun.leads.length === 0 ? (
                <div className="rounded-xl border border-[#696d69] bg-white px-4 py-4 text-[12px]">
                  <span className="mr-2 inline-flex h-5 w-5 items-center justify-center rounded-full bg-[#eadfdc] text-[11px] font-bold text-[#a56c61]">!</span>
                  No prospects were returned by this search.
                </div>
              ) : (
                <div className="grid gap-4">
                  {selectedRun.leads.map((lead) => (
                    <article key={lead.id} className="grid grid-cols-[1.55fr_0.45fr_90px] items-center gap-4 rounded-xl border border-[#dde4df] bg-[#fcfaf7] px-5 py-4 max-md:grid-cols-[1fr_auto]">
                      <div className="flex items-center gap-3">
                        <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-[#eef1ee] text-[10px] font-bold text-[#6e7774]">
                          {(lead.name || "?").split(" ").map((part) => part[0]).join("").slice(0, 2).toUpperCase()}
                        </div>
                        <div className="min-w-0">
                          <p className="truncate text-[12px] font-bold">
                            {lead.name} <span className="font-normal text-[#969994]">{lead.role}</span>
                          </p>
                          <p className="mt-1 truncate text-[11px] text-[#969994]">
                            {lead.company_name || "Company unknown"}
                            {lead.linkedin_url && (
                              <>
                                {" · "}
                                <a href={lead.linkedin_url} target="_blank" rel="noreferrer" className="text-[#08706d] underline">
                                  LinkedIn profile
                                </a>
                              </>
                            )}
                          </p>
                        </div>
                      </div>
                      <p className="text-right text-[11px] font-bold text-[#343c3b]">
                        {lead.fit_score == null ? "—" : `${Math.round(lead.fit_score)} fit`}
                      </p>
                      <button type="button" className="h-10 rounded-md border border-[#dde4df] bg-white px-4 text-[11px] font-semibold text-[#343c3b]">
                        Shortlist
                      </button>
                    </article>
                  ))}
                </div>
              )}

              {history.length > 1 && (
                <section className="mt-8">
                  <h2 className="mb-3 text-[13px] font-semibold">Earlier searches</h2>
                  <div className="grid gap-2">
                    {history.slice(1).map((item) => (
                      <button
                        key={item.runId}
                        type="button"
                        onClick={() => setHistory((current) => [item, ...current.filter((entry) => entry.runId !== item.runId)])}
                        className="flex items-center justify-between rounded-lg border border-[#dde4df] bg-[#fcfaf7] px-4 py-3 text-left"
                      >
                        <div>
                          <p className="text-[12px] font-semibold">{item.title || "Prospect search"}</p>
                          <p className="mt-1 text-[10px] text-[#969994]">{item.leads.length} prospects</p>
                        </div>
                        <span className="text-[10px] text-[#969994]">{new Date(item.createdAt).toLocaleDateString()}</span>
                      </button>
                    ))}
                  </div>
                </section>
              )}
            </>
          ) : (
            <section className="rounded-xl border border-[#dde4df] bg-[#fcfaf7] px-6 py-10 text-center">
              <h1 className="font-serif text-[28px]">Search history</h1>
              <p className="mt-2 text-[12px] text-[#969994]">Your completed prospect searches will appear here.</p>
            </section>
          )}
        </div>
      </section>
    </main>
  );
}
