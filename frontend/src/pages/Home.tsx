import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { conversationState, matchContact } from "../components/PersonChat";
import { api, Prospect, SalesRun, TrackedContact } from "../lib/api";
import { useAuth } from "../lib/auth";

function boardPerson(run: SalesRun, index: number, prospect: Prospect, contacts: TrackedContact[]) {
  const state = conversationState(matchContact(run.id, index, prospect, contacts));
  const stage = state.id === "replied" ? "replied" : state.id === "sent" || state.id === "due" ? "waiting" : "found";
  return {
    key: `${run.id}:${index}`,
    name: prospect.name || "Unknown prospect",
    detail: [prospect.title, prospect.company].filter(Boolean).join(" · "),
    search: run.name,
    score: prospect.fit_score ?? null,
    stage,
    href: `/results/${run.id}?chat=${index}`,
  };
}

function PipelineColumn({ title, people, empty }: { title: string; people: ReturnType<typeof boardPerson>[]; empty: string }) {
  const shown = people.slice(0, 4);
  return (
    <div className="pipeline-column">
      <header><span>{title}</span><strong>{people.length}</strong></header>
      {shown.length === 0 ? <p>{empty}</p> : shown.map((person) => (
        <Link className="pipeline-card" key={person.key} to={person.href}>
          <strong>{person.name}</strong>
          <small>{person.detail || person.search}</small>
          {person.score != null && <em>{Math.round(person.score)} fit</em>}
        </Link>
      ))}
      {people.length > shown.length && <small className="pipeline-more">+{people.length - shown.length} more in search history</small>}
    </div>
  );
}

function Arrow() {
  return <svg aria-hidden="true" viewBox="0 0 24 24" className="action-arrow"><path d="M5 12h14M13 6l6 6-6 6" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" /></svg>;
}

function SearchGlyph({ className = "" }: { className?: string }) {
  return <svg aria-hidden="true" viewBox="0 0 24 24" className={className}><circle cx="10.8" cy="10.8" r="6.2" fill="none" stroke="currentColor" strokeWidth="1.7" /><path d="m15.5 15.5 4.2 4.2" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" /></svg>;
}

