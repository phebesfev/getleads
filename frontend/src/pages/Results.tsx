import { useEffect, useMemo, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";

interface SearchRun {
  id: string;
  profile_id: string;
  status: string;
  search_language: string;
  max_items: number;
  created_at: string;
  progress: number;
  current_step: string | null;
  error: string | null;
}

interface Lead {
  id: string;
  name: string;
  role: string;
  company_name: string;
  linkedin_url: string;
  fit_score: number | null;
  fit_reason: string | null;
  factors: Record<string, number>;
  claims: Array<Record<string, string>>;
  unknowns: string[];
}

interface Profile {
  company_name: string;
  product_description: string;
  industry: string;
  location: string;
  target_roles: string[];
  pain_points: string[];
}

const SEARCH_STAGES = [
  { id: "planning_search", label: "Prepare your search", detail: "Turn the profile into a buyer search." },
  { id: "discovering_leads", label: "Find matching people", detail: "Search websites, directories, news, LinkedIn people, and LinkedIn company pages together." },
  { id: "keeping_matching_buyers", label: "Keep matching buyers", detail: "Keep a person only when the page names them and their company." },
  { id: "deduplicating_and_saving", label: "Clean the results", detail: "Remove duplicates and people already contacted." },
  { id: "scoring_leads", label: "Assess fit", detail: "Score each person and company against the profile." },
];

const FACTOR_LABELS: Record<string, string> = {
  role_fit: "Role fit",
  company_fit: "Company fit",
  pain_match: "Pain match",
  seniority: "Seniority",
  reachability: "Reachability",
};

function authHeaders(): HeadersInit {
  const token = localStorage.getItem("access_token");
  return token ? { Authorization: `Bearer ${token}` } : {};
}

async function readJson<T>(path: string): Promise<T> {
  const response = await fetch(`/api/v1${path}`, { headers: authHeaders() });
  const payload = await response.json().catch(() => null);
  if (!response.ok) {
    throw new Error(payload?.error?.message || payload?.detail || `Request failed (${response.status}).`);
  }
  return payload as T;
}

function formatDate(value?: string) {
  if (!value) return "Not available";
  const date = new Date(/(Z|[+-]\d\d:\d\d)$/.test(value) ? value : `${value}Z`);
  return Number.isNaN(date.getTime()) ? value : date.toLocaleString();
}

function formatElapsed(startedAt: string, now: number) {
  const seconds = Math.max(0, Math.floor((now - new Date(/(Z|[+-]\d\d:\d\d)$/.test(startedAt) ? startedAt : `${startedAt}Z`).getTime()) / 1000));
  const minutes = Math.floor(seconds / 60);
  return minutes ? `${minutes}m ${String(seconds % 60).padStart(2, "0")}s` : `${seconds}s`;
}

function fitLabel(score?: number | null) {
  if (score == null) return "Not scored";
  if (score >= 85) return "Excellent fit";
  if (score >= 70) return "Strong fit";
  if (score >= 50) return "Possible fit";
  return "Low fit";
}

function initials(name?: string) {
  return (name || "?").trim().split(/\s+/).slice(0, 2).map((part) => part[0]).join("").toUpperCase();
}

function isLinkedIn(url: string) {
  return url.toLowerCase().includes("linkedin.com");
}

function rememberLeads(runId: string, title: string, leads: Lead[]) {
  const storageKey = "getleads_search_history";
  try {
    const previous = JSON.parse(localStorage.getItem(storageKey) || "[]") as Array<Record<string, unknown>>;
    const next = [
      { runId, title, searchLanguage: "en", createdAt: new Date().toISOString(), leads },
      ...previous.filter((item) => item.runId !== runId),
    ].slice(0, 20);
    localStorage.setItem(storageKey, JSON.stringify(next));
  } catch {
    // A damaged browser copy does not block the results list.
  }
}

export default function Results() {
  const { runId } = useParams();
  const navigate = useNavigate();
  const [run, setRun] = useState<SearchRun | null>(null);
  const [leads, setLeads] = useState<Lead[]>([]);
  const [profile, setProfile] = useState<Profile | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [now, setNow] = useState(Date.now());

  useEffect(() => {
    const timer = window.setInterval(() => setNow(Date.now()), 1000);
    return () => window.clearInterval(timer);
  }, []);

  useEffect(() => {
    if (!runId) return;
    const currentRunId = runId;
    let active = true;
    let timer = 0;

    async function load() {
      try {
        const nextRun = await readJson<SearchRun>(`/searches/${currentRunId}`);
        const nextLeads = await readJson<Lead[]>(`/searches/${currentRunId}/leads`);
        const nextProfile = nextRun.profile_id
          ? await readJson<Profile>(`/profiles/${nextRun.profile_id}`).catch(() => null)
          : null;
        if (!active) return;
        setRun(nextRun);
        setLeads(nextLeads);
        setError("");
        if (nextProfile) setProfile(nextProfile);
        rememberLeads(currentRunId, nextProfileTitle(nextProfile, nextRun), nextLeads);
        if (nextRun.status !== "pending" && nextRun.status !== "running") {
          window.clearInterval(timer);
        }
      } catch (caught) {
        if (active) setError(caught instanceof Error ? caught.message : "Could not load this search.");
      } finally {
        if (active) setLoading(false);
      }
    }

    void load();
    timer = window.setInterval(() => {
      void load();
    }, 2500);
    return () => {
      active = false;
      window.clearInterval(timer);
    };
  }, [runId]);

  const isActive = run?.status === "pending" || run?.status === "running";
  const scored = leads.filter((lead) => lead.fit_score != null);
  const averageScore = scored.length
    ? Math.round(scored.reduce((sum, lead) => sum + (lead.fit_score || 0), 0) / scored.length)
    : null;
  const sortedLeads = useMemo(
    () => [...leads].sort((a, b) => (b.fit_score ?? -1) - (a.fit_score ?? -1)),
    [leads],
  );
  const stageIndex = SEARCH_STAGES.findIndex((stage) => stage.id === run?.current_step);
  const title = profile?.company_name || "Search results";

  useEffect(() => {
    if (!isActive) return;
    setLoading(false);
  }, [isActive]);

  if (loading && !run) {
    return (
      <main className="page result-detail-page">
        <div className="result-empty"><span className="result-spinner" /><p>Loading search results…</p></div>
      </main>
    );
  }

  if (!run) {
    return (
      <main className="page result-detail-page">
        <div className="result-breadcrumb"><Link to="/results">Search history</Link><span>/</span><span>Search details</span></div>
        <section className="card result-error">
          <h2>Could not load this search</h2>
          <p>{error || "This search may have been removed."}</p>
          <Link className="btn btn-secondary" to="/results">Back to search history</Link>
        </section>
      </main>
    );
  }

  return (
    <main className="page result-detail-page">
      <div className="result-breadcrumb"><Link to="/results">Search history</Link><span>/</span><span>Search details</span></div>
      <div className="result-title-row">
        <div className="result-title-copy">
          <span className="eyebrow">SEARCH RESULTS</span>
          <h1>{title}</h1>
          <p className="hint">Prospects for <strong>{title}</strong></p>
        </div>
        <div className="result-actions">
          <Link className="btn btn-secondary" to="/results">All searches</Link>
          <Link className="btn btn-primary" to="/find">New search</Link>
        </div>
      </div>

      {error && <div className="card result-error result-inline-error" role="alert"><p>{error}</p></div>}

      {isActive && (
        <section className="result-progress" aria-label="Prospect search progress">
          <div className="result-progress-top">
            <div className="result-spinner" aria-hidden="true" />
            <div className="result-progress-copy">
              <div className="result-progress-heading">
                <strong aria-live="polite">{stageIndex >= 0 ? SEARCH_STAGES[stageIndex].label : "Your search is running"}</strong>
                <span className="progress-live-label">IN PROGRESS</span>
              </div>
              <p>{stageIndex >= 0 ? SEARCH_STAGES[stageIndex].detail : "Results will appear here as soon as they are ready."}</p>
            </div>
            <div className="result-elapsed"><small>ELAPSED</small><strong>{formatElapsed(run.created_at, now)}</strong></div>
          </div>
          <div className="result-indeterminate-track" aria-hidden="true"><span /></div>
          <ol className="result-stage-list">
            {SEARCH_STAGES.map((stage, index) => {
              const stageState = stageIndex < 0 ? "upcoming" : index < stageIndex ? "done" : index === stageIndex ? "active" : "upcoming";
              return (
                <li key={stage.id} className={`result-stage ${stageState}`}>
                  <span className="result-stage-marker">{stageState === "done" ? "✓" : stageState === "active" ? <i /> : index + 1}</span>
                  <div>
                    <strong>{stage.label}</strong>
                    <small>{stageState === "done" ? "Complete" : stage.detail}</small>
                  </div>
                </li>
              );
            })}
          </ol>
        </section>
      )}

      <section className="result-overview" aria-label="Search summary">
        <div className="overview-item"><span className="overview-label">MATCHED PROSPECTS</span><strong>{leads.length}</strong><small>people in this search</small></div>
        <div className="overview-item"><span className="overview-label">AVERAGE FIT</span><strong>{averageScore == null ? "..." : `${averageScore}`}</strong><small>{averageScore == null ? "Scores appear when available" : "across scored prospects"}</small></div>
        <div className="overview-item"><span className="overview-label">LAST UPDATED</span><strong className="overview-date">{formatDate(run.created_at)}</strong><small>{run.status}</small></div>
      </section>

      {profile && (
        <details className="target-profile icp-review" open={!isActive}>
          <summary className="icp-review-summary">
            <div>
              <span className="eyebrow">DEFINED ICP</span>
              <h2>Ideal customer profile used for this search</h2>
              <p>Open this anytime to see the profile that produced these prospects.</p>
            </div>
            <span className="icp-review-toggle" aria-hidden="true">View ICP</span>
          </summary>
          <div className="icp-review-body">
            <div className="icp-review-field"><span className="icp-review-label">Company</span><div className="icp-review-value">{profile.company_name}</div></div>
            <div className="icp-review-field"><span className="icp-review-label">What you sell</span><div className="icp-review-value"><p>{profile.product_description}</p></div></div>
            <div className="icp-review-field"><span className="icp-review-label">Target roles</span><div className="target-tags">{profile.target_roles.map((role) => <span className="target-tag" key={role}>{role}</span>)}</div></div>
            <div className="icp-review-field"><span className="icp-review-label">Industry</span><div className="icp-review-value">{profile.industry || "Not listed"}</div></div>
            <div className="icp-review-field"><span className="icp-review-label">Geography</span><div className="icp-review-value">{profile.location || "Not listed"}</div></div>
          </div>
        </details>
      )}

      {run.status === "failed" && (
        <section className="card result-error">
          <h2>Search could not finish</h2>
          <p>{run.error || "The search stopped before results were ready."}</p>
          <Link className="btn btn-primary" to="/find">Start another search</Link>
        </section>
      )}

      {!isActive && run.status !== "failed" && sortedLeads.length === 0 && (
        <section className="card result-empty">
          <h2>No prospects found</h2>
          <p>Try adjusting the roles, organization types, or search geography in your profile.</p>
          <Link className="btn btn-primary" to="/find">Start a new search</Link>
        </section>
      )}

      {sortedLeads.length > 0 && (
        <section className="prospect-section">
          <div className="prospect-section-heading">
            <div>
              <h2>{isActive ? "Prospects found so far" : "Matched prospects"} <span>{sortedLeads.length}</span></h2>
              <p>Each card shows the person or company, the fit score, and why they match.</p>
            </div>
          </div>
          <div className="prospect-list">
            {sortedLeads.map((lead, index) => {
              const score = lead.fit_score == null ? null : Math.max(0, Math.min(100, Math.round(lead.fit_score)));
              const ringStyle = score == null ? undefined : { background: `conic-gradient(#0b978b ${score * 3.6}deg, #e5eeee 0deg)` };
              const companyPage = lead.role === "Company page";
              const factors = Object.entries(lead.factors || {}).filter(([key]) => key in FACTOR_LABELS);
              return (
                <article className="prospect-card" key={lead.id}>
                  <div className="prospect-rank">{String(index + 1).padStart(2, "0")}</div>
                  <div className="prospect-content">
                    <div className="prospect-identity">
                      <div className="prospect-avatar" aria-hidden="true">{initials(lead.name)}</div>
                      <div className="prospect-heading">
                        <h3>{lead.name || "Unknown prospect"}</h3>
                        <p>
                          {companyPage
                            ? "LinkedIn company account"
                            : lead.linkedin_url && !isLinkedIn(lead.linkedin_url)
                              ? `Public website, directory, or news / ${[lead.role, lead.company_name].filter(Boolean).join(" / ")}`
                              : [lead.role, lead.company_name].filter(Boolean).join(" / ")}
                        </p>
                      </div>
                      <div className="prospect-score-block">
                        {score == null ? <div className="fit-ring fit-ring-empty"><span>?</span></div> : (
                          <div className="fit-ring" style={ringStyle}><span><span className="fit-score-text">{score}<small>/100</small></span></span></div>
                        )}
                        <span className="fit-label">{fitLabel(score)}</span>
                      </div>
                    </div>
                    {lead.fit_reason && (
                      <div className="fit-reason">
                        <span className="fit-reason-label">Why this person matches</span>
                        <p>{lead.fit_reason}</p>
                      </div>
                    )}
                    {(factors.length > 0 || lead.claims.length > 0 || lead.unknowns.length > 0) && (
                      <details className="score-details">
                        <summary>How this score was assessed</summary>
                        {factors.length > 0 && (
                          <div className="score-factor-list">
                            {factors.map(([key, value]) => {
                              const points = Math.max(0, Math.min(20, Math.round(value)));
                              return (
                                <div className="score-factor" key={key}>
                                  <span>{FACTOR_LABELS[key]}</span>
                                  <span className="score-factor-points">{points}<small>/20</small></span>
                                  <span className="score-factor-track"><span style={{ width: `${(points / 20) * 100}%` }} /></span>
                                </div>
                              );
                            })}
                          </div>
                        )}
                        {lead.claims.length > 0 && (
                          <div className="scoring-notes">
                            <strong>Profile evidence</strong>
                            <ul>{lead.claims.map((claim, claimIndex) => <li key={`${claim.source_url}-${claimIndex}`}>{claim.claim}{claim.source_url ? <> · <a href={claim.source_url} target="_blank" rel="noreferrer">Source</a></> : null}</li>)}</ul>
                          </div>
                        )}
                        {lead.unknowns.length > 0 && (
                          <div className="scoring-notes scoring-gaps">
                            <strong>Still unconfirmed</strong>
                            <ul>{lead.unknowns.map((item) => <li key={item}>{item}</li>)}</ul>
                          </div>
                        )}
                      </details>
                    )}
                    <div className="prospect-footer">
                      <span className="prospect-location">{lead.company_name || "Company not listed"}</span>
                      <div className="prospect-footer-actions">
                        <button
                          type="button"
                          className="btn btn-primary btn-sm"
                          onClick={() => navigate("/outreach", { state: { runId: run.id, leadId: lead.id } })}
                        >
                          Open chat
                        </button>
                        {lead.linkedin_url && (
                          <a className="linkedin-link" href={lead.linkedin_url} target="_blank" rel="noreferrer">
                            {isLinkedIn(lead.linkedin_url) ? (companyPage ? "View LinkedIn company" : "View LinkedIn profile") : "Open source"}
                          </a>
                        )}
                      </div>
                    </div>
                  </div>
                </article>
              );
            })}
          </div>
        </section>
      )}
    </main>
  );
}

function nextProfileTitle(profile: Profile | null, run: SearchRun) {
  return profile?.company_name || `Search ${run.id.slice(0, 8)}`;
}
