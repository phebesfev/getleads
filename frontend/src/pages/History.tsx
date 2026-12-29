import { useState } from "react";
import { useQuery } from "@tanstack/react-query";

interface Run { id: string; status: string; search_language: string; max_items: number; created_at: string }
interface Lead { id: string; name: string; role: string; company_name: string; linkedin_url: string; fit_score: number | null }

async function request(path: string, method = "GET") {
  const res = await fetch(`/api/v1${path}`, {
    method,
    headers: { Authorization: `Bearer ${localStorage.getItem("access_token")}` },
  });
  if (res.status === 401) throw new Error("Your session has expired. Sign in again.");
  if (!res.ok) throw new Error(`Request failed (${res.status}).`);
  return res;
}

// The backend may send UTC times without a zone, so add one.
const formatDate = (v: string) => new Date(/(Z|[+-]\d\d:\d\d)$/.test(v) ? v : `${v}Z`).toLocaleString();

export default function History() {
  const runsQuery = useQuery({
    queryKey: ["search-history"],
    queryFn: async () => (await request("/searches?limit=100")).json() as Promise<Run[]>,
  });
  const runs = runsQuery.data ?? null;
  const [openId, setOpenId] = useState<string | null>(null);
  const [leads, setLeads] = useState<Lead[]>([]);
  const [error, setError] = useState("");

  async function attempt(action: () => Promise<void>) {
    setError("");
    try {
      await action();
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Something went wrong.");
    }
  }

  const load = () => attempt(async () => {
    await runsQuery.refetch({ throwOnError: true });
  });

  const toggle = (id: string) =>
    attempt(async () => {
      if (openId === id) return setOpenId(null);
      const found = (await (await request(`/searches/${id}/leads`)).json()) as Lead[];
      setLeads(found);
      setOpenId(id);
    });

  const remove = (id: string) =>
    attempt(async () => {
      if (!window.confirm("Delete this search? Contacted people are kept.")) return;
      await request(`/searches/${id}`, "DELETE");
      try {
        const saved = JSON.parse(localStorage.getItem("getleads_search_history") || "[]") as { runId: string }[];
        localStorage.setItem("getleads_search_history", JSON.stringify(saved.filter((s) => s.runId !== id)));
      } catch {
        // A damaged browser copy doesn't affect the deletion.
      }
      if (openId === id) setOpenId(null);
      await load();
    });

  const download = (path: string, filename: string) =>
    attempt(async () => {
      const response = await request(path);
      const blob = await response.blob();
      const signature = new Uint8Array(await blob.slice(0, 3).arrayBuffer());
      const hasUtf8Bom = signature[0] === 0xef && signature[1] === 0xbb && signature[2] === 0xbf;
      const csv = hasUtf8Bom
        ? blob
        : new Blob([new TextEncoder().encode("\uFEFF"), blob], {
            type: blob.type || "text/csv;charset=utf-8",
          });
      const url = URL.createObjectURL(csv);
      const link = document.createElement("a");
      link.href = url;
      link.download = filename;
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.setTimeout(() => URL.revokeObjectURL(url), 0);
    });

  return (
    <main className="page history-page">
      <header className="page-header">
        <div>
          <h1>History</h1>
          <p className="hint">Reopen, export or delete past searches.</p>
        </div>
        <button type="button" className="btn btn-primary" onClick={() => void download("/contacts/export", "contacts.csv")}>
          Export contacts CSV
        </button>
      </header>

      {(error || runsQuery.error) && <p className="panel" role="alert">{error || (runsQuery.error instanceof Error ? runsQuery.error.message : "Unable to load searches.")}</p>}
      {runsQuery.isLoading && <p className="hint">Loading…</p>}
      {runs?.length === 0 && <p className="hint">No searches yet.</p>}

      {runs?.map((run) => (
        <article key={run.id} className="panel history-card">
          <div className="history-card-info">
            <strong>{formatDate(run.created_at)}</strong>
            <p className="hint">{run.status} · {run.search_language} · up to {run.max_items} people</p>
          </div>
          <div className="history-card-actions">
            <button type="button" className="btn btn-ghost" onClick={() => void toggle(run.id)}>
              {openId === run.id ? "Hide leads" : "Open leads"}
            </button>
            <button type="button" className="btn btn-ghost" onClick={() => void download(`/searches/${run.id}/export`, `leads-${run.id}.csv`)}>
              Export leads CSV
            </button>
            <button type="button" className="btn btn-ghost" onClick={() => void remove(run.id)}>Delete</button>
          </div>

          {openId === run.id && (
            <div className="history-card-leads">
              {leads.length === 0 && <p className="hint">This search has no leads.</p>}
              {leads.map((lead) => (
                <div key={lead.id} className="border-t border-[var(--line)] py-3">
                  <strong>{lead.name}</strong>{" "}
                  <small>{lead.fit_score == null ? "Not scored" : `${Math.round(lead.fit_score)} fit`}</small>
                  <p>{[lead.role, lead.company_name].filter(Boolean).join(" · ")}</p>
                  {lead.linkedin_url && <a href={lead.linkedin_url} target="_blank" rel="noreferrer">LinkedIn profile</a>}
                </div>
              ))}
            </div>
          )}
        </article>
      ))}
    </main>
  );
}