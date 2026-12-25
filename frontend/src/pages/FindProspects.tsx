import { FormEvent, useEffect, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { api, IcpInput, IcpJob, IcpSuggestion, splitCsv } from "../lib/api";

export default function FindProspects() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const [loading, setLoading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [analyzing, setAnalyzing] = useState(false);
  const [elapsedSeconds, setElapsedSeconds] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const [saveMessage, setSaveMessage] = useState<string | null>(null);
  const [websiteUrl, setWebsiteUrl] = useState("");
  const [suggestion, setSuggestion] = useState<IcpSuggestion | null>(null);
  const [step, setStep] = useState<"website" | "working" | "icp">("website");
  const [job, setJob] = useState<IcpJob | null>(null);

  useEffect(() => {
    if (!analyzing) return;
    const timer = window.setInterval(() => setElapsedSeconds((seconds) => seconds + 1), 1000);
    return () => window.clearInterval(timer);
  }, [analyzing]);

  const [companyName, setCompanyName] = useState("");
  const [product, setProduct] = useState("");
  const [roles, setRoles] = useState("");
  const [industries, setIndustries] = useState("");
  const [geographies, setGeographies] = useState("");
  const [companySize, setCompanySize] = useState("");
  const [extra, setExtra] = useState("");
  const [maxItems, setMaxItems] = useState("20");
  const [searchLanguage, setSearchLanguage] = useState<"english" | "amharic" | "both">("both");
  const [linkedinUrls, setLinkedinUrls] = useState("");

  function applySuggestion(data: IcpSuggestion) {
    const icp = data.icp;
    setCompanyName(icp.company_name || "");
    setProduct(icp.product_description || "");
    setRoles((icp.target_roles || []).join(", "));
    setIndustries((icp.target_industries || []).join(", "));
    setGeographies((icp.target_geographies || []).join(", "));
    setCompanySize(icp.company_size || "");
    setExtra(icp.extra_criteria || "");
    if (icp.search_language) setSearchLanguage(icp.search_language);
    if (data.website_url) setWebsiteUrl(data.website_url);
    setSuggestion(data);
    setStep("icp");
    setAnalyzing(false);
  }

  function buildIcpPayload(): IcpInput {
    return {
      company_name: companyName.trim(),
      product_description: product.trim(),
      target_roles: splitCsv(roles),
      target_industries: splitCsv(industries),
      target_geographies: splitCsv(geographies),
      company_size: companySize.trim() || undefined,
      extra_criteria: extra.trim() || undefined,
      customer_org_types:
        suggestion?.customer_org_types || suggestion?.icp?.customer_org_types || undefined,
      pain_points: suggestion?.pain_points || suggestion?.icp?.pain_points || undefined,
      opportunity_gaps:
        suggestion?.opportunity_gaps || suggestion?.icp?.opportunity_gaps || undefined,
      google_queries: suggestion?.google_queries_used || undefined,
      max_items: Math.min(100, Math.max(1, Number(maxItems) || 20)),
      linkedin_profile_urls: splitCsv(linkedinUrls),
      search_language: searchLanguage,
    };
  }

  useEffect(() => {
    const id = searchParams.get("icp");
    if (!id) return;
    let cancelled = false;
    (async () => {
      try {
        const saved = await api.getSavedIcp(id);
        if (cancelled) return;
        applySuggestion({
          website_url: saved.website_url || "",
          company_summary: saved.company_summary || "",
          icp_rationale: saved.icp_rationale || "",
          customer_org_types: saved.customer_org_types,
          pain_points: saved.pain_points,
          contact_phones: saved.contact_phones,
          icp: saved.icp,
        });
        if (saved.icp?.max_items) setMaxItems(String(saved.icp.max_items));
        if (saved.icp?.search_language) setSearchLanguage(saved.icp.search_language);
        if (saved.icp?.linkedin_profile_urls?.length) {
          setLinkedinUrls(saved.icp.linkedin_profile_urls.join("\n"));
        }
      } catch (err) {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : "Could not load saved ICP");
        }
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [searchParams]);

  const jobId = job?.id;
  const jobStatus = job?.status;
  useEffect(() => {
    if (!jobId || jobStatus !== "running") return;

    let cancelled = false;
    const timer = window.setInterval(async () => {
      try {
        const next = await api.getIcpJob(jobId);
        if (cancelled) return;
        setJob(next);
        if (next.status === "completed" && next.result) {
          applySuggestion(next.result);
        } else if (next.status === "failed") {
          setError(next.error || "Could not analyze website");
          setAnalyzing(false);
          setStep("website");
        } else if (next.status === "cancelled") {
          setAnalyzing(false);
          setStep("website");
          setError("Analysis cancelled. You can try again anytime.");
        }
      } catch (err) {
        if (cancelled) return;
        setError(err instanceof Error ? err.message : "Lost connection while analyzing");
        setAnalyzing(false);
        setStep("website");
      }
    }, 900);

    return () => {
      cancelled = true;
      window.clearInterval(timer);
    };
  }, [jobId, jobStatus]);

  async function onAnalyze(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setAnalyzing(true);
    setElapsedSeconds(0);
    setSuggestion(null);
    setStep("working");
    try {
      const started = await api.startIcpFromWebsite(websiteUrl.trim(), searchLanguage);
      setJob(started);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not analyze website");
      setAnalyzing(false);
      setStep("website");
    }
  }

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      const run = await api.createRun(buildIcpPayload());
      navigate(`/results/${run.id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to start run");
    } finally {
      setLoading(false);
    }
  }

  async function onSaveIcp() {
    setError(null);
    setSaveMessage(null);
    setSaving(true);
    try {
      const icp = buildIcpPayload();
      const saved = await api.saveIcp({
        name: `${icp.company_name} ICP`,
        website_url: websiteUrl.trim() || suggestion?.website_url,
        company_summary: suggestion?.company_summary,
        icp_rationale: suggestion?.icp_rationale,
        customer_org_types: suggestion?.customer_org_types || icp.customer_org_types,
        pain_points: suggestion?.pain_points || icp.pain_points,
        contact_phones: suggestion?.contact_phones,
        icp,
      });
      setSaveMessage(`Saved as “${saved.name}”.`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save ICP");
    } finally {
      setSaving(false);
    }
  }

  const flowSteps = job?.steps || [
    { id: "validate", label: "Checking your website link" },
    { id: "fetch", label: "Opening and reading the site" },
    { id: "extract", label: "Pulling out what you sell" },
    { id: "buyers", label: "Figuring out who buys from you" },
    { id: "draft", label: "Drafting your ideal customer profile" },
    { id: "ready", label: "Ready for your review" },
  ];
  const currentIdx = Math.max(
    0,
    flowSteps.findIndex((s) => s.id === (job?.step || "validate"))
  );
  const stepCount = Math.max(1, flowSteps.length);
  const progressPct = Math.min(
    96,
    Math.round(((currentIdx + (job?.status === "completed" ? 1 : 0.35)) / stepCount) * 100)
  );
  const fetchReassurance =
    job?.step === "fetch"
      ? elapsedSeconds < 20
        ? "Browser render just started - this is the slowest step."
        : elapsedSeconds < 45
          ? "Still rendering the page - ~30–60s is normal for JavaScript sites."
          : elapsedSeconds < 90
            ? "Heavy pages can take up to ~90s. Progress updates every few seconds."
            : "Taking longer than usual. Cancel and retry if you prefer."
      : job?.step === "research"
        ? "Google market scan - finding organizations with the opportunity gap you fill."
        : job?.step === "extract" || job?.step === "buyers" || job?.step === "draft"
          ? "AI steps usually finish in under a minute each."
          : "Usually finishes in about 1–3 minutes total (includes Google research).";

  async function onCancelAnalysis() {
    const id = job?.id;
    setAnalyzing(false);
    setJob(null);
    setStep("website");
    setError("Analysis cancelled. You can try again - JavaScript sites often succeed on a second run.");
    if (id) {
      try {
        await api.cancelIcpJob(id);
      } catch {
      }
    }
  }

  return (
    <div className="page">
      <div className="page-header">
        <div>
          <h1>Find Prospects</h1>
          <p className="hint">
            Start from your website. We’ll draft your ideal customer profile, then you refine and search.
          </p>
        </div>
      </div>

      <div className="steps">
        <div className={`step-pill ${step === "website" || step === "working" ? "active" : "done"}`}>
          1. Website
        </div>
        <div className="step-line" />
        <div className={`step-pill ${step === "working" ? "active" : ""} ${step === "icp" ? "done" : ""}`}>
          2. Analyze
        </div>
        <div className="step-line" />
        <div className={`step-pill ${step === "icp" ? "active" : ""}`}>3. Refine ICP</div>
      </div>

      {step !== "working" && (
        <div className="panel">
          <h2>Your website</h2>
          <p className="hint">Paste your site and we’ll review it to suggest who you should sell to.</p>
          <form className="url-row" onSubmit={onAnalyze}>
            <div className="field grow">
              <label htmlFor="website">Website URL</label>
              <input
                id="website"
                value={websiteUrl}
                onChange={(e) => setWebsiteUrl(e.target.value)}
                placeholder="Enter URL"
                required
                disabled={analyzing}
              />
            </div>
            <button className="btn btn-primary url-btn" type="submit" disabled={analyzing || !websiteUrl.trim()}>
              {analyzing ? "Working…" : "Define ICP"}
            </button>
          </form>
          {step === "website" && error && (
            <p className="error" style={{ marginTop: "0.75rem" }}>
              {error}
            </p>
          )}
        </div>
      )}

      {step === "working" && (
        <div className="panel progress-panel">
          <div className="progress-head">
            <h2>Working on your ICP</h2>
            <span className="progress-live"><span className="progress-spinner" aria-hidden="true" />In progress</span>
          </div>
          <div className="analysis-progress" role="status" aria-live="polite">
            <div className="progress-track progress-track-determinate" aria-hidden="true">
              <span style={{ width: `${progressPct}%` }} />
            </div>
            <div className="progress-status-row">
              <span>{fetchReassurance}</span>
              <span className="elapsed-time">
                {Math.floor(elapsedSeconds / 60)}:{String(elapsedSeconds % 60).padStart(2, "0")} elapsed
              </span>
            </div>
          </div>
          <p className="hint progress-detail">{job?.detail || "Starting…"}</p>
          <p className="progress-expect">
            {job?.step === "fetch" ? (
              <>
                Opening the site in a real browser via Apify. Typical wait: <strong>30–60 seconds</strong>
                {elapsedSeconds >= 90 ? " · You can cancel and retry if this stalls." : ""}
              </>
            ) : (
              <>Total analysis usually takes about <strong>1–2 minutes</strong>.</>
            )}
          </p>

          <ol className="flow-list">
            {flowSteps.map((s, idx) => {
              const state = idx < currentIdx ? "done" : idx === currentIdx ? "active" : "todo";
              return (
                <li key={s.id} className={`flow-item ${state}`}>
                  <span className="flow-marker" aria-hidden>
                    {state === "done" ? "✓" : state === "active" ? "" : idx + 1}
                  </span>
                  <div>
                    <div className="flow-label">{s.label}</div>
                    {state === "active" && job?.detail && (
                      <div className="flow-sub">{job.detail}</div>
                    )}
                  </div>
                </li>
              );
            })}
          </ol>

          <div className="progress-actions">
            <button type="button" className="btn btn-ghost" onClick={onCancelAnalysis}>
              Cancel
            </button>
          </div>
        </div>
      )}

      {step === "icp" && suggestion && (
        <div className="panel insight">
          <div className="insight-top">
            <h2>Suggested ICP</h2>
            {suggestion.confidence != null && (
              <span className="status completed">{Math.round(Number(suggestion.confidence))}% match</span>
            )}
          </div>
          {suggestion.company_summary && <p className="insight-body">{suggestion.company_summary}</p>}
          {suggestion.icp_rationale && (
            <p className="muted" style={{ fontSize: "0.9rem", margin: "0.5rem 0 0" }}>
              {suggestion.icp_rationale}
            </p>
          )}
          {(suggestion.customer_org_types?.length || suggestion.icp?.customer_org_types?.length) ? (
            <p className="muted" style={{ fontSize: "0.9rem", margin: "0.75rem 0 0" }}>
              <strong>Who needs this:</strong>{" "}
              {(suggestion.customer_org_types || suggestion.icp?.customer_org_types || []).join(" · ")}
            </p>
          ) : null}
          {(suggestion.pain_points?.length || suggestion.icp?.pain_points?.length) ? (
            <p className="muted" style={{ fontSize: "0.9rem", margin: "0.4rem 0 0" }}>
              <strong>Buying triggers:</strong>{" "}
              {(suggestion.pain_points || suggestion.icp?.pain_points || []).join(" · ")}
            </p>
          ) : null}
          {(suggestion.opportunity_gaps?.length || suggestion.icp?.opportunity_gaps?.length) ? (
            <p className="muted" style={{ fontSize: "0.9rem", margin: "0.4rem 0 0" }}>
              <strong>Opportunity gaps we hunt for:</strong>{" "}
              {(suggestion.opportunity_gaps || suggestion.icp?.opportunity_gaps || []).join(" · ")}
            </p>
          ) : null}
          {suggestion.market_summary ? (
            <p className="muted" style={{ fontSize: "0.9rem", margin: "0.75rem 0 0" }}>
              <strong>Market scan:</strong> {suggestion.market_summary}
            </p>
          ) : null}
          {!!suggestion.example_organizations?.length && (
            <div className="muted" style={{ fontSize: "0.9rem", margin: "0.75rem 0 0" }}>
              <strong>Examples spotted on the web</strong>
              <ul style={{ margin: "0.35rem 0 0", paddingLeft: "1.1rem" }}>
                {suggestion.example_organizations.slice(0, 5).map((org, i) => (
                  <li key={`${org.name || "org"}-${i}`}>
                    {org.name || "Named organization"}
                    {org.why_relevant ? ` - ${org.why_relevant}` : ""}
                  </li>
                ))}
              </ul>
            </div>
          )}
          {!!suggestion.google_queries_used?.length && (
            <p className="muted" style={{ fontSize: "0.85rem", margin: "0.75rem 0 0" }}>
              <strong>Google queries used:</strong> {suggestion.google_queries_used.join(" · ")}
            </p>
          )}
          {!!suggestion.contact_phones?.length && (
            <p className="muted" style={{ fontSize: "0.9rem", margin: "0.4rem 0 0" }}>
              <strong>Phones found on site:</strong> {suggestion.contact_phones.join(" · ")}
            </p>
          )}
        </div>
      )}

      {step === "icp" && (
        <div className="panel">
          <h2>Refine & search</h2>
          <p className="hint">Edit anything that looks off, then run the search.</p>

          <form className="form-grid" onSubmit={onSubmit}>
            <div className="field">
              <label htmlFor="company">Your company</label>
              <input
                id="company"
                required
                value={companyName}
                onChange={(e) => setCompanyName(e.target.value)}
              />
            </div>

            <div className="field">
              <label htmlFor="product">What you sell</label>
              <textarea
                id="product"
                required
                minLength={10}
                value={product}
                onChange={(e) => setProduct(e.target.value)}
              />
            </div>

            <div className="fields-two">
              <div className="field">
                <label htmlFor="roles">Target roles</label>
                <input id="roles" value={roles} onChange={(e) => setRoles(e.target.value)} />
              </div>
              <div className="field">
                <label htmlFor="industries">Industries</label>
                <input
                  id="industries"
                  value={industries}
                  onChange={(e) => setIndustries(e.target.value)}
                />
              </div>
            </div>

            <div className="fields-two">
              <div className="field">
                <label htmlFor="geo">Geographies</label>
                <input
                  id="geo"
                  value={geographies}
                  onChange={(e) => setGeographies(e.target.value)}
                />
              </div>
              <div className="field">
                <label htmlFor="size">Company size</label>
                <input
                  id="size"
                  value={companySize}
                  onChange={(e) => setCompanySize(e.target.value)}
                  placeholder="Leave blank unless you know (e.g. 1-10, 11-50)"
                />
                <p className="field-hint">We never invent size. Blank is better than a guess.</p>
              </div>
            </div>

            <div className="field">
              <label htmlFor="extra">Extra criteria</label>
              <textarea id="extra" value={extra} onChange={(e) => setExtra(e.target.value)} />
            </div>

            <div className="fields-two">
              <div className="field">
                <label htmlFor="searchLanguage">Search language</label>
                <select id="searchLanguage" value={searchLanguage} onChange={(e) => setSearchLanguage(e.target.value as "english" | "amharic" | "both")}>
                  <option value="both">English and Amharic</option>
                  <option value="english">English</option>
                  <option value="amharic">Amharic</option>
                </select>
                <p className="field-hint">We’ll search in the selected language and understand profile details written in either language.</p>
              </div>
              <div className="field">
                <label htmlFor="maxItems">Max prospects</label>
                <input
                  id="maxItems"
                  type="number"
                  min={1}
                  max={100}
                  value={maxItems}
                  onChange={(e) => setMaxItems(e.target.value)}
                />
              </div>
              <div className="field">
                <label htmlFor="urls">LinkedIn profile URLs (optional)</label>
                <input
                  id="urls"
                  value={linkedinUrls}
                  onChange={(e) => setLinkedinUrls(e.target.value)}
                  placeholder="Optional, one or more URLs"
                />
              </div>
            </div>

            {error && <p className="error">{error}</p>}
            {saveMessage && <p className="muted">{saveMessage}</p>}

            <p className="field-hint">
              Run search checks websites, directories, news, LinkedIn people, and LinkedIn company pages together. A company page is kept as its own result. A person is kept only when a page names them and the company they work for. Email and phone are kept only when printed. The search takes several minutes. You can leave the results page and come back. People and companies you already saved, or already found, are skipped.
            </p>

            <div className="cta-row">
              <button
                className="btn btn-ghost"
                type="button"
                onClick={() => {
                  setStep("website");
                  setJob(null);
                  setError(null);
                }}
              >
                Back
              </button>
              <button
                className="btn btn-ghost"
                type="button"
                disabled={saving || !companyName.trim() || product.trim().length < 10}
                onClick={onSaveIcp}
              >
                {saving ? "Saving…" : "Save ICP"}
              </button>
              <button className="btn btn-primary" type="submit" disabled={loading}>
                {loading ? "Starting…" : "Run search"}
              </button>
            </div>
          </form>
        </div>
      )}

      {step === "website" && (
        <div className="panel muted-panel">
          <p className="muted" style={{ margin: 0 }}>
            Prefer to fill the ICP yourself?{" "}
            <button
              type="button"
              className="text-link"
              onClick={() => {
                setSuggestion(null);
                setJob(null);
                setStep("icp");
              }}
            >
              Skip and enter manually
            </button>
          </p>
        </div>
      )}
    </div>
  );
}
