import { useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";

const navItems = [
  { label: "Overview", path: "/overview" },
  { label: "Find prospects", path: "/prospects" },
  { label: "Saved profiles", path: "/prospects" },
  { label: "Prospect workspace", path: "/prospects" },
  { label: "Reply tracker", path: "/prospects" },
  { label: "Search history", path: "/prospects" },
];

export default function Prospects() {
  const navigate = useNavigate();
  const [step, setStep] = useState<1 | 3>(1);
  const [website, setWebsite] = useState("");
  const [description, setDescription] = useState("");
  const [error, setError] = useState("We couldn't load that address. Check the link, or fill in the profile yourself.");
  const [companyName, setCompanyName] = useState("AbyssiniaSoft");
  const [companySize, setCompanySize] = useState("10 to 200 staff");
  const [productDescription, setProductDescription] = useState(
    "Inventory software for Ethiopian shops, with offline stock counts and branch reports.",
  );
  const [searchName, setSearchName] = useState("Inventory software for retailers");
  const [language, setLanguage] = useState("English");
  const [maxPeople, setMaxPeople] = useState("20");

  function logout() {
    localStorage.removeItem("access_token");
    localStorage.removeItem("token_type");
    navigate("/sign-in", { replace: true });
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!website.trim() && !description.trim()) {
      setError("We couldn't load that address. Check the link, or fill in the profile yourself.");
      return;
    }
    setError("");
    setStep(3);
  }

  const steps = (
    <div className="mb-5 flex items-center gap-2 text-[11px]">
      <button
        type="button"
        onClick={() => setStep(1)}
        className={`rounded-full border px-3 py-1.5 ${step === 1 ? "border-[#08706d] text-[#08706d]" : "border-[#dfe4df] text-[#9b9e99]"}`}
      >
        1 Product or website
      </button>
      <span className="rounded-full border border-[#dfe4df] px-3 py-1.5 text-[#9b9e99]">
        2 Analyze
      </span>
      <button
        type="button"
        onClick={() => setStep(3)}
        className={`rounded-full border px-3 py-1.5 ${step === 3 ? "border-[#08706d] text-[#08706d]" : "border-[#dfe4df] text-[#9b9e99]"}`}
      >
        3 Refine profile
      </button>
    </div>
  );

  return (
    <main className="min-h-screen bg-[#F4F2EA] text-[#202a2d]">
      <aside className="fixed inset-y-0 left-0 z-20 flex w-[210px] flex-col border-r border-[#e5e5de] bg-[#F4F2EA] px-7 py-8 max-lg:hidden">
        <h1 className="mb-7 text-[15px] font-bold tracking-[-0.02em] text-[#20282a]">
          GetLeads
        </h1>

        <nav className="flex flex-1 flex-col gap-1">
          {navItems.map((item) => {
            const active = item.label === "Find prospects";
            return (
              <button
                key={item.label}
                type="button"
                onClick={() => navigate(item.path)}
                className={`h-9 rounded-md px-3 text-left text-[13px] ${
                  active
                    ? "bg-[#dce8e5] font-semibold text-[#08706d]"
                    : "text-[#969994]"
                }`}
              >
                {item.label}
              </button>
            );
          })}
        </nav>

        <div className="border-t border-[#e6e4dc] pt-4 text-[11px]">
          <p className="mb-1 font-medium">Hana Tadesse</p>
          <button type="button" onClick={logout} className="text-[#08706d] underline underline-offset-2">
            Log out
          </button>
        </div>
      </aside>

      <section className="ml-[210px] max-lg:ml-0">
        <header className="flex h-16 items-center border-b border-[#e7e5de] bg-[#F4F2EA] px-6 lg:hidden">
          <h1 className="text-[15px] font-bold">GetLeads</h1>
        </header>

        {step === 1 ? (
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

                <button type="submit" className="h-11 rounded-md bg-[#08706d] px-4 text-[12px] font-semibold text-white shadow-sm">
                  Find profile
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
                    {["Purchasing Manager", "Inventory Manager", "Operations Director"].map((role, index) => (
                      <span key={role} className={`rounded-full border px-2 py-1 ${index === 0 || index === 1 ? "border-[#08706d] bg-[#edf5f2]" : "border-[#d7ddd9] bg-white"}`}>{role}</span>
                    ))}
                    <button type="button" className="rounded-full border border-transparent px-2 py-1 text-[#08706d]">+ Add role</button>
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
              <button type="button" className="h-11 rounded-md bg-[#08706d] px-5 text-[12px] font-semibold text-white">Find prospects</button>
              <button type="button" className="h-11 rounded-md border border-[#dde4df] bg-[#fcfaf7] px-5 text-[12px] font-semibold text-[#343c3b]">Save profile</button>
            </div>
          </div>
        )}
      </section>
    </main>
  );
}
