import { useEffect, useState, type MouseEvent, type ReactNode } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";
import PersonChat, { conversationState, matchContact, type ConversationId } from "../components/PersonChat";
import { api, SalesRun, Prospect, IcpInput, TrackedContact } from "../lib/api";

function formatDate(value?: string) {
  if (!value) return "Not available";
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? value : new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" }).format(date);
}

function formatElapsed(startedAt: string, now: number) {
  const seconds = Math.max(0, Math.floor((now - new Date(startedAt).getTime()) / 1000));
  const minutes = Math.floor(seconds / 60);
  return minutes ? `${minutes}m ${String(seconds % 60).padStart(2, "0")}s` : `${seconds}s`;
}

const SEARCH_STAGES = [
  { id: "research", label: "Scan the market", detail: "Google research for organizations that show the opportunity gap your offer fills." },
  { id: "plan", label: "Prepare your search", detail: "Turn ICP roles, industries, gaps, and locations into focused search criteria." },
  { id: "discover", label: "Find matching people", detail: "Search websites, directories, news, LinkedIn people, and LinkedIn company pages together." },
  { id: "filter", label: "Clean the results", detail: "Remove duplicate profiles and people already in your contacted list." },
  { id: "enrich", label: "Check profile details", detail: "Look for useful contact details where they are available." },
  { id: "company_research", label: "Verify company context", detail: "Check public company sources before deciding whether the use case fits." },
  { id: "score", label: "Assess fit", detail: "Compare each profile and company evidence with your ICP." },
  { id: "widen", label: "Search for stronger matches", detail: "If the first candidates are weak, run focused research for better leads." },
];

function SearchIcon() {
  return <svg aria-hidden="true" viewBox="0 0 24 24" className="results-search-icon"><circle cx="10.8" cy="10.8" r="6.2" fill="none" stroke="currentColor" strokeWidth="1.7" /><path d="m15.5 15.5 4.2 4.2" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" /></svg>;
}

function initials(name?: string) {
  return (name || "?").trim().split(/\s+/).slice(0, 2).map((part) => part[0]).join("").toUpperCase();
}

function IcpField({ label, children }: { label: string; children: ReactNode }) {
  if (children == null || children === false) return null;
  return (
    <div className="icp-review-field">
      <span className="icp-review-label">{label}</span>
      <div className="icp-review-value">{children}</div>
    </div>
  );
}

function IcpChipList({ items }: { items?: string[] }) {
  if (!items?.length) return null;
  return (
    <div className="target-tags">
      {items.map((item, index) => (
        <span className="target-tag" key={`${item}-${index}`}>{item}</span>
      ))}
    </div>
  );
}

function DefinedIcpPanel({ icp, defaultOpen = false }: { icp: IcpInput; defaultOpen?: boolean }) {
  return (
    <details id="defined-icp" className="target-profile icp-review" open={defaultOpen}>
      <summary className="icp-review-summary">
        <div>
          <span className="eyebrow">DEFINED ICP</span>
          <h2>Ideal customer profile used for this search</h2>
          <p>Open this anytime to see the exact ICP that produced these prospects.</p>
        </div>
        <span className="icp-review-toggle" aria-hidden="true">View ICP</span>
      </summary>
      <div className="icp-review-body">
        <IcpField label="Company">{icp.company_name}</IcpField>
        <IcpField label="What you sell">
          {icp.product_description ? <p>{icp.product_description}</p> : null}
        </IcpField>
        <IcpField label="Target roles"><IcpChipList items={icp.target_roles} /></IcpField>
        <IcpField label="Industries"><IcpChipList items={icp.target_industries} /></IcpField>
        <IcpField label="Geographies"><IcpChipList items={icp.target_geographies} /></IcpField>
        <IcpField label="Organization types"><IcpChipList items={icp.customer_org_types} /></IcpField>
        <IcpField label="Opportunity gaps"><IcpChipList items={icp.opportunity_gaps} /></IcpField>
        <IcpField label="Pain points"><IcpChipList items={icp.pain_points} /></IcpField>
        <IcpField label="Company size">{icp.company_size || null}</IcpField>
        <IcpField label="Extra criteria">
          {icp.extra_criteria ? <p>{icp.extra_criteria}</p> : null}
        </IcpField>
        <IcpField label="Search language">
          {icp.search_language
            ? icp.search_language === "both"
              ? "English and Amharic"
              : icp.search_language.charAt(0).toUpperCase() + icp.search_language.slice(1)
            : null}
        </IcpField>
        <IcpField label="Max prospects">{icp.max_items != null ? String(icp.max_items) : null}</IcpField>
        {!!icp.google_queries?.length && (
          <IcpField label="Google research queries">
            <ul className="icp-review-list">
              {icp.google_queries.map((query, index) => (
                <li key={`${query}-${index}`}>{query}</li>
              ))}
            </ul>
          </IcpField>
        )}
      </div>
    </details>
  );
}

