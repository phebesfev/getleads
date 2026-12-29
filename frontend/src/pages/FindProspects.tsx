import { useState, type FormEvent } from "react";
import { useLocation, useNavigate } from "react-router-dom";

interface CustomerProfile {
  id: string;
  company_name: string;
  website_url: string;
  industry: string;
  location: string;
  summary: string;
  product_description: string;
  target_roles: string[];
  value_proposition: string;
  pain_points: string[];
  is_reviewed: boolean;
}

interface DraftProfile {
  company_name: string;
  website_url: string;
  industry: string;
  location: string;
  summary: string;
  product_description: string;
  target_buyers: string[];
  value_proposition: string;
  pain_points: string[];
}

interface JobRead {
  id: string;
  status: "pending" | "running" | "succeeded" | "failed";
  progress: number;
  result: unknown;
  error: string | null;
}

export default function FindProspects() {
  const navigate = useNavigate();
  const location = useLocation();
  const routeState = location.state as { profile?: CustomerProfile; newProfile?: boolean } | null;
  const selectedProfile = routeState?.profile;

  const [step, setStep] = useState<1 | 2 | 3>(selectedProfile ? 3 : 1);
  const [website, setWebsite] = useState(selectedProfile?.website_url || "");
  const [error, setError] = useState("");
  const [companyName, setCompanyName] = useState(selectedProfile?.company_name || "AbyssiniaSoft");
  const [companySize, setCompanySize] = useState("10 to 200 staff");
  const [industries, setIndustries] = useState(selectedProfile?.industry || "");
  const [geographies, setGeographies] = useState(selectedProfile?.location || "");
  const [extraCriteria, setExtraCriteria] = useState("");
  const [linkedinUrls, setLinkedinUrls] = useState("");
  const [productDescription, setProductDescription] = useState(
    selectedProfile?.product_description || "Inventory software for Ethiopian shops, with offline stock counts and branch reports.",
  );
  const [searchName] = useState("Inventory software for retailers");
  const [language, setLanguage] = useState("English");
  const [maxPeople, setMaxPeople] = useState("20");
  const [targetRoles, setTargetRoles] = useState(selectedProfile?.target_roles || ["Purchasing Manager", "Inventory Manager", "Operations Director"]);
  const [summary, setSummary] = useState(selectedProfile?.summary || "");
  const [valueProposition, setValueProposition] = useState(selectedProfile?.value_proposition || "");
  const [painPoints, setPainPoints] = useState<string[]>(selectedProfile?.pain_points || []);
  const [profileId, setProfileId] = useState<string | null>(selectedProfile?.id || null);
  const [isLoading, setIsLoading] = useState(false);
  const [isSearching, setIsSearching] = useState(false);
  const [statusMessage, setStatusMessage] = useState("");

  function authHeaders(): HeadersInit {
    const token = localStorage.getItem("access_token");
    return {
      "Content-Type": "application/json",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    };
  }

  async function readApiError(response: Response, fallback: string) {
    try {
      const body = await response.json();
      return body?.error?.message || body?.detail || fallback;
    } catch {
      return fallback;
    }
  }

  async function pollJob(jobId: string): Promise<Record<string, unknown>> {
    for (let attempt = 0; attempt < 120; attempt += 1) {
      const response = await fetch(`/api/v1/jobs/${jobId}`, { headers: authHeaders() });
      if (!response.ok) throw new Error(await readApiError(response, "Unable to check job progress."));

      const job = (await response.json()) as JobRead;
      if (job.status === "succeeded" && job.result) return job.result as Record<string, unknown>;
      if (job.status === "failed") throw new Error(job.error || "The background job failed.");
      await new Promise((resolve) => window.setTimeout(resolve, 750));
    }
    throw new Error("The background job is taking longer than expected.");
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!website.trim()) {
      setError("Enter a website URL to continue, or choose manual entry below.");
      return;
    }

    setError("");
    setStatusMessage("");

    if (website.trim()) {
      setStep(2);
      setIsLoading(true);
      try {
        const response = await fetch("/api/v1/profiles/from-website", {
          method: "POST",
          headers: authHeaders(),
          body: JSON.stringify({ url: website.trim() }),
        });
        if (!response.ok) throw new Error(await readApiError(response, "Unable to analyze this website."));

        const job = (await response.json()) as JobRead;
        const draft = (await pollJob(job.id)) as unknown as DraftProfile;
        setCompanyName(draft.company_name || "");
        setWebsite(draft.website_url || website);
        setIndustries(draft.industry || "");
        setGeographies(draft.location || "");
        setSummary(draft.summary || "");
        setProductDescription(draft.product_description || productDescription);
        setTargetRoles(draft.target_buyers?.length ? draft.target_buyers : ["Purchasing Manager", "Inventory Manager"]);
        setValueProposition(draft.value_proposition || "");
        setPainPoints(draft.pain_points || []);
        setProfileId(null);
        setStep(3);
      } catch (caughtError) {
        setStep(1);
        setError(caughtError instanceof Error ? caughtError.message : "Unable to generate your profile.");
      } finally {
        setIsLoading(false);
      }
      return;
    }

  }

  function startManualEntry() {
    setCompanyName("");
    setCompanySize("");
    setProductDescription("");
    setTargetRoles([]);
    setIndustries("");
    setGeographies("");
    setExtraCriteria("");
    setLinkedinUrls("");
    setSummary("");
    setValueProposition("");
    setPainPoints([]);
    setProfileId(null);
    setError("");
    setStatusMessage("");
    setStep(3);
  }

  function profilePayload() {
    return {
      company_name: companyName.trim(),
      website_url: website.trim(),
      industry: industries.trim(),
      location: geographies.trim(),
      summary,
      product_description: productDescription,
      target_roles: targetRoles,
      value_proposition: valueProposition,
      pain_points: painPoints,
    };
  }

  async function saveProfile(manageLoading = true): Promise<string | null> {
    if (!companyName.trim()) {
      setStatusMessage("Company name is required.");
      return null;
    }

    if (manageLoading) {
      setIsLoading(true);
      setStatusMessage("");
    }
    try {
      const response = await fetch(
        profileId ? `/api/v1/profiles/${profileId}` : "/api/v1/profiles",
        {
          method: profileId ? "PATCH" : "POST",
          headers: authHeaders(),
          body: JSON.stringify(profilePayload()),
        },
      );
      if (!response.ok) throw new Error(await readApiError(response, "Unable to save profile."));

      const saved = (await response.json()) as CustomerProfile;
      setProfileId(saved.id);
      setStatusMessage(profileId ? "Profile updated." : "Profile saved.");
      return saved.id;
    } catch (caughtError) {
      setStatusMessage(caughtError instanceof Error ? caughtError.message : "Unable to save profile.");
      return null;
    } finally {
      if (manageLoading) {
        setIsLoading(false);
      }
    }
  }

  async function findProspects() {
    setIsSearching(true);
    setStatusMessage("");

    try {
      const savedProfileId = await saveProfile(false);
      if (!savedProfileId) {
        setStatusMessage("Save or select a profile before finding prospects.");
        return;
      }

      const searchLanguage = language.toLowerCase().startsWith("am") ? "am" : "en";
      const response = await fetch("/api/v1/searches", {
        method: "POST",
        headers: authHeaders(),
        body: JSON.stringify({
          profile_id: savedProfileId,
          max_items: Math.max(1, Math.min(100, Number(maxPeople) || 20)),
          search_language: searchLanguage,
        }),
      });
      if (!response.ok) throw new Error(await readApiError(response, "Unable to start prospect search."));

      const searchJob = (await response.json()) as JobRead;
      const result = await pollJob(searchJob.id);
      const runId = String(result.run_id || "");
      if (!runId) throw new Error("Search completed but no run ID was returned.");

      const leadsResponse = await fetch(`/api/v1/searches/${runId}/leads`, { headers: authHeaders() });
      if (!leadsResponse.ok) throw new Error(await readApiError(leadsResponse, "Unable to load prospects."));

      const leads = (await leadsResponse.json()) as Array<{
        id: string;
        company_name: string;
        name: string;
        role: string;
        linkedin_url: string;
        fit_score: number | null;
        fit_reason: string | null;
      }>;
      const storageKey = "getleads_search_history";
      const previousHistory = JSON.parse(localStorage.getItem(storageKey) || "[]") as Array<Record<string, unknown>>;
      localStorage.setItem(storageKey, JSON.stringify([
        { runId, title: searchName, searchLanguage, createdAt: new Date().toISOString(), leads },
        ...previousHistory,
      ].slice(0, 20)));
      setStatusMessage("Search finished. Opening search history...");
      window.setTimeout(() => navigate("/results"), 900);
    } catch (caughtError) {
      setStatusMessage(caughtError instanceof Error ? caughtError.message : "Unable to find prospects.");
    } finally {
      setIsSearching(false);
    }
  }

  const steps = (
    <div className="steps">
      <div className={`step-pill ${step === 1 ? "active" : step > 1 ? "done" : ""}`}>
        1. Website
      </div>
      <div className="step-line" />
      <div className={`step-pill ${step === 2 ? "active" : step > 2 ? "done" : ""}`}>
        2. Analyze
      </div>
      <div className="step-line" />
      <div className={`step-pill ${step === 3 ? "active" : ""}`}>3. Refine ICP</div>
    </div>
  );

  return (
    <main className="page find-prospects-page">
      <div className="page-header">
        <div>
          <h1>Find Prospects</h1>
          <p className="hint">
            Start from your website. We’ll draft your ideal customer profile, then you refine and search.
          </p>
        </div>
      </div>

      <section>
        {step === 1 ? (
          <div className="w-full">
            {steps}

            <div className="panel">
              <h2>Your website</h2>
              <p className="hint">Paste your site and we’ll review it to suggest who you should sell to.</p>
              <form onSubmit={handleSubmit} className="form-grid">
              <div className="grid grid-cols-[minmax(0,1fr)_110px] items-end gap-3 max-sm:grid-cols-1">
                <div>
                  <label htmlFor="website" className="mb-2 block text-[12px] font-semibold text-(--muted)">
                    Website URL
                  </label>
                  <input
                    id="website"
                    type="url"
                    required
                    value={website}
                    onChange={(event) => setWebsite(event.target.value)}
                    placeholder="Enter your website URL"
                    className="h-11 w-full rounded-md border border-[#9da7a4] bg-white px-3 text-[12px] text-(--ink) outline-none focus:border-(--accent)"
                  />
                </div>

                <button type="submit" disabled={isLoading || !website.trim()} className="btn btn-primary h-11">
                  {isLoading ? "Analyzing..." : "Find profile"}
                </button>
              </div>

              {error && (
                <div className="mt-4 flex min-h-11.5 items-center gap-3 rounded-md border border-[#696d69] bg-white px-3 py-2 text-[12px]">
                  <span className="flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-[#eadfdc] text-[11px] font-bold text-[#a56c61]">!</span>
                  {error}
                </div>
              )}
              </form>
            </div>

            <p className="manual-entry-prompt mt-4 text-[12px] text-[#7b8b8c]">
              Prefer to fill the profile yourself?{" "}
              <button type="button" onClick={startManualEntry} className="text-(--accent) underline underline-offset-2">
                Skip and enter manually
              </button>
            </p>
          </div>
        ) : step === 2 ? (
          <div className="w-full">
            {steps}
            <div className="panel progress-panel">
              <div className="progress-head">
                <h2>Working on your profile</h2>
                <span className="progress-live">In progress</span>
              </div>
              <p className="hint progress-detail">
                We’re reading your website and drafting a customer profile. This can take a little while.
              </p>
              <div className="analysis-progress" role="status" aria-live="polite">
                <div className="progress-track" aria-hidden="true"><span /></div>
              </div>
            </div>
          </div>
        ) : (
          <div className="w-full">
            {steps}

            {isSearching && (
              <div className="panel progress-panel mb-6">
                <div className="progress-head">
                  <h2>Finding prospects</h2>
                  <span className="progress-live">In progress</span>
                </div>
                <p className="hint progress-detail">
                  We’re searching for people that match your profile. This can take a little while.
                </p>
                <div className="analysis-progress" role="status" aria-live="polite">
                  <div className="progress-track" aria-hidden="true"><span /></div>
                </div>
              </div>
            )}

            <section className="panel mb-7">
              <h2>Refine &amp; search</h2>
              <p className="hint">Edit anything that looks off, then run the search.</p>
              <div className="grid grid-cols-2 gap-4 max-sm:grid-cols-1">
                <label className="block text-[10px] font-bold uppercase tracking-[0.04em] text-(--muted)">
                  Your company
                  <input value={companyName} maxLength={150} onChange={(event) => setCompanyName(event.target.value)} className="mt-2 h-11 w-full rounded-md border border-(--line) bg-white px-3 text-[12px] normal-case tracking-normal text-[var(--ink)] outline-none" />
                </label>
              </div>

              <label className="mt-5 block text-[10px] font-bold uppercase tracking-[0.04em] text-(--muted)">
                What you sell
                <textarea value={productDescription} onChange={(event) => setProductDescription(event.target.value)} className="mt-2 h-[60px] w-full resize-none rounded-md border border-[var(--line)] bg-white px-3 py-3 text-[12px] leading-[1.5] normal-case tracking-normal text-[var(--ink)] outline-none" />
              </label>

              <div className="mt-5 grid grid-cols-2 gap-4 max-sm:grid-cols-1">
                <div>
                  <label className="mb-2 block text-[10px] font-bold uppercase tracking-[0.04em] text-[var(--muted)]" htmlFor="targetRoles">
                    Target roles
                  </label>
                  <input
                    id="targetRoles"
                    value={targetRoles.join(", ")}
                    onChange={(event) => setTargetRoles(event.target.value.split(",").map((role) => role.trim()).filter(Boolean))}
                    className="h-11 w-full rounded-md border border-[var(--line)] bg-white px-3 text-[12px] normal-case tracking-normal text-[var(--ink)] outline-none"
                  />
                </div>
                <label className="block text-[10px] font-bold uppercase tracking-[0.04em] text-[var(--muted)]" htmlFor="industries">
                  Industries
                  <input id="industries" value={industries} maxLength={150} onChange={(event) => setIndustries(event.target.value)} className="mt-2 h-11 w-full rounded-md border border-[var(--line)] bg-white px-3 text-[12px] normal-case tracking-normal text-[var(--ink)] outline-none" />
                </label>
              </div>

              <div className="mt-5 grid grid-cols-2 gap-4 max-sm:grid-cols-1">
                <label className="block text-[10px] font-bold uppercase tracking-[0.04em] text-[var(--muted)]" htmlFor="geographies">
                  Geographies
                  <input id="geographies" value={geographies} maxLength={150} onChange={(event) => setGeographies(event.target.value)} className="mt-2 h-11 w-full rounded-md border border-[var(--line)] bg-white px-3 text-[12px] normal-case tracking-normal text-[var(--ink)] outline-none" />
                </label>
                <label className="block text-[10px] font-bold uppercase tracking-[0.04em] text-[var(--muted)]">
                  Company size
                  <input value={companySize} onChange={(event) => setCompanySize(event.target.value)} placeholder="Leave blank unless you know (e.g. 1-10, 11-50)" className="mt-2 h-11 w-full rounded-md border border-[var(--line)] bg-white px-3 text-[12px] normal-case tracking-normal text-[var(--ink)] outline-none" />
                  <span className="mt-1 block normal-case tracking-normal text-[11px] font-normal text-[var(--muted)]">We never invent size. Blank is better than a guess.</span>
                </label>
              </div>

              <label className="mt-5 block text-[10px] font-bold uppercase tracking-[0.04em] text-[var(--muted)]">
                Extra criteria
                <textarea value={extraCriteria} onChange={(event) => setExtraCriteria(event.target.value)} className="mt-2 h-[60px] w-full resize-y rounded-md border border-[var(--line)] bg-white px-3 py-3 text-[12px] leading-[1.5] normal-case tracking-normal text-[var(--ink)] outline-none" />
              </label>
            </section>

            <section className="panel mb-6">
              <h3 className="mb-5 text-[13px] font-semibold">Search settings</h3>
              <div className="grid grid-cols-2 gap-3 max-sm:grid-cols-1">
                <label className="block text-[10px] font-bold uppercase tracking-[0.04em] text-[var(--muted)]">
                  Search language
                  <select value={language} onChange={(event) => setLanguage(event.target.value)} className="mt-2 h-11 w-full rounded-md border border-[var(--line)] bg-white px-3 text-[12px] normal-case tracking-normal text-[var(--ink)] outline-none">
                    <option>English and Amharic</option>
                    <option>English</option>
                    <option>Amharic</option>
                  </select>
                  <span className="mt-1 block normal-case tracking-normal text-[11px] font-normal text-[var(--muted)]">Search language for prospect discovery.</span>
                </label>
                <label className="block text-[10px] font-bold uppercase tracking-[0.04em] text-[var(--muted)]">
                  Max prospects
                  <input type="number" min={1} max={100} value={maxPeople} onChange={(event) => setMaxPeople(event.target.value)} className="mt-2 h-11 w-full rounded-md border border-[var(--line)] bg-white px-3 text-[12px] normal-case tracking-normal text-[var(--ink)] outline-none" />
                </label>
              </div>

              <label className="mt-5 block max-w-[50%] text-[10px] font-bold uppercase tracking-[0.04em] text-[var(--muted)] max-sm:max-w-full">
                LinkedIn profile URLs (optional)
                <input value={linkedinUrls} onChange={(event) => setLinkedinUrls(event.target.value)} placeholder="Optional, one or more URLs" className="mt-2 h-11 w-full rounded-md border border-[var(--line)] bg-white px-3 text-[12px] normal-case tracking-normal text-[var(--ink)] outline-none" />
              </label>

              <p className="mt-5 flex items-start gap-2 text-[11px] leading-[1.5] text-[var(--muted)]">
                <span className="flex h-4 w-4 shrink-0 items-center justify-center rounded-full border border-[var(--muted)] text-[9px]">i</span>
                Run search checks websites, directories, news, LinkedIn people, and LinkedIn company pages. Email and phone details are kept only when publicly listed. People and companies already saved or found are skipped.
              </p>
            </section>

            <div className="flex gap-3">
              <button type="button" onClick={() => setStep(1)} disabled={isLoading || isSearching} className="btn btn-ghost h-11">
                Back
              </button>
              <button type="button" onClick={() => void saveProfile()} disabled={isLoading || isSearching} className="btn btn-ghost h-11">
                {isLoading ? "Saving…" : "Save ICP"}
              </button>
              <button type="button" onClick={() => void findProspects()} disabled={isLoading || isSearching} className="btn btn-primary h-11">
                {isSearching ? "Searching…" : "Run search"}
              </button>
            </div>

            {statusMessage && (
              <p className="mt-4 rounded-md border border-[var(--line)] bg-white px-4 py-3 text-[12px] text-[var(--ink)]">
                {statusMessage}
              </p>
            )}
          </div>
        )}
      </section>
    </main>
  );
}
