import { useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";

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

export default function SavedIcps() {
  const navigate = useNavigate();
  const [profiles, setProfiles] = useState<CustomerProfile[]>([]);
  const [statusMessage, setStatusMessage] = useState("");
  const [query, setQuery] = useState("");
  const [loading, setLoading] = useState(true);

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
      setLoading(false);
    }

    void loadProfiles().catch(() => {
      setLoading(false);
    });
    return () => controller.abort();
  }, []);

  function openProfile(profile: CustomerProfile) {
    navigate("/find", { state: { profile } });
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
  const filteredProfiles = useMemo(() => {
    const needle = query.trim().toLocaleLowerCase();
    if (!needle) return uniqueProfilesList;
    return uniqueProfilesList.filter((profile) => [
      profile.company_name,
      profile.website_url,
      profile.summary,
      profile.product_description,
      ...profile.target_roles,
      profile.value_proposition,
      ...profile.pain_points,
    ].filter(Boolean).join(" ").toLocaleLowerCase().includes(needle));
  }, [uniqueProfilesList, query]);

  return (
    <main className="page saved-icps-page">
      <div className="page-header saved-icps-header">
        <div>
          <h1>Saved Profiles</h1>
          <p className="hint">Keep your customer profiles ready to edit or use again.</p>
        </div>
        <button className="btn btn-primary" type="button" onClick={() => navigate("/find", { state: { newProfile: true } })}>
          <span aria-hidden="true">＋</span> Create Profile
        </button>
      </div>

      {statusMessage && <div className="error saved-icps-error" role="status">{statusMessage}</div>}

      {!loading && profiles.length > 0 && (
        <div className="saved-icps-toolbar">
          <div className="saved-icps-count"><strong>{profiles.length}</strong><span>{profiles.length === 1 ? "saved profile" : "saved profiles"}</span></div>
          <label className="icp-search">
            <span aria-hidden="true">⌕</span>
            <input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Search profiles" aria-label="Search saved profiles" />
            {query && <button type="button" aria-label="Clear search" onClick={() => setQuery("")}>×</button>}
          </label>
        </div>
      )}

      {loading ? (
        <div className="saved-icp-grid" aria-label="Loading saved profiles" aria-busy="true">
          {[0, 1, 2].map((key) => <div className="saved-icp-skeleton" key={key}><i /><i /><i /><i /></div>)}
        </div>
      ) : profiles.length === 0 ? (
        <div className="saved-icps-empty">
          <div className="saved-icps-empty-icon" aria-hidden="true">◎</div>
          <h2>No profiles saved yet</h2>
          <p>Define a customer profile from a website, then save it here to reuse in future searches.</p>
          <button className="btn btn-primary" type="button" onClick={() => navigate("/find", { state: { newProfile: true } })}>Create your first Profile</button>
        </div>
      ) : filteredProfiles.length === 0 ? (
        <div className="saved-icps-empty compact-empty">
          <h2>No matching profiles</h2>
          <p>Try a different company, role, or website.</p>
          <button className="btn btn-ghost" type="button" onClick={() => setQuery("")}>Clear search</button>
        </div>
      ) : (
        <div className="saved-icp-grid">
          {filteredProfiles.map((profile) => (
            <article key={profile.id} className="saved-icp-card">
              <div className="saved-icp-card-top">
                <div className="saved-icp-monogram" aria-hidden="true">{(profile.company_name || "P").trim().slice(0, 1).toUpperCase()}</div>
                <div className="saved-icp-heading">
                  <h2 title={profile.company_name}>{profile.company_name || "Unnamed profile"}</h2>
                  <span>{profile.website_url || "Website not specified"}</span>
                </div>
              </div>
              {(profile.summary || profile.product_description) && <p className="saved-icp-summary">{profile.summary || profile.product_description}</p>}
              <div className="saved-icp-targets">
                {profile.target_roles.length > 0 && (
                  <div className="saved-icp-target-row">
                    <span className="saved-icp-label">TARGET ROLES</span>
                    <div className="saved-icp-tags">
                      {profile.target_roles.slice(0, 3).map((role) => <span className="icp-tag" key={role}>{role}</span>)}
                      {profile.target_roles.length > 3 && <span className="icp-tag icp-tag-more">+{profile.target_roles.length - 3}</span>}
                    </div>
                  </div>
                )}
                {profile.pain_points.length > 0 && <div className="saved-icp-meta">{profile.pain_points.slice(0, 3).join(" · ")}</div>}
              </div>
              <div className="saved-icp-card-footer">
                <span className="saved-icp-updated">{profile.is_reviewed ? "Reviewed profile" : "Ready to review"}</span>
                <div className="saved-icp-card-actions">
                  <button className="btn btn-ghost btn-sm" type="button" onClick={() => openProfile(profile)}>Edit</button>
                  <button className="btn btn-danger-ghost btn-sm" type="button" onClick={() => void deleteProfile(profile)}>Delete</button>
                  <button className="btn btn-primary btn-sm" type="button" onClick={() => openProfile(profile)}>Use profile</button>
                </div>
              </div>
            </article>
          ))}
        </div>
      )}
    </main>
  );
}