/** Confirm code like askuala-link-4821 (no date; spaces -> hyphens; 4 random digits). */
function buildDeleteConfirmCode(run: SalesRun): string {
  const raw = (run.name || run.icp.company_name || "search").trim();
  const withoutDate = raw
    .replace(/\s*[-–—]\s*\d{4}-\d{2}-\d{2}(?:[ T]\d{1,2}:\d{2}(?::\d{2})?)?\s*$/i, "")
    .replace(/\s+\d{4}-\d{2}-\d{2}(?:[ T]\d{1,2}:\d{2}(?::\d{2})?)?\s*$/i, "")
    .trim() || raw;
  const slug = withoutDate
    .toLowerCase()
    .normalize("NFKD")
    .replace(/[^\w\s-]/g, "")
    .trim()
    .replace(/[\s_]+/g, "-")
    .replace(/-+/g, "-")
    .replace(/^-|-$/g, "") || "search";
  const digits = String(Math.floor(1000 + Math.random() * 9000));
  return `${slug}-${digits}`;
}

function fitLabel(score?: number) {
  if (score == null) return "Not scored";
  if (score >= 85) return "Excellent fit";
  if (score >= 70) return "Strong fit";
  if (score >= 50) return "Possible fit";
  return "Low fit";
}

function ProspectCard({ prospect, index, contact, onOpenChat }: { prospect: Prospect; index: number; contact?: TrackedContact; onOpenChat: () => void }) {
  const conversation = conversationState(contact);
  const preview = contact?.reply_text || contact?.last_message || contact?.first_message || "";
  const score = prospect.fit_score == null ? null : Math.max(0, Math.min(100, Math.round(prospect.fit_score)));
  const ringStyle = score == null ? undefined : { background: `conic-gradient(#0b978b ${score * 3.6}deg, #e5eeee 0deg)` };
  const details = prospect.lead_kind === "company"
    ? ["LinkedIn company account"]
    : [prospect.title, prospect.company].filter(Boolean);
  const factorLabels: Record<string, string> = {
    role_authority: "Role relevance",
    product_use_case: "Product use case",
    industry_market: "Industry match",
    geography: "Geography",
    evidence_quality: "Profile evidence",
  };
  const factorMax: Record<string, number> = { role_authority: 25, product_use_case: 35, industry_market: 20, geography: 10, evidence_quality: 10 };
  const factors = Object.entries(prospect.fit_breakdown || {}).filter(([key]) => key in factorLabels);
  const hasScoringNotes = factors.length > 0 || !!prospect.fit_evidence?.length || !!prospect.fit_gaps?.length || !!prospect.company_research?.length;

  return (
    <article className="prospect-card">
      <div className="prospect-rank">{String(index + 1).padStart(2, "0")}</div>
      <div className="prospect-content">
        <div className="prospect-identity">
          <div className="prospect-avatar" aria-hidden="true">{initials(prospect.name)}</div>
          <div className="prospect-heading">
            <h3>{prospect.name || "Unknown prospect"}</h3>
            <p>{details.length ? details.join(" / ") : "Role and company details unavailable"}</p>
          </div>
          <div className="prospect-score-block" aria-label={score == null ? "Fit score not available" : `Fit score ${score} out of 100: ${fitLabel(score)}`}>
            {score == null ? <div className="fit-ring fit-ring-empty"><span>?</span></div> : (
              <div className="fit-ring" style={ringStyle}><span><span className="fit-score-text">{score}<small>/100</small></span></span></div>
            )}
            <span className="fit-label">{fitLabel(score ?? undefined)}</span>
          </div>
        </div>

        <div className="contact-ready-row">
          <span className={`conversation-pill conversation-${conversation.id}`}>{conversation.label}</span>
          <span className={`ready-badge ${prospect.contact_ready ? "ready" : "wait"}`}>{prospect.contact_ready ? "Ready to contact" : "Not ready yet"}</span>
          {prospect.recommended_channel && <span className="channel-chip">Channel: {prospect.recommended_channel}</span>}
        </div>
        {preview && <p className="conversation-preview">{contact?.reply_text ? "Reply: " : "You: "}{preview}</p>}

        {prospect.fit_reason && <div className="fit-reason"><span className="fit-reason-label">Why this person matches</span><p>{prospect.fit_reason}</p></div>}
        {prospect.contact_ready && prospect.sales_strategy?.recommended_approach && <div className="fit-reason"><span className="fit-reason-label">How to approach</span><p>{prospect.sales_strategy.recommended_approach}</p></div>}
        {prospect.contact_ready && !!prospect.talking_points?.length && <div className="scoring-notes"><strong>Talking points</strong><ul>{prospect.talking_points.map((point, i) => <li key={`${i}-${point}`}>{point}</li>)}</ul></div>}
        {prospect.contact_ready && prospect.opener && <div className="opener-box"><span className="fit-reason-label">Suggested opener</span><p>{prospect.opener}</p></div>}
        {!prospect.contact_ready && !!prospect.missing_info?.length && <div className="scoring-notes scoring-gaps"><strong>Gather this before contacting</strong><ul>{prospect.missing_info.map((item, i) => <li key={`${i}-${item}`}>{item}</li>)}</ul></div>}
        {!prospect.contact_ready && !!prospect.recommended_next_steps?.length && <div className="scoring-notes"><strong>Next research steps</strong><ul>{prospect.recommended_next_steps.map((step, i) => <li key={`${i}-${step}`}>{step}</li>)}</ul></div>}

        {hasScoringNotes && <details className="score-details">
          <summary>How this score was assessed</summary>
          {factors.length > 0 && <div className="score-factor-list">{factors.map(([key, value]) => {
            const maximum = factorMax[key] || 100;
            const points = Math.max(0, Math.min(maximum, Math.round(value)));
            return <div className="score-factor" key={key}><span>{factorLabels[key]}</span><span className="score-factor-points">{points}<small>/{maximum}</small></span><span className="score-factor-track"><span style={{ width: `${(points / maximum) * 100}%` }} /></span></div>;
          })}</div>}
          {!!prospect.fit_evidence?.length && <div className="scoring-notes"><strong>Profile evidence</strong><ul>{prospect.fit_evidence.map((evidence, i) => <li key={`${i}-${evidence}`}>{evidence}</li>)}</ul></div>}
          {!!prospect.fit_gaps?.length && <div className="scoring-notes scoring-gaps"><strong>Still unconfirmed</strong><ul>{prospect.fit_gaps.map((gap, i) => <li key={`${i}-${gap}`}>{gap}</li>)}</ul></div>}
          {!!prospect.company_research?.length && <div className="scoring-notes"><strong>Company research sources</strong><ul>{prospect.company_research.map((source, i) => <li key={`${source.url}-${i}`}><a href={source.url} target="_blank" rel="noopener noreferrer">{source.title || source.url} &#8599;</a>{source.excerpt ? <p>{source.excerpt}</p> : null}</li>)}</ul></div>}
        </details>}

        <div className="prospect-footer">
          <span className="prospect-location">{prospect.location || "Location not listed"}</span>
          <div className="prospect-footer-actions">
            <button type="button" className="btn btn-primary btn-sm" onClick={onOpenChat}>Open chat</button>
            {prospect.phone && <a className="prospect-phone" href={`tel:${prospect.phone.replace(/[^\d+]/g, "")}`}>{prospect.phone}</a>}
            {prospect.email && <a className="prospect-phone" href={`mailto:${prospect.email}`}>{prospect.email}</a>}
            {prospect.linkedin_url && <a className="linkedin-link" href={prospect.linkedin_url} target="_blank" rel="noopener noreferrer"><span className="linkedin-mark" aria-hidden="true">in</span> {prospect.lead_kind === "company" ? "View LinkedIn company" : "View LinkedIn profile"} <span aria-hidden="true">&#8599;</span></a>}
            {prospect.website && <a className="linkedin-link" href={prospect.website} target="_blank" rel="noopener noreferrer">Company website <span aria-hidden="true">&#8599;</span></a>}
            {prospect.source_url && prospect.source_kind !== "linkedin_company" && prospect.source_url !== prospect.linkedin_url && <a className="linkedin-link" href={prospect.source_url} target="_blank" rel="noopener noreferrer">{prospect.source_kind === "news" ? "News" : prospect.source_kind === "directory" ? "Directory" : "Website"}: {prospect.source_title || "Source page"} <span aria-hidden="true">&#8599;</span></a>}
            {!prospect.linkedin_url && !prospect.source_url && <span className="linkedin-unavailable">No public profile link</span>}
          </div>
        </div>
      </div>
    </article>
  );
}

export default function Results() {
  const { runId } = useParams();
  const [params] = useSearchParams();
  const navigate = useNavigate();
  const [runs, setRuns] = useState<SalesRun[]>([]);
  const [moreCount, setMoreCount] = useState("3");
  const [startingMore, setStartingMore] = useState(false);
  const [moreError, setMoreError] = useState<string | null>(null);
  const [run, setRun] = useState<SalesRun | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loadingList, setLoadingList] = useState(true);
  const [loadingRun, setLoadingRun] = useState(Boolean(runId));
  const [now, setNow] = useState(Date.now());
  const [deleteTarget, setDeleteTarget] = useState<SalesRun | null>(null);
  const [deleteConfirmCode, setDeleteConfirmCode] = useState("");
  const [deleteConfirmInput, setDeleteConfirmInput] = useState("");
  const [deleting, setDeleting] = useState(false);
  const [deleteError, setDeleteError] = useState<string | null>(null);
  const [contacts, setContacts] = useState<TrackedContact[]>([]);
  const [chatIndex, setChatIndex] = useState<number | null>(null);
  const [peopleFilter, setPeopleFilter] = useState<"all" | ConversationId>("all");
  const [companyFilter, setCompanyFilter] = useState("all");

  const deleteTargetLabel = (deleteTarget?.name || deleteTarget?.icp.company_name || "this search").trim();
  const deleteCodeMatches =
    !!deleteConfirmCode &&
    deleteConfirmInput.trim().toLowerCase() === deleteConfirmCode.toLowerCase();

  function openDeleteConfirm(item: SalesRun, event?: MouseEvent) {
    event?.preventDefault();
    event?.stopPropagation();
    setDeleteTarget(item);
    setDeleteConfirmCode(buildDeleteConfirmCode(item));
    setDeleteConfirmInput("");
    setDeleteError(null);
  }

  function closeDeleteConfirm() {
    if (deleting) return;
    setDeleteTarget(null);
    setDeleteConfirmCode("");
    setDeleteConfirmInput("");
    setDeleteError(null);
  }

  async function confirmDeleteRun() {
    if (!deleteTarget || !deleteCodeMatches) return;
    setDeleting(true);
    setDeleteError(null);
    try {
      await api.deleteRun(deleteTarget.id);
      setRuns((previous) => previous.filter((item) => item.id !== deleteTarget.id));
      const deletedId = deleteTarget.id;
      setDeleteTarget(null);
      setDeleteConfirmCode("");
      setDeleteConfirmInput("");
      if (runId === deletedId) navigate("/results");
    } catch (err) {
      setDeleteError(err instanceof Error ? err.message : "Could not delete this search");
    } finally {
      setDeleting(false);
    }
  }

  useEffect(() => {
    let active = true;
    api.listRuns().then((items) => { if (active) setRuns(items); })
      .catch((err) => { if (active) setError(err instanceof Error ? err.message : "Failed to load searches"); })
      .finally(() => { if (active) setLoadingList(false); });
    return () => { active = false; };
  }, []);

  useEffect(() => {
    if (!runId) {
      setRun(null);
      setLoadingRun(false);
      setError(null);
      return;
    }
    let active = true;
    setRun(null);
    setLoadingRun(true);
    setError(null);
    api.getRun(runId).then((item) => { if (active) setRun(item); })
      .catch((err) => { if (active) setError(err instanceof Error ? err.message : "Failed to load this search"); })
      .finally(() => { if (active) setLoadingRun(false); });
    return () => { active = false; };
  }, [runId]);

  useEffect(() => {
    if (!runId || !run || (run.status !== "pending" && run.status !== "running")) return;
    let active = true;
    const timer = window.setInterval(() => {
      api.getRun(runId).then((item) => { if (active) setRun(item); })
        .catch((err) => { if (active) setError(err instanceof Error ? err.message : "Failed to refresh this search"); });
    }, 2500);
    return () => { active = false; window.clearInterval(timer); };
  }, [runId, run?.status]);

  const requestedChat = Number(params.get("chat"));
  useEffect(() => {
    if (!run || !Number.isInteger(requestedChat) || requestedChat < 0 || requestedChat >= run.prospects.length) return;
    setChatIndex(requestedChat);
  }, [run, requestedChat]);

  useEffect(() => {
    setMoreCount("3");
    setMoreError(null);
    setChatIndex(null);
    setPeopleFilter("all");
    setCompanyFilter("all");
  }, [runId]);

  useEffect(() => {
    if (!runId) return;
    let active = true;
    const load = () => {
      api.listContacts()
        .then((items) => { if (active) setContacts(items); })
        .catch(() => { if (active) setContacts([]); });
    };
    load();
    const timer = window.setInterval(load, 8000);
    return () => { active = false; window.clearInterval(timer); };
  }, [runId]);

  useEffect(() => {
    const timer = window.setInterval(() => setNow(Date.now()), 1000);
    return () => window.clearInterval(timer);
  }, []);

  async function findMoreProspects() {
    if (!run) return;
    const requested = Math.max(1, Math.min(100, Number(moreCount) || 3));
    setStartingMore(true);
    setMoreError(null);
    try {
      const nextIcp = { ...run.icp, max_items: requested };
      const nextRun = await api.createRun(nextIcp, `${run.name || run.icp.company_name} - more prospects`, { exclude_previous_for_icp: true });
      navigate(`/results/${nextRun.id}`);
    } catch (err) {
      setMoreError(err instanceof Error ? err.message : "Could not start another prospect search");
    } finally {
      setStartingMore(false);
    }
  }

  if (!runId) {
    return <div className="page result-detail-page">
      <div className="result-title-row"><div className="result-title-copy"><span className="eyebrow">SALES WORKSPACE</span><h1>Search history</h1><p className="hint">Review your prospect searches and return to their results.</p></div><div className="result-actions"><Link className="btn btn-primary" to="/find">New search</Link></div></div>
      {error && <div className="card result-error result-inline-error" role="alert"><p>{error}</p></div>}
      {loadingList ? <div className="result-empty"><span className="result-spinner" /><p>Loading search history&#8230;</p></div> : runs.length === 0 ? <section className="card result-empty"><div className="history-icon"><SearchIcon /></div><h2>No searches yet</h2><p>Start with an ICP to find people who may be a fit.</p><Link className="btn btn-primary" to="/find">Find prospects</Link></section> : <section className="card history-list" aria-label="Past searches">
        {runs.map((item) => {
          const title = item.name || item.icp.company_name || "Prospect search";
          return (
            <div className="history-row" key={item.id}>
              <Link className="history-row-main" to={`/results/${item.id}`}>
                <span className="history-icon"><SearchIcon /></span>
                <span className="history-copy">
                  <strong>{title}</strong>
                  <small>{item.prospects?.length || 0} prospects &middot; Updated {formatDate(item.updated_at)}</small>
                </span>
                <span className={`status status-${item.status}`}>{item.status}</span>
              </Link>
              <button
                type="button"
                className="btn btn-danger-ghost btn-sm history-delete"
                aria-label={`Delete search ${title}`}
                onClick={(event) => openDeleteConfirm(item, event)}
              >
                Delete
              </button>
            </div>
          );
        })}
      </section>}
      {deleteTarget && (
        <div className="confirm-modal-backdrop" role="presentation" onClick={closeDeleteConfirm}>
          <div
            className="confirm-modal"
            role="dialog"
            aria-modal="true"
            aria-labelledby="delete-search-title"
            onClick={(event) => event.stopPropagation()}
          >
            <h2 id="delete-search-title">Delete this search?</h2>
            <p>
              This permanently removes <strong>{deleteTargetLabel}</strong> and its prospect results.
              Contacts you already saved are kept.
            </p>
            <div className="field">
              <label htmlFor="delete-search-confirm">
                Type <code className="confirm-code">{deleteConfirmCode}</code> to confirm
              </label>
              <input
                id="delete-search-confirm"
                value={deleteConfirmInput}
                onChange={(event) => setDeleteConfirmInput(event.target.value)}
                placeholder={deleteConfirmCode}
                autoComplete="off"
                spellCheck={false}
                autoFocus
              />
            </div>
            {deleteError && <p className="error" role="alert">{deleteError}</p>}
            <div className="confirm-modal-actions">
              <button type="button" className="btn btn-ghost" onClick={closeDeleteConfirm} disabled={deleting}>
                Cancel
              </button>
              <button
                type="button"
                className="btn btn-danger"
                disabled={!deleteCodeMatches || deleting}
                onClick={() => void confirmDeleteRun()}
              >
                {deleting ? "Deleting..." : "Delete search"}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>;
  }

  if (loadingRun) return <div className="page result-detail-page"><div className="result-empty"><span className="result-spinner" /><p>Loading search results&#8230;</p></div></div>;
  if (!run) return <div className="page result-detail-page"><div className="result-breadcrumb"><Link to="/results">Search history</Link><span aria-hidden="true">/</span><span>Search details</span></div><section className="card result-error"><h2>Could not load this search</h2><p>{error || "This search may have been removed."}</p><Link className="btn btn-secondary" to="/results">Back to search history</Link></section></div>;

  const scoredProspects = (run.prospects || []).filter((prospect) => prospect.fit_score != null);
  const averageScore = scoredProspects.length ? Math.round(scoredProspects.reduce((sum, prospect) => sum + (prospect.fit_score || 0), 0) / scoredProspects.length) : null;
  const isActive = run.status === "pending" || run.status === "running";
  const progressIndex = SEARCH_STAGES.findIndex((stage) => stage.id === run.progress?.step);
  const hasStageUpdate = progressIndex >= 0;

  function revealDefinedIcp() {
    const panel = document.getElementById("defined-icp") as HTMLDetailsElement | null;
    if (panel) {
      panel.open = true;
      panel.scrollIntoView({ behavior: "smooth", block: "start" });
    }
  }

  return <div className="page result-detail-page">
    <div className="result-breadcrumb"><Link to="/results">Search history</Link><span aria-hidden="true">/</span><span>Search details</span></div>
    <div className="result-title-row"><div className="result-title-copy"><span className="eyebrow">SEARCH RESULTS</span><h1>{run.name || run.icp.company_name}</h1><p className="hint">Prospects for <strong>{run.name || run.icp.company_name}</strong></p></div><div className="result-actions"><button type="button" className="btn btn-secondary" onClick={revealDefinedIcp}>View ICP</button><Link className="btn btn-secondary" to="/results">All searches</Link>{run.status === "completed" && <><label className="find-more-count">New people<input aria-label="Number of new prospects" type="number" min={1} max={100} value={moreCount} onChange={(event) => setMoreCount(event.target.value)} /></label><button className="btn btn-secondary" type="button" disabled={startingMore} onClick={findMoreProspects}>{startingMore ? "Starting..." : "Find more"}</button></>}<button type="button" className="btn btn-ghost" onClick={() => openDeleteConfirm(run)}>Delete</button><Link className="btn btn-primary" to="/find">New search</Link></div></div>
    {deleteTarget && (
      <div className="confirm-modal-backdrop" role="presentation" onClick={closeDeleteConfirm}>
        <div className="confirm-modal" role="dialog" aria-modal="true" aria-labelledby="delete-search-detail-title" onClick={(event) => event.stopPropagation()}>
          <h2 id="delete-search-detail-title">Delete this search?</h2>
          <p>This permanently removes <strong>{deleteTargetLabel}</strong> and its prospect results. Contacts you already saved are kept.</p>
          <div className="field">
            <label htmlFor="delete-search-detail-confirm">Type <code className="confirm-code">{deleteConfirmCode}</code> to confirm</label>
            <input id="delete-search-detail-confirm" value={deleteConfirmInput} onChange={(event) => setDeleteConfirmInput(event.target.value)} placeholder={deleteConfirmCode} autoComplete="off" spellCheck={false} autoFocus />
          </div>
          {deleteError && <p className="error" role="alert">{deleteError}</p>}
          <div className="confirm-modal-actions">
            <button type="button" className="btn btn-ghost" onClick={closeDeleteConfirm} disabled={deleting}>Cancel</button>
            <button type="button" className="btn btn-danger" disabled={!deleteCodeMatches || deleting} onClick={() => void confirmDeleteRun()}>{deleting ? "Deleting..." : "Delete search"}</button>
          </div>
        </div>
      </div>
    )}

    {moreError && <div className="card result-error result-inline-error" role="alert"><p>{moreError}</p></div>}
    {error && <div className="card result-error result-inline-error" role="alert"><p>{error}</p></div>}
    {isActive && <section className="result-progress" aria-label="Prospect search progress">
      <div className="result-progress-top"><div className="result-spinner" aria-hidden="true" /><div className="result-progress-copy"><div className="result-progress-heading"><strong aria-live="polite">{run.progress?.step === "queued" ? "Your search is queued" : hasStageUpdate ? SEARCH_STAGES[progressIndex].label : "Your search is running"}</strong><span className="progress-live-label">IN PROGRESS</span></div><p>{run.progress?.detail || (hasStageUpdate ? SEARCH_STAGES[progressIndex].detail : "We are checking the search and will show results here as soon as they are ready.")}</p></div><div className="result-elapsed"><small>ELAPSED</small><strong>{formatElapsed(run.created_at, now)}</strong></div></div>
      <div className="result-indeterminate-track" aria-hidden="true"><span /></div>
      <ol className="result-stage-list">{SEARCH_STAGES.map((stage, index) => {
        const stageState = hasStageUpdate ? (index < progressIndex ? "done" : index === progressIndex ? "active" : "upcoming") : "upcoming";
        return <li key={stage.id} className={`result-stage ${stageState}`}><span className="result-stage-marker">{stageState === "done" ? String.fromCharCode(10003) : stageState === "active" ? <i /> : index + 1}</span><div><strong>{stage.label}</strong><small>{stageState === "active" ? (run.progress?.detail || stage.detail) : stageState === "done" ? "Complete" : stage.detail}</small></div></li>;
      })}</ol>
    </section>}

    <section className="result-overview" aria-label="Search summary">
      <div className="overview-item"><span className="overview-label">MATCHED PROSPECTS</span><strong>{run.prospects?.length || 0}</strong><small>people in this search</small></div>
      <div className="overview-item"><span className="overview-label">AVERAGE FIT</span><strong>{averageScore == null ? "..." : `${averageScore}%`}</strong><small>{averageScore == null ? "Scores appear when available" : "across scored prospects"}</small></div>
      <div className="overview-item"><span className="overview-label">LAST UPDATED</span><strong className="overview-date">{formatDate(run.updated_at)}</strong><small><span className={`status status-${run.status}`}>{run.status}</span></small></div>
      {!!run.source_warnings?.length && <div className="overview-item"><span className="overview-label">SOURCE NOTES</span><strong>{run.source_warnings.length}</strong><small>{run.source_warnings.join(" ")}</small></div>}
    </section>

    <DefinedIcpPanel icp={run.icp} defaultOpen={!isActive} />

    {run.status === "failed" && <section className="card result-error"><h2>Search could not finish</h2><p>{run.error || "The search stopped before results were ready."}</p><Link className="btn btn-primary" to="/find">Start another search</Link></section>}
    {!isActive && run.status !== "failed" && (
      <PeopleSection
        title="Matched prospects"
        caption="Companies are grouped like a sales account. Open chat for one person. An email sequence follows up, then stops when they reply."
        prospects={run.prospects || []}
        run={run}
        contacts={contacts}
        filter={peopleFilter}
        onFilter={setPeopleFilter}
        company={companyFilter}
        onCompany={setCompanyFilter}
        onOpenChat={setChatIndex}
        empty={<section className="card result-empty"><h2>No prospects found</h2><p>Try adjusting the roles, organization types, or search geography in your ICP.</p><Link className="btn btn-primary" to="/find">Start a new search</Link></section>}
      />
    )}
    {isActive && !!run.prospects?.length && (
      <PeopleSection
        title="Prospects found so far"
        caption="Results update while the search continues. Open chat stays with the person you pick."
        prospects={run.prospects}
        run={run}
        contacts={contacts}
        filter={peopleFilter}
        onFilter={setPeopleFilter}
        company={companyFilter}
        onCompany={setCompanyFilter}
        onOpenChat={setChatIndex}
      />
    )}
    {chatIndex != null && run.prospects[chatIndex] && (
      <PersonChat
        key={`${run.id}:${chatIndex}`}
        prospect={run.prospects[chatIndex]}
        run={run}
        index={chatIndex}
        contact={matchContact(run.id, chatIndex, run.prospects[chatIndex], contacts)}
        onClose={() => setChatIndex(null)}
        onContactsChange={setContacts}
      />
    )}
  </div>;
}

function companyName(value?: string) {
  const name = (value || "").trim();
  return name || "Company not listed";
}

function accountGroups(rows: { prospect: Prospect; contact?: TrackedContact }[]) {
  const groups = new Map<string, { name: string; people: number; best: number | null; replied: number; waiting: number }>();
  for (const row of rows) {
    const name = companyName(row.prospect.company);
    const current = groups.get(name) || { name, people: 0, best: null, replied: 0, waiting: 0 };
    current.people += 1;
    if (row.prospect.fit_score != null) current.best = Math.max(current.best ?? 0, Math.round(row.prospect.fit_score));
    const state = conversationState(row.contact).id;
    if (state === "replied") current.replied += 1;
    if (state === "sent" || state === "due") current.waiting += 1;
    groups.set(name, current);
  }
  return [...groups.values()]
    .sort((a, b) => (b.best ?? -1) - (a.best ?? -1) || b.people - a.people)
    .slice(0, 8)
    .map((account) => ({
      ...account,
      label: account.replied ? "Replied" : account.waiting ? "Waiting" : "Not contacted",
      tone: account.replied ? "replied" : account.waiting ? "sent" : "new",
    }));
}

function PeopleSection({
  title,
  caption,
  prospects,
  run,
  contacts,
  filter,
  onFilter,
  company,
  onCompany,
  onOpenChat,
  empty,
}: {
  title: string;
  caption: string;
  prospects: Prospect[];
  run: SalesRun;
  contacts: TrackedContact[];
  filter: "all" | ConversationId;
  onFilter: (filter: "all" | ConversationId) => void;
  company: string;
  onCompany: (company: string) => void;
  onOpenChat: (index: number) => void;
  empty?: ReactNode;
}) {
  const rows = prospects.map((prospect, index) => ({
    prospect,
    index,
    contact: matchContact(run.id, index, prospect, contacts),
  }));
  const counts = {
    all: rows.length,
    new: rows.filter((row) => conversationState(row.contact).id === "new").length,
    sent: rows.filter((row) => conversationState(row.contact).id === "sent").length,
    due: rows.filter((row) => conversationState(row.contact).id === "due").length,
    replied: rows.filter((row) => conversationState(row.contact).id === "replied").length,
  };
  const accounts = accountGroups(rows);
  const visible = rows.filter((row) => (filter === "all" || conversationState(row.contact).id === filter) && (company === "all" || companyName(row.prospect.company) === company));
  const filters: { id: "all" | ConversationId; label: string }[] = [
    { id: "all", label: "All" },
    { id: "new", label: "Not contacted" },
    { id: "sent", label: "Message sent" },
    { id: "due", label: "Follow-up due" },
    { id: "replied", label: "Replied" },
  ];

  return (
    <section className="prospect-section">
      <div className="prospect-section-heading">
        <div>
          <h2>{title} <span>{prospects.length}</span></h2>
          <p>{caption}</p>
        </div>
      </div>
      {accounts.length > 0 && (
        <div className="account-row" role="tablist" aria-label="Companies in this search">
          <button type="button" role="tab" aria-selected={company === "all"} className={company === "all" ? "account-card active" : "account-card"} onClick={() => onCompany("all")}>
            <strong>All companies</strong>
            <small>{rows.length} people</small>
          </button>
          {accounts.map((account) => (
            <button key={account.name} type="button" role="tab" aria-selected={company === account.name} className={company === account.name ? "account-card active" : "account-card"} onClick={() => onCompany(account.name)}>
              <strong>{account.name}</strong>
              <small>{account.people} {account.people === 1 ? "person" : "people"}{account.best != null ? ` · ${account.best} fit` : ""}</small>
              <span className={`conversation-pill conversation-${account.tone}`}>{account.label}</span>
            </button>
          ))}
        </div>
      )}
      <div className="conversation-filters" role="tablist" aria-label="Filter people by conversation">
        {filters.map((item) => (
          <button
            key={item.id}
            type="button"
            role="tab"
            aria-selected={filter === item.id}
            className={filter === item.id ? "conversation-filter active" : "conversation-filter"}
            onClick={() => onFilter(item.id)}
          >
            {item.label} <small>{counts[item.id]}</small>
          </button>
        ))}
      </div>
      {prospects.length === 0 && empty}
      {prospects.length > 0 && visible.length === 0 && <section className="card result-empty"><h2>No one in this group</h2><p>Choose another filter to see the rest of this search.</p></section>}
      {visible.length > 0 && (
        <div className="prospect-list">
          {visible.map((row) => (
            <ProspectCard
              key={`${row.prospect.linkedin_url || row.prospect.name || row.index}`}
              prospect={row.prospect}
              index={row.index}
              contact={row.contact}
              onOpenChat={() => onOpenChat(row.index)}
            />
          ))}
        </div>
      )}
    </section>
  );
}
