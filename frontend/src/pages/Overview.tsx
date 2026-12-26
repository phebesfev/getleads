import { useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import Sidebar from "../components/sidebar";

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

export default function Overview() {
  const navigate = useNavigate();
  const fullName = localStorage.getItem("full_name") || "GetLeads user";
  const firstName = fullName.trim().split(/\s+/)[0] || "there";
  const [profiles, setProfiles] = useState<CustomerProfile[]>([]);
  const [history, setHistory] = useState<SearchHistoryItem[]>([]);
  const [error, setError] = useState("");

  useEffect(() => {
    const controller = new AbortController();

    async function loadOverview() {
      const token = localStorage.getItem("access_token");
      if (!token) {
        setError("Please sign in again.");
        return;
      }

      try {
        const profileResponse = await fetch("/api/v1/profiles", {
          headers: { Authorization: `Bearer ${token}` },
          signal: controller.signal,
        });
        if (!profileResponse.ok) throw new Error("Unable to load customer profiles.");
        setProfiles((await profileResponse.json()) as CustomerProfile[]);

        const saved = JSON.parse(localStorage.getItem("getleads_search_history") || "[]") as unknown;
        const parsed = Array.isArray(saved) ? (saved as SearchHistoryItem[]) : [];

        const refreshed = await Promise.all(
          parsed.map(async (item) => {
            try {
              const response = await fetch(`/api/v1/searches/${item.runId}/leads`, {
                headers: { Authorization: `Bearer ${token}` },
                signal: controller.signal,
              });
              if (!response.ok) return item;
              return { ...item, leads: (await response.json()) as ProspectLead[] };
            } catch (caughtError) {
              if (caughtError instanceof Error && caughtError.name === "AbortError") throw caughtError;
              return item;
            }
          }),
        );

        setHistory(refreshed);
        localStorage.setItem("getleads_search_history", JSON.stringify(refreshed));
      } catch (caughtError) {
        if (caughtError instanceof Error && caughtError.name !== "AbortError") setError(caughtError.message);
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
  const searchCount = history.length;
  const peopleFound = allLeads.length;

  return (
    <main className="min-h-screen bg-[#f4f1e9] text-[#202a2d]">
      <Sidebar />

      <section className="ml-[180px] max-lg:ml-0">
        <header className="flex h-[64px] items-center border-b border-[#e7e5de] bg-[#fcfaf5] px-8 lg:hidden">
          <h1 className="text-[15px] font-bold text-[#0d2d31]">GetLeads</h1>
        </header>

        <div className="mx-auto max-w-[1040px] px-8 py-7 max-md:px-4 max-md:py-5">
          <p className="mb-7 text-[10px] font-bold uppercase tracking-[0.08em] text-[#9b9b94]">
            Sales workspace
          </p>

          <h2 className="mb-6 font-serif text-[29px] leading-none tracking-[-0.02em] text-[#20282a]">
            Good morning, {firstName}.
          </h2>

          {error && (
            <p className="mb-4 rounded-md border border-red-300 bg-white px-4 py-3 text-[12px] text-red-700">
              {error}
            </p>
          )}

          <section className="mb-6 min-h-[265px] rounded-xl border border-[#dfe4df] bg-[#fcfaf7] px-8 py-6 max-md:px-5">
            <p className="mb-3 text-[10px] font-bold uppercase tracking-[0.06em] text-[#9b9b94]">
              Best person to contact now
            </p>
            {bestLead ? (
              <>
                <h3 className="mb-2 font-serif text-[44px] leading-none tracking-[-0.03em] text-[#20282a] max-md:text-[38px]">
                  {bestLead.name}
                </h3>
                <p className="mb-8 text-[12px] text-[#747b79]">
                  {bestLead.role || "Role unknown"}
                  {bestLead.company_name ? `, ${bestLead.company_name}` : ""} ·{" "}
                  <span className="font-bold text-[#08706d]">
                    {bestLead.fit_score == null ? "No fit score" : `${Math.round(bestLead.fit_score)} fit`}
                  </span>
                </p>
                <p className="mb-7 max-w-[540px] text-[12px] leading-[1.7] text-[#343c3b]">
                  {bestLead.fit_reason ||
                    "This lead has the strongest available match for your recent prospect searches."}
                </p>
              </>
            ) : (
              <>
                <h3 className="mb-2 font-serif text-[44px] leading-none tracking-[-0.03em] text-[#20282a] max-md:text-[38px]">
                  No prospects yet
                </h3>
                <p className="mb-8 text-[12px] text-[#747b79]">
                  Run a prospect search to find your best contact.
                </p>
                <p className="mb-7 max-w-[540px] text-[12px] leading-[1.7] text-[#343c3b]">
                  Your best matched person will appear after a completed search.
                </p>
              </>
            )}
            <div className="flex gap-3 max-sm:flex-col">
              <button
                type="button"
                onClick={() => navigate(bestLead ? "/history" : "/prospects")}
                className="h-10 rounded-md bg-[#08706d] px-5 text-[12px] font-semibold text-white"
              >
                Draft message
              </button>
              <button className="h-10 rounded-md border border-[#dfe4df] bg-white px-5 text-[12px] font-semibold text-[#343c3b]">
                View profile
              </button>
            </div>
          </section>

          <section className="mb-6 grid grid-cols-4 gap-4 max-md:grid-cols-2">
            {[
              ["Profiles", profiles.length],
              ["Completed searches", searchCount],
              ["People found", peopleFound],
              ["Reply rate", "0%"],
            ].map(([label, value]) => (
              <div
                key={label}
                className="h-[78px] rounded-lg border border-[#dfe4df] bg-[#fcfaf7] px-4 py-3"
              >
                <p className="mb-1 text-[10px] font-bold uppercase tracking-[0.04em] text-[#9b9b94]">
                  {label}
                </p>
                <p className="font-serif text-[27px] leading-none text-[#20282a]">
                  {value}
                </p>
              </div>
            ))}
          </section>

          <section className="grid grid-cols-[minmax(0,1fr)_minmax(280px,220px)] gap-5 max-lg:grid-cols-1">
            <div>
              <div className="mb-5 flex items-end justify-between">
                <h3 className="font-serif text-[15px] font-semibold">
                  Sales pipeline
                </h3>
                <p className="text-[10px] text-[#929993]">
                  From first match to reply
                </p>
              </div>

              <div className="grid grid-cols-[repeat(3,1fr)] gap-4 max-md:grid-cols-1">
                <div>
                  <div className="mb-3 flex justify-between text-[10px] uppercase tracking-[0.04em] text-[#9b9b94]">
                    <span>Found · {peopleFound}</span>
                  </div>
                  {rankedLeads.slice(0, 3).map((person) => (
                    <article
                      key={person.id}
                      className="mb-3 rounded-lg border border-[#dfe4df] bg-[#fcfaf7] p-3"
                    >
                      <h4 className="mb-1 text-[12px] font-bold">{person.name}</h4>
                      <p className="mb-2 text-[11px] leading-[1.45] text-[#747b79]">
                        {person.role}
                      </p>
                      <p className="text-[11px] font-bold text-[#08706d]">
                        {person.fit_score == null ? "No fit score" : `${Math.round(person.fit_score)} fit`}
                      </p>
                    </article>
                  ))}
                </div>

                <div>
                  <div className="mb-3 flex justify-between text-[10px] uppercase tracking-[0.04em] text-[#9b9b94]">
                    <span>Sent · 0</span>
                  </div>
                  <article className="min-h-[92px] rounded-lg border border-[#dfe4df] bg-[#fcfaf7] p-3">
                    <p className="text-[11px] leading-[1.45] text-[#747b79]">No messages sent yet.</p>
                  </article>
                </div>

                <div>
                  <div className="mb-3 flex justify-between text-[10px] uppercase tracking-[0.04em] text-[#9b9b94]">
                    <span>Replied · 0</span>
                  </div>
                  <article className="min-h-[92px] rounded-lg border border-[#dfe4df] bg-[#fcfaf7] p-3">
                    <p className="text-[11px] leading-[1.45] text-[#747b79]">
                      Email replies land here on their own. Nothing yet.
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
