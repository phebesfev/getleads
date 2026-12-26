import { useState, type FormEvent } from "react";
import { useLocation, useNavigate } from "react-router-dom";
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

interface DraftProfile {
  company_name: string;
  website_url: string;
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

export default function Prospects() {
  const navigate = useNavigate();
  const location = useLocation();
  const routeState = location.state as { profile?: CustomerProfile; newProfile?: boolean } | null;
  const selectedProfile = routeState?.profile;

  const [step, setStep] = useState<1 | 2 | 3>(selectedProfile ? 3 : 1);
  const [website, setWebsite] = useState(selectedProfile?.website_url || "");
  const [description, setDescription] = useState("");
  const [error, setError] = useState("We couldn't load that address. Check the link, or fill in the profile yourself.");
  const [companyName, setCompanyName] = useState(selectedProfile?.company_name || "AbyssiniaSoft");
  const [companySize, setCompanySize] = useState("10 to 200 staff");
  const [productDescription, setProductDescription] = useState(
    selectedProfile?.product_description || "Inventory software for Ethiopian shops, with offline stock counts and branch reports.",
  );
  const [searchName, setSearchName] = useState("Inventory software for retailers");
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
    if (!website.trim() && !description.trim()) {
      setError("Enter a website URL or fill in the profile manually.");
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
        setSummary(draft.summary || "");
        setProductDescription(draft.product_description || description);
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

    setProductDescription(description);
    setProfileId(null);
    setStep(3);
  }

  function profilePayload() {
    return {
      company_name: companyName.trim(),
      website_url: website.trim(),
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
      if (!profileId) {
        setStatusMessage("Save or select a profile before finding prospects.");
        return;
      }

      const savedProfileId = profileId;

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
      window.setTimeout(() => navigate("/history"), 900);
    } catch (caughtError) {
      setStatusMessage(caughtError instanceof Error ? caughtError.message : "Unable to find prospects.");
    } finally {
      setIsSearching(false);
    }
  }

  const steps = (
    <div className="mb-5 flex items-center gap-2 text-[11px]">
      <span className={`rounded-full border px-3 py-1.5 ${step === 1 ? "border-[#08706d] text-[#08706d]" : "border-[#dfe4df] text-[#9b9e99]"}`}>
        1 Product or website
      </span>
      <span className={`rounded-full border px-3 py-1.5 ${step === 2 ? "border-[#08706d] text-[#08706d]" : "border-[#dfe4df] text-[#9b9e99]"}`}>
        2 Analyze
      </span>
      <span className={`rounded-full border px-3 py-1.5 ${step === 3 ? "border-[#08706d] text-[#08706d]" : "border-[#dfe4df] text-[#9b9e99]"}`}>
        3 Refine profile
      </span>
    </div>
  );

  return (
    <main className="min-h-screen bg-[#F4F2EA] text-[#202a2d]">
      <Sidebar />

      <section className="ml-[180px] max-lg:ml-0">
        <header className="flex h-16 items-center border-b border-[#e7e5de] bg-[#F4F2EA] px-6 lg:hidden">
          <h1 className="text-[15px] font-bold">GetLeads</h1>
        </header>

        {step === 1 || step === 2 ? (
          <div className="mx-auto max-w-[760px] px-8 pt-[66px] max-md:px-5 max-md:pt-8">
            {steps}

            <h2 className="mb-4 font-serif text-[54px] leading-[1.05] tracking-[-0.025em] text-[#20282a] max-md:text-[40px]">
              Who should you sell to?
            </h2>

            <p className="mb-7 max-w-[620px] text-[13px] leading-[1.65] text-[#8d918d]">
              Paste your website or describe what you sell. We'll draft your ideal customer
              <br className="max-md:hidden" /> profile, and you refine it before searching.
            </p>

            <form onSubmit={handleSubmit} className="rounded-xl border border-[#dde4df] bg-[#fcfaf7] p-6 max-sm:p-4">
              <div className="grid grid-cols-[minmax(0,1fr)_110px] items-end gap-3 max-sm:grid-cols-1">
                <div>
                  <label htmlFor="website" className="mb-2 block text-[10px] font-bold uppercase tracking-[0.04em] text-[#858b87]">
                    Website URL
                  </label>
                  <input
                    id="website"
                    type="url"
                    value={website}
                    onChange={(event) => setWebsite(event.target.value)}
                    placeholder="e.g. salamretail.example"
                    className="h-11 w-full rounded-md border border-[#9da7a4] bg-white px-3 text-[12px] text-[#20282a] outline-none focus:border-[#08706d]"
                  />
                </div>

                <button type="submit" disabled={isLoading} className="h-11 rounded-md bg-[#08706d] px-4 text-[12px] font-semibold text-white shadow-sm disabled:opacity-70">
                  {isLoading ? "Analyzing..." : "Find profile"}
                </button>
              </div>

              <div className="mt-3">
                <label htmlFor="description" className="mb-2 block text-[10px] font-bold uppercase tracking-[0.04em] text-[#858b87]">
                  Or product description
                </label>
                <textarea
                  id="description"
                  value={description}
                  onChange={(event) => setDescription(event.target.value)}
                  placeholder="e.g. Inventory software for small retail shops"
                  className="h-[46px] w-[calc(100%-126px)] resize-none rounded-md border border-[#9da7a4] bg-white px-3 py-3 text-[12px] text-[#20282a] outline-none focus:border-[#08706d] max-sm:w-full"
                />
              </div>

              {error && (
                <div className="mt-4 flex min-h-[46px] items-center gap-3 rounded-md border border-[#696d69] bg-white px-3 py-2 text-[12px]">
                  <span className="flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-[#eadfdc] text-[11px] font-bold text-[#a56c61]">!</span>
                  {error}
                </div>
              )}
            </form>

            <p className="mt-6 text-[12px] text-[#9b9e99]">
              Prefer to fill the profile yourself?{" "}
              <button type="button" onClick={() => setStep(3)} className="text-[#08706d] underline underline-offset-2">
                Skip and enter manually
              </button>
            </p>
          </div>
        ) : (
          <div className="mx-auto max-w-[760px] px-8 pt-[66px] max-md:px-5 max-md:pt-8">
            {steps}

            <h2 className="mb-2 font-serif text-[30px] leading-tight tracking-[-0.02em] text-[#20282a]">
              Refine your customer profile
            </h2>
            <p className="mb-7 text-[12px] text-[#969994]">
              We drafted this from <span className="text-[#08706d]">salamretail.example</span>. Change anything, then search.
            </p>

            <section className="mb-7 rounded-xl border border-[#dde4df] bg-[#fcfaf7] px-5 py-5">
              <div className="grid grid-cols-2 gap-4 max-sm:grid-cols-1">
                <label className="block text-[10px] font-bold uppercase tracking-[0.04em] text-[#858b87]">
                  Company name
                  <input value={companyName} onChange={(event) => setCompanyName(event.target.value)} className="mt-2 h-11 w-full rounded-md border border-[#dde4df] bg-white px-3 text-[12px] normal-case tracking-normal text-[#20282a] outline-none" />
                </label>
                <label className="block text-[10px] font-bold uppercase tracking-[0.04em] text-[#858b87]">
                  Company size to target
                  <input value={companySize} onChange={(event) => setCompanySize(event.target.value)} className="mt-2 h-11 w-full rounded-md border border-[#dde4df] bg-white px-3 text-[12px] normal-case tracking-normal text-[#20282a] outline-none" />
                </label>
              </div>

              <label className="mt-5 block text-[10px] font-bold uppercase tracking-[0.04em] text-[#858b87]">
                Product description
                <textarea value={productDescription} onChange={(event) => setProductDescription(event.target.value)} className="mt-2 h-[76px] w-full resize-none rounded-md border border-[#dde4df] bg-white px-3 py-3 text-[12px] leading-[1.5] normal-case tracking-normal text-[#20282a] outline-none" />
              </label>

              <div className="mt-5 grid grid-cols-2 gap-4 max-sm:grid-cols-1">
                <div>
                  <p className="mb-2 text-[10px] font-bold uppercase tracking-[0.04em] text-[#858b87]">Roles to contact</p>
                  <div className="flex flex-wrap gap-2 text-[9px]">
                    {targetRoles.map((role, index) => (
                      <button
                        key={`${role}-${index}`}
                        type="button"
                        onClick={() => setTargetRoles((roles) => roles.filter((item) => item !== role))}
                        className={`rounded-full border px-2 py-1 ${index === 0 || index === 1 ? "border-[#08706d] bg-[#edf5f2]" : "border-[#d7ddd9] bg-white"}`}
                      >
                        {role} ×
                      </button>
                    ))}
                    <button
                      type="button"
                      onClick={() => setTargetRoles((roles) => roles.includes("Decision Maker") ? roles : [...roles, "Decision Maker"])}
                      className="rounded-full border border-transparent px-2 py-1 text-[#08706d]"
                    >
                      + Add role
                    </button>
                  </div>
                </div>
                <div />
              </div>

              <div className="mt-5 grid grid-cols-2 gap-4 max-sm:grid-cols-1">
                <div>
                  <p className="mb-2 text-[10px] font-bold uppercase tracking-[0.04em] text-[#858b87]">Industries</p>
                  <div className="flex flex-wrap gap-2 text-[9px]">
                    {["Retail", "Wholesale"].map((industry) => <span key={industry} className="rounded-full border border-[#08706d] bg-[#edf5f2] px-2 py-1">{industry}</span>)}
                  </div>
                </div>
                <div>
                  <p className="mb-2 text-[10px] font-bold uppercase tracking-[0.04em] text-[#858b87]">Locations</p>
                  <div className="flex flex-wrap gap-2 text-[9px]">
                    {["Addis Ababa", "Adama"].map((location) => <span key={location} className="rounded-full border border-[#08706d] bg-[#edf5f2] px-2 py-1">{location}</span>)}
                  </div>
                </div>
              </div>
            </section>

            <section className="mb-6 rounded-xl border border-[#dde4df] bg-[#fcfaf7] px-5 py-5">
              <h3 className="mb-5 text-[13px] font-semibold">Search settings</h3>
              <div className="grid grid-cols-[1.4fr_0.8fr_0.8fr] gap-3 max-sm:grid-cols-1">
                <label className="block text-[10px] font-bold uppercase tracking-[0.04em] text-[#858b87]">
                  Search name
                  <input value={searchName} onChange={(event) => setSearchName(event.target.value)} className="mt-2 h-11 w-full rounded-md border border-[#dde4df] bg-white px-3 text-[12px] normal-case tracking-normal text-[#20282a] outline-none" />
                </label>
                <label className="block text-[10px] font-bold uppercase tracking-[0.04em] text-[#858b87]">
                  Language
                  <select value={language} onChange={(event) => setLanguage(event.target.value)} className="mt-2 h-11 w-full rounded-md border border-[#dde4df] bg-white px-3 text-[12px] normal-case tracking-normal text-[#20282a] outline-none">
                    <option>English</option>
                    <option>Amharic</option>
                  </select>
                </label>
                <label className="block text-[10px] font-bold uppercase tracking-[0.04em] text-[#858b87]">
                  Max people
                  <input value={maxPeople} onChange={(event) => setMaxPeople(event.target.value)} className="mt-2 h-11 w-full rounded-md border border-[#dde4df] bg-white px-3 text-[12px] normal-case tracking-normal text-[#20282a] outline-none" />
                </label>
              </div>

              <p className="mt-5 flex items-start gap-2 text-[11px] leading-[1.5] text-[#969994]">
                <span className="flex h-4 w-4 shrink-0 items-center justify-center rounded-full border border-[#969994] text-[9px]">i</span>
                People already contacted, or found in an earlier search for this profile, are left out automatically.
              </p>
            </section>

            <div className="flex gap-3">
              <button type="button" onClick={() => void findProspects()} disabled={isLoading || isSearching} className="h-11 rounded-md bg-[#08706d] px-5 text-[12px] font-semibold text-white disabled:opacity-70">
                {isSearching ? "Searching..." : "Find prospects"}
              </button>
              <button type="button" onClick={() => void saveProfile()} disabled={isLoading || isSearching} className="h-11 rounded-md border border-[#dde4df] bg-[#fcfaf7] px-5 text-[12px] font-semibold text-[#343c3b] disabled:opacity-70">
                {isLoading ? "Saving..." : "Save profile"}
              </button>
            </div>

            {statusMessage && (
              <p className="mt-4 rounded-md border border-[#dfe4df] bg-white px-4 py-3 text-[12px] text-[#343c3b]">
                {statusMessage}
              </p>
            )}
          </div>
        )}
      </section>
    </main>
  );
}
