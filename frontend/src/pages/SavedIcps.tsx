import { useEffect, useMemo, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api, SavedIcp } from "../lib/api";

function formatDate(value: string) {
  const date = new Date(value);
  return Number.isNaN(date.getTime())
    ? value
    : new Intl.DateTimeFormat(undefined, { dateStyle: "medium" }).format(date);
}

export default function SavedIcps() {
  const navigate = useNavigate();
  const [items, setItems] = useState<SavedIcp[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [confirmDeleteId, setConfirmDeleteId] = useState<string | null>(null);
  const [query, setQuery] = useState("");
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const list = await api.listSavedIcps();
        if (cancelled) return;
        setItems(list);
        setError(null);
      } catch (err) {
        if (!cancelled) setError(err instanceof Error ? err.message : "Failed to load saved ICPs");
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, []);

  const filteredItems = useMemo(() => {
    const needle = query.trim().toLocaleLowerCase();
    if (!needle) return items;
    return items.filter((item) => [
      item.name, item.icp?.company_name, item.website_url, item.company_summary,
      ...(item.icp?.target_roles || []), ...(item.icp?.target_industries || []),
      ...(item.icp?.target_geographies || []), ...(item.customer_org_types || []),
    ].filter(Boolean).join(" ").toLocaleLowerCase().includes(needle));
  }, [items, query]);

  async function onDelete(item: SavedIcp) {
    setBusyId(item.id);
    setError(null);
    try {
      await api.deleteSavedIcp(item.id);
      setItems((prev) => prev.filter((saved) => saved.id !== item.id));
      setConfirmDeleteId(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to delete ICP");
    } finally {
      setBusyId(null);
    }
  }

  async function onRun(item: SavedIcp) {
    setBusyId(item.id);
    setError(null);
    try {
      const run = await api.createRun(item.icp, `${item.name} search`);
      navigate(`/results/${run.id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to start search");
      setBusyId(null);
    }
  }

  return (
    <div className="page saved-icps-page">
      <div className="page-header saved-icps-header">
        <div>
          <span className="eyebrow">PROSPECTING WORKSPACE</span>
          <h1>Saved ICPs</h1>
          <p className="hint">Keep your audience definitions ready to edit or run again.</p>
        </div>
        <Link className="btn btn-primary" to="/find"><span aria-hidden="true">＋</span> Create ICP</Link>
      </div>

      {error && <div className="error saved-icps-error" role="alert"><span>{error}</span><button className="text-link" onClick={() => setError(null)}>Dismiss</button></div>}

      {!loading && items.length > 0 && (
        <div className="saved-icps-toolbar">
          <div className="saved-icps-count"><strong>{items.length}</strong><span>{items.length === 1 ? "saved profile" : "saved profiles"}</span></div>
          <label className="icp-search">
            <span aria-hidden="true">⌕</span>
            <input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Search profiles" aria-label="Search saved ICPs" />
            {query && <button type="button" aria-label="Clear search" onClick={() => setQuery("")}>×</button>}
          </label>
        </div>
      )}

      {loading ? (
        <div className="saved-icp-grid" aria-label="Loading saved ICPs" aria-busy="true">
          {[0, 1, 2].map((key) => <div className="saved-icp-skeleton" key={key}><i /><i /><i /><i /></div>)}
        </div>
      ) : items.length === 0 ? (
        <div className="saved-icps-empty">
          <div className="saved-icps-empty-icon" aria-hidden="true">◎</div>
          <h2>No ICPs saved yet</h2>
          <p>Define an ideal customer profile from a website, then save it here to reuse in future searches.</p>
          <Link className="btn btn-primary" to="/find">Create your first ICP</Link>
        </div>
      ) : filteredItems.length === 0 ? (
        <div className="saved-icps-empty compact-empty"><h2>No matching profiles</h2><p>Try a different company, role, industry, or location.</p><button className="btn btn-ghost" onClick={() => setQuery("")}>Clear search</button></div>
      ) : (
        <div className="saved-icp-grid">
          {filteredItems.map((item) => {
            const roles = item.icp?.target_roles || [];
            const orgs = item.customer_org_types || item.icp?.customer_org_types || [];
            const industries = item.icp?.target_industries || [];
            const geographies = item.icp?.target_geographies || [];
            const isBusy = busyId === item.id;
            return (
              <article key={item.id} className="saved-icp-card">
                <div className="saved-icp-card-top">
                  <div className="saved-icp-monogram" aria-hidden="true">{(item.icp?.company_name || item.name || "I").trim().slice(0, 1).toUpperCase()}</div>
                  <div className="saved-icp-heading">
                    <h2 title={item.name}>{item.name}</h2>
                    <span>{item.icp?.company_name || "Company not specified"}</span>
                  </div>
                  <button className="saved-icp-more" type="button" aria-label={`Delete ${item.name}`} title="Delete profile" onClick={() => setConfirmDeleteId(confirmDeleteId === item.id ? null : item.id)}>···</button>
                </div>
                {item.company_summary && <p className="saved-icp-summary">{item.company_summary}</p>}
                {item.website_url && <a className="saved-icp-site" href={item.website_url} target="_blank" rel="noreferrer"><span aria-hidden="true">↗</span>{item.website_url.replace(/^https?:\/\//, "").replace(/\/$/, "")}</a>}

                <div className="saved-icp-targets">
                  {orgs.length > 0 && <div className="saved-icp-target-row"><span className="saved-icp-label">CUSTOMER TYPES</span><div className="saved-icp-tags">{orgs.slice(0, 4).map((org) => <span className="icp-tag icp-tag-teal" key={org}>{org}</span>)}{orgs.length > 4 && <span className="icp-tag icp-tag-more">+{orgs.length - 4}</span>}</div></div>}
                  {roles.length > 0 && <div className="saved-icp-target-row"><span className="saved-icp-label">BUYER ROLES</span><div className="saved-icp-tags">{roles.slice(0, 3).map((role) => <span className="icp-tag" key={role}>{role}</span>)}{roles.length > 3 && <span className="icp-tag icp-tag-more">+{roles.length - 3}</span>}</div></div>}
                  {(industries.length > 0 || geographies.length > 0) && <div className="saved-icp-meta">{industries.slice(0, 2).join(" · ")}{industries.length > 0 && geographies.length > 0 ? "  /  " : ""}{geographies.slice(0, 2).join(" · ")}</div>}
                </div>

                {confirmDeleteId === item.id ? (
                  <div className="saved-icp-delete-confirm"><span>Delete this saved profile?</span><button className="btn btn-sm btn-danger-ghost" disabled={isBusy} onClick={() => void onDelete(item)}>{isBusy ? "Deleting…" : "Delete"}</button><button className="btn btn-sm btn-ghost" disabled={isBusy} onClick={() => setConfirmDeleteId(null)}>Cancel</button></div>
                ) : (
                  <div className="saved-icp-card-footer"><span className="saved-icp-updated">Updated {formatDate(item.updated_at || item.created_at)}</span><div className="saved-icp-card-actions"><Link className="btn btn-ghost btn-sm" to={`/find?icp=${item.id}`}>Edit</Link><button className="btn btn-primary btn-sm" disabled={isBusy} onClick={() => void onRun(item)}>{isBusy ? <><span className="button-spinner" />Starting</> : "Run search"}</button></div></div>
                )}
              </article>
            );
          })}
        </div>
      )}
    </div>
  );
}
