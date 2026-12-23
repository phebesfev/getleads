import { useNavigate } from "react-router-dom";

const navItems = [
  "Overview",
  "Find prospects",
  "Saved profiles",
  "Prospect workspace",
  "Reply tracker",
  "Search history",
];

const foundPeople = [
  {
    name: "Rahul Assefa",
    role: "Store Operations Lead, Phassa Retail Group",
    score: 78,
  },
  {
    name: "Samuel Bekele",
    role: "Purchasing Manager, Salam Retail PLC",
    score: 87,
  },
  {
    name: "Meron Alemu",
    role: "Operations Director, Habesha Mart",
    score: 73,
  },
  {
    name: "Yonass Tadesse",
    role: "Head of Procurement, Merkato Wholesale",
    score: 86,
  },
];

export default function Overview() {
  const navigate = useNavigate();

  function logout() {
    localStorage.removeItem("access_token");
    localStorage.removeItem("token_type");
    navigate("/sign-in", { replace: true });
  }

  return (
    <main className="min-h-screen bg-[#f4f1e9] text-[#202a2d]">
      <aside className="fixed inset-y-0 left-0 z-20 flex w-[180px] flex-col border-r border-[#e7e5de] bg-[#F4F2EA] px-4 py-6 max-lg:hidden">
        <h1 className="mb-7 text-[15px] font-bold tracking-[-0.02em] text-[#0d2d31]">
          GetLeads
        </h1>

        <nav className="flex flex-1 flex-col gap-1">
          {navItems.map((item, index) => (
            <button
              key={item}
              type="button"
              onClick={() => item === "Find prospects" && navigate("/prospects")}
              className={`h-9 rounded-md px-3 text-left text-[12px] ${
                index === 0
                  ? "bg-[#dce8e5] font-semibold text-[#08706d]"
                  : "text-[#9da09d]"
              }`}
            >
              {item}
            </button>
          ))}
        </nav>

        <div className="border-t border-[#ece9df] pt-3 text-[11px]">
          <p className="mb-1 font-medium">Hana Tadesse</p>
          <button type="button" onClick={logout} className="text-[#08706d] underline underline-offset-2">
            Log out
          </button>
        </div>
      </aside>

      <section className="ml-[180px] max-lg:ml-0">
        <header className="flex h-[64px] items-center border-b border-[#e7e5de] bg-[#fcfaf5] px-8 lg:hidden">
          <h1 className="text-[15px] font-bold text-[#0d2d31]">GetLeads</h1>
        </header>

        <div className="mx-auto max-w-[1040px] px-8 py-7 max-md:px-4 max-md:py-5">
          <p className="mb-7 text-[10px] font-bold uppercase tracking-[0.08em] text-[#9b9b94]">
            Sales workspace
          </p>

          <h2 className="mb-6 font-serif text-[29px] leading-none tracking-[-0.02em] text-[#20282a]">
            Good morning, Hana.
          </h2>

          <section className="mb-6 min-h-[265px] rounded-xl border border-[#dfe4df] bg-[#fcfaf7] px-8 py-6 max-md:px-5">
            <p className="mb-3 text-[10px] font-bold uppercase tracking-[0.06em] text-[#9b9b94]">
              Best person to contact now
            </p>
            <h3 className="mb-2 font-serif text-[44px] leading-none tracking-[-0.03em] text-[#20282a] max-md:text-[38px]">
              Tigist Haile
            </h3>
            <p className="mb-8 text-[12px] text-[#747b79]">
              Inventory Manager, Addis Fresh Foods · <span className="font-bold text-[#08706d]">91 fit</span>
            </p>
            <p className="mb-7 max-w-[540px] text-[12px] leading-[1.7] text-[#343c3b]">
              Manages stock across three branches and writes openly about losses from paper<br className="max-md:hidden" />
              records. Her role and company type match your profile.
            </p>
            <div className="flex gap-3 max-sm:flex-col">
              <button className="h-10 rounded-md bg-[#08706d] px-5 text-[12px] font-semibold text-white">
                Draft message
              </button>
              <button className="h-10 rounded-md border border-[#dfe4df] bg-white px-5 text-[12px] font-semibold text-[#343c3b]">
                View profile
              </button>
            </div>
          </section>

          <section className="mb-6 grid grid-cols-4 gap-4 max-md:grid-cols-2">
            {[
              ["Searches", "8"],
              ["Completed", "6"],
              ["People found", "47"],
              ["Reply rate", "0%"],
            ].map(([label, value]) => (
              <div key={label} className="h-[78px] rounded-lg border border-[#dfe4df] bg-[#fcfaf7] px-4 py-3">
                <p className="mb-1 text-[10px] font-bold uppercase tracking-[0.04em] text-[#9b9b94]">
                  {label}
                </p>
                <p className="font-serif text-[27px] leading-none text-[#20282a]">{value}</p>
              </div>
            ))}
          </section>

          <section className="grid grid-cols-[minmax(0,1fr)_minmax(280px,220px)] gap-5 max-lg:grid-cols-1">
            <div>
              <div className="mb-5 flex items-end justify-between">
                <h3 className="font-serif text-[15px] font-semibold">Sales pipeline</h3>
                <p className="text-[10px] text-[#929993]">From first match to reply</p>
              </div>

              <div className="grid grid-cols-[repeat(3,1fr)] gap-4 max-md:grid-cols-1">
                <div>
                  <div className="mb-3 flex justify-between text-[10px] uppercase tracking-[0.04em] text-[#9b9b94]">
                    <span>Found · 44</span>
                  </div>
                  {foundPeople.slice(0, 2).map((person) => (
                    <article key={person.name} className="mb-3 rounded-lg border border-[#dfe4df] bg-[#fcfaf7] p-3">
                      <h4 className="mb-1 text-[12px] font-bold">{person.name}</h4>
                      <p className="mb-2 text-[11px] leading-[1.45] text-[#747b79]">{person.role}</p>
                      <p className="text-[11px] font-bold text-[#08706d]">{person.score} fit</p>
                    </article>
                  ))}
                  <article className="mb-3 rounded-lg border border-[#dfe4df] bg-[#fcfaf7] p-3">
                    <h4 className="mb-1 text-[12px] font-bold">Yonas Tadesse</h4>
                    <p className="mb-2 text-[11px] leading-[1.45] text-[#747b79]">Head of Procurement, Merkato Wholesale</p>
                    <p className="text-[11px] font-bold text-[#08706d]">86 fit</p>
                  </article>
                </div>

                <div>
                  <div className="mb-3 flex justify-between text-[10px] uppercase tracking-[0.04em] text-[#9b9b94]">
                    <span>Sent · 3</span>
                  </div>
                  <article className="mb-3 rounded-lg border border-[#dfe4df] bg-[#fcfaf7] p-3">
                    <h4 className="mb-1 text-[12px] font-bold">Meron Alemu</h4>
                    <p className="mb-2 text-[11px] leading-[1.45] text-[#747b79]">Operations Director, Habesha Mart</p>
                    <p className="text-[11px] font-bold text-[#08706d]">73 fit</p>
                  </article>
                </div>

                <div>
                  <div className="mb-3 flex justify-between text-[10px] uppercase tracking-[0.04em] text-[#9b9b94]">
                    <span>Replied · 0</span>
                  </div>
                  <article className="min-h-[92px] rounded-lg border border-[#dfe4df] bg-[#fcfaf7] p-3">
                    <p className="text-[11px] leading-[1.45] text-[#747b79]">Email replies land here on their own. Nothing yet.</p>
                  </article>
                </div>
              </div>
            </div>

            <div className="hidden lg:block" />
          </section>
        </div>
      </section>
    </main>
  );
}