export default function Home() {
  const { session } = useAuth();
  const [runs, setRuns] = useState<SalesRun[]>([]);
  const [contacts, setContacts] = useState<TrackedContact[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    Promise.all([api.listRuns(), api.listContacts()])
      .then(([nextRuns, nextContacts]) => {
        setRuns(nextRuns);
        setContacts(nextContacts);
      })
      .catch((err) => setError(err instanceof Error ? err.message : "Failed to load searches"))
      .finally(() => setLoading(false));
  }, []);

  const completed = runs.filter((run) => run.status === "completed").length;
  const active = runs.filter((run) => run.status === "running" || run.status === "pending").length;
  const prospects = runs.reduce((sum, run) => sum + (run.prospects?.length || 0), 0);
  const recent = runs.slice(0, 5);
  const latestCompleted = runs.find((run) => run.status === "completed" && (run.prospects || []).length > 0);
  const board = runs.flatMap((run) => run.status === "completed" ? (run.prospects || []).map((prospect, index) => boardPerson(run, index, prospect, contacts)) : []);
  const found = board.filter((person) => person.stage === "found").sort((a, b) => (b.score ?? -1) - (a.score ?? -1));
  const waiting = board.filter((person) => person.stage === "waiting");
  const replied = board.filter((person) => person.stage === "replied");
  const contactedTotal = waiting.length + replied.length;
  const replyRate = contactedTotal === 0 ? null : Math.round((replied.length / contactedTotal) * 100);
  const best = found[0];
  const due = contacts.filter((contact) => {
    if (contact.status === "follow_up_due") return true;
    if (!["awaiting_reply", "contacted"].includes(contact.status) || !contact.follow_up_at) return false;
    return new Date(contact.follow_up_at).getTime() <= Date.now();
  }).length;

  return (
    <div className="page home-page">
      <div className="home-heading">
        <div>
          <span className="eyebrow">SALES WORKSPACE</span>
          <h1>Welcome back, {session?.name?.split(" ")[0] || "there"}</h1>
          <p className="hint">Find the right people. Start a search or pick up where you left off.</p>
        </div>
        <Link className="btn btn-primary home-new-search" to="/find">＋ <span>New search</span></Link>
      </div>

      <section className="home-stats" aria-label="Prospecting overview">
        <div className="home-stat"><span className="stat-symbol stat-symbol-teal"><SearchGlyph /></span><div><span className="stat-label">Searches</span><strong>{loading ? "…" : runs.length}</strong></div></div>
        <div className="home-stat"><span className="stat-symbol stat-symbol-green">✓</span><div><span className="stat-label">Completed</span><strong>{loading ? "…" : completed}</strong></div></div>
        <div className="home-stat"><span className="stat-symbol stat-symbol-amber">◷</span><div><span className="stat-label">In progress</span><strong>{loading ? "…" : active}</strong></div></div>
        <div className="home-stat"><span className="stat-symbol stat-symbol-blue">◎</span><div><span className="stat-label">People found</span><strong>{loading ? "…" : prospects}</strong></div></div>
      </section>

      <section className="panel pipeline-panel" aria-label="Sales pipeline">
        <div className="panel-head">
          <div>
            <h2>Sales pipeline</h2>
            <p className="section-caption">Everyone from your searches, from first match to reply.</p>
          </div>
          <div className="pipeline-rate">
            <span>Reply rate</span>
            <strong>{loading || replyRate == null ? "—" : `${replyRate}%`}</strong>
          </div>
        </div>
        {best && (
          <Link className="pipeline-best" to={best.href}>
            <span>Best person to contact now</span>
            <strong>{best.name}</strong>
            <small>{best.detail || best.search}{best.score != null ? ` · ${Math.round(best.score)} fit` : ""}</small>
          </Link>
        )}
        <div className="pipeline-board">
          <PipelineColumn title="Found" people={found} empty="New matches show up here." />
          <PipelineColumn title="Waiting for reply" people={waiting} empty="Sent emails show up here." />
          <PipelineColumn title="Replied" people={replied} empty="Email replies land here on their own." />
        </div>
      </section>

      <section className="home-section">
        <div className="section-heading"><div><h2>Pick up where you left off</h2><p>Useful next steps for your prospecting.</p></div></div>
        <div className="quick-grid">
          <Link className={due > 0 ? "quick-card quick-card-primary" : "quick-card"} to="/outreach?view=contacted">
            <span className="quick-icon">!</span><span className="quick-card-copy"><strong>{loading ? "Follow-ups" : due > 0 ? `${due} follow-up${due === 1 ? "" : "s"} due` : "No follow-ups due"}</strong><small>{due > 0 ? "Reply or send the next message. This is today’s work." : "People you already contacted will show here when a follow-up is due."}</small></span><Arrow />
          </Link>
          <Link className={due > 0 ? "quick-card" : "quick-card quick-card-primary"} to="/find">
            <span className="quick-icon">＋</span><span className="quick-card-copy"><strong>Find new prospects</strong><small>Build a target profile and discover matching people.</small></span><Arrow />
          </Link>
          <Link className="quick-card" to="/outreach">
            <span className="quick-icon quick-icon-soft">P</span><span className="quick-card-copy"><strong>Prospect workspace</strong><small>{latestCompleted ? `${(latestCompleted.prospects || []).length} people from ${latestCompleted.name}. Draft, send, and record replies here.` : "Draft messages, mark them sent, and record replies in one place."}</small></span><Arrow />
          </Link>
        </div>
      </section>

      <section className="panel home-activity">
        <div className="panel-head"><div><h2>Recent searches</h2><p className="section-caption">Your latest prospecting activity</p></div><Link to="/results" className="view-all">View all <span aria-hidden="true">→</span></Link></div>
        {error && <p className="error" role="alert">{error}</p>}
        {loading ? <div className="empty-state" aria-live="polite">Loading searches…</div> : recent.length === 0 ? (
          <div className="empty-state"><span className="empty-icon"><SearchGlyph /></span><strong>No searches yet</strong><span>Your searches and matching prospects will show up here.</span><Link className="btn btn-primary" to="/find">Create your first search</Link></div>
        ) : (
          <div className="activity-list">
            {recent.map((run) => <Link className="activity-row" key={run.id} to={`/results/${run.id}`}>
              <span className="activity-icon"><SearchGlyph /></span>
              <span className="activity-main"><strong>{run.name}</strong><small>{new Date(run.created_at).toLocaleDateString()} <span>·</span> {(run.prospects || []).length} prospects</small></span>
              <span className={`status ${run.status}`}>{run.status}</span><span className="row-chevron" aria-hidden="true">›</span>
            </Link>)}
          </div>
        )}
      </section>
    </div>
  );
}
