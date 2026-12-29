import { useState } from "react";
import { useQuery } from "@tanstack/react-query";

interface Insight {
  id: string;
  category: string;
  channel: string;
  outcome: string;
  observation: string;
}

function authHeaders() {
  return { Authorization: `Bearer ${localStorage.getItem("access_token")}` };
}

export default function Insights() {
  const [category, setCategory] = useState("");
  const [channel, setChannel] = useState("");
  const [outcome, setOutcome] = useState("");
  const [error, setError] = useState("");

  const query = useQuery({
    queryKey: ["insights"],
    queryFn: async () => {
      const res = await fetch("/api/v1/insights?limit=100", { headers: authHeaders() });
      if (!res.ok) throw new Error(`Couldn’t load lessons (${res.status}).`);
      return (await res.json()) as Insight[];
    },
    refetchOnMount: "always",
  });

  const all = query.data || [];
  const categories = [...new Set(all.map((item) => item.category))].sort();
  const visible = all.filter(
    (item) =>
      (!category || item.category === category) &&
      (!channel || item.channel === channel) &&
      (!outcome || item.outcome === outcome),
  );

  async function remove(id: string) {
    if (!window.confirm("Delete this lesson?")) return;
    setError("");
    try {
      const res = await fetch(`/api/v1/insights/${id}`, { method: "DELETE", headers: authHeaders() });
      if (!res.ok) throw new Error(`Couldn’t delete the lesson (${res.status}).`);
      await query.refetch();
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Couldn’t delete the lesson.");
    }
  }

  const filter = (label: string, value: string, set: (v: string) => void, options: string[]) => (
    <div className="field">
      <label htmlFor={label}>{label}</label>
      <select id={label} value={value} onChange={(e) => set(e.target.value)}>
        <option value="">All</option>
        {options.map((o) => (
          <option key={o} value={o}>{o.replace(/_/g, " ")}</option>
        ))}
      </select>
    </div>
  );

  return (
    <main className="page">
      <header className="page-header">
        <div>
          <h1>Insights</h1>
          <p className="hint">Lessons from replies. New drafts use the latest ones for the same channel.</p>
        </div>
      </header>

      <div className="flex gap-4 mb-6 max-sm:flex-col">
        {filter("Category", category, setCategory, categories)}
        {filter("Channel", channel, setChannel, ["email", "linkedin"])}
        {filter("Outcome", outcome, setOutcome, ["interested", "not_now", "wrong_person", "unsubscribe", "unknown"])}
      </div>

      {(error || query.error) && <p className="panel" role="alert">{error || query.error?.message}</p>}
      {query.isLoading && <p className="hint">Loading…</p>}
      {query.data && visible.length === 0 && (
        <p className="hint">No lessons here. Save one from a reply on the Contacted page.</p>
      )}

      {visible.map((item) => (
        <article key={item.id} className="panel mb-6">
          <p>{item.observation}</p>
          <p className="hint">{item.category} · {item.channel} · {item.outcome.replace(/_/g, " ")}</p>
          <button type="button" className="btn btn-ghost" onClick={() => void remove(item.id)}>Delete</button>
        </article>
      ))}
    </main>
  );
}
