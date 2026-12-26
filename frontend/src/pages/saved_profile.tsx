import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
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

function uniqueProfiles(profiles: CustomerProfile[]): CustomerProfile[] {
  const seen = new Set<string>();

  return profiles.filter((profile) => {
    const normalizedKey = JSON.stringify({
      company_name: profile.company_name.trim().toLowerCase(),
      website_url: profile.website_url.trim().toLowerCase(),
      summary: profile.summary.trim().toLowerCase(),
      product_description: profile.product_description.trim().toLowerCase(),
      target_roles: [...profile.target_roles].map((role) => role.trim().toLowerCase()).sort(),
      value_proposition: profile.value_proposition.trim().toLowerCase(),
      pain_points: [...profile.pain_points].map((painPoint) => painPoint.trim().toLowerCase()).sort(),
    });

    if (seen.has(normalizedKey)) return false;
    seen.add(normalizedKey);
    return true;
  });
}

export default function SavedProfiles() {
  const navigate = useNavigate();
  const [profiles, setProfiles] = useState<CustomerProfile[]>([]);
  const [statusMessage, setStatusMessage] = useState("");

  useEffect(() => {
    const controller = new AbortController();

    async function loadProfiles() {
      const token = localStorage.getItem("access_token");
      const response = await fetch("/api/v1/profiles", {
        headers: {
          "Content-Type": "application/json",
          ...(token ? { Authorization: `Bearer ${token}` } : {}),
        },
        signal: controller.signal,
      });
      if (response.ok) {
        const loadedProfiles = (await response.json()) as CustomerProfile[];
        setProfiles(uniqueProfiles(loadedProfiles));
      }
    }

    void loadProfiles().catch(() => undefined);
    return () => controller.abort();
  }, []);

  function openProfile(profile: CustomerProfile) {
    navigate("/prospects", { state: { profile } });
  }

  async function deleteProfile(profile: CustomerProfile) {
    const token = localStorage.getItem("access_token");
    if (!token) {
      setStatusMessage("Please sign in again before deleting a profile.");
      return;
    }
    if (!window.confirm(`Delete "${profile.company_name}"?`)) return;

    try {
      const response = await fetch(`/api/v1/profiles/${profile.id}`, {
        method: "DELETE",
        headers: { Authorization: `Bearer ${token}` },
      });

      if (response.status === 404) {
        setProfiles((current) => current.filter((item) => item.id !== profile.id));
        setStatusMessage("This profile no longer exists.");
        return;
      }
      if (!response.ok) throw new Error("Unable to delete this profile.");

      setProfiles((current) => current.filter((item) => item.id !== profile.id));
      setStatusMessage("Profile deleted.");
    } catch (caughtError) {
      setStatusMessage(caughtError instanceof Error ? caughtError.message : "Unable to delete this profile.");
    }
  }

  const uniqueProfilesList = uniqueProfiles(profiles);

  return (
    <main className="min-h-screen bg-[#f4f1e9] text-[#202a2d]">
      <Sidebar />

      <section className="ml-[180px] max-lg:ml-0">
        <div className="mx-auto max-w-[1040px] px-8 py-12 max-md:px-4 max-md:py-8">
          <p className="mb-3 text-[10px] font-bold uppercase tracking-[0.08em] text-[#9b9b94]">
            Sales workspace
          </p>

          <div className="mb-6 flex items-start justify-between gap-4">
            <div>
              <h1 className="font-serif text-[30px] leading-tight tracking-[-0.02em] text-[#20282a]">
                Saved profiles
              </h1>
              <p className="mt-2 text-[12px] text-[#969994]">
                Reuse a customer profile to start a new search in one step.
              </p>
            </div>
            <button
              type="button"
              onClick={() => navigate("/prospects", { state: { newProfile: true } })}
              className="h-11 shrink-0 rounded-md bg-[#08706d] px-5 text-[12px] font-semibold text-white"
            >
              New profile
            </button>
          </div>

          {statusMessage && (
            <p className="mb-4 rounded-md border border-[#dfe4df] bg-white px-4 py-3 text-[12px]">{statusMessage}</p>
          )}

          {profiles.length === 0 ? (
            <section className="rounded-xl border border-[#dfe4df] bg-[#fcfaf7] px-6 py-10 text-center">
              <p className="text-[13px] font-semibold">No saved profiles yet</p>
              <p className="mt-2 text-[12px] text-[#969994]">
                Create and save a customer profile from the Find prospects page.
              </p>
            </section>
          ) : (
            <section className="overflow-hidden rounded-xl border border-[#dfe4df] bg-[#fcfaf7]">
              {uniqueProfilesList.map((profile) => (
                <article
                  key={profile.id}
                  className="flex min-h-[76px] items-center justify-between gap-4 border-b border-[#e7e5de] px-5 py-4 last:border-b-0"
                >
                  <div className="min-w-0">
                    <h2 className="truncate text-[13px] font-bold">{profile.company_name}</h2>
                    <p className="mt-1 truncate text-[12px] text-[#969994]">
                      {profile.product_description || profile.summary || profile.website_url}
                      {profile.target_roles.length > 0 && ` · ${profile.target_roles.length} roles used`}
                    </p>
                  </div>
                  <div className="flex shrink-0 gap-2">
                    <button
                      type="button"
                      onClick={() => openProfile(profile)}
                      className="h-10 rounded-md border border-[#dfe4df] bg-white px-5 text-[12px] font-semibold text-[#343c3b]"
                    >
                      Edit
                    </button>
                    <button
                      type="button"
                      onClick={() => void deleteProfile(profile)}
                      className="h-10 rounded-md border border-[#d7aaa0] bg-white px-5 text-[12px] font-semibold text-[#9a5547]"
                    >
                      Delete
                    </button>
                    <button
                      type="button"
                      onClick={() => openProfile(profile)}
                      className="h-10 rounded-md bg-[#08706d] px-5 text-[12px] font-semibold text-white"
                    >
                      Search
                    </button>
                  </div>
                </article>
              ))}
            </section>
          )}
        </div>
      </section>
    </main>
  );
}
