import { useEffect, useState } from "react";
import { api, AppSettings } from "../lib/api";

export default function Settings() {
  const [followUpDays, setFollowUpDays] = useState("5");
  const [senderName, setSenderName] = useState("");
  const [senderLinkedin, setSenderLinkedin] = useState("");
  const [senderEmail, setSenderEmail] = useState("");
  const [senderPhone, setSenderPhone] = useState("");
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);

  useEffect(() => {
    let cancelled = false;
    api
      .getSettings()
      .then((settings: AppSettings) => {
        if (!cancelled) {
          setFollowUpDays(String(settings.follow_up_days ?? 5));
          setSenderName(settings.sender_name || "");
          setSenderLinkedin(settings.sender_linkedin || "");
          setSenderEmail(settings.sender_email || "");
          setSenderPhone(settings.sender_phone || "");
        }
      })
      .catch((err) => {
        if (!cancelled) setError(err instanceof Error ? err.message : "Failed to load settings");
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  async function onSave(e: React.FormEvent) {
    e.preventDefault();
    const days = Number(followUpDays);
    if (!Number.isFinite(days) || days < 1 || days > 60) {
      setError("Follow-up days must be between 1 and 60");
      return;
    }
    setSaving(true);
    setError(null);
    setSaved(false);
    try {
      const next = await api.updateSettings({
        follow_up_days: Math.round(days),
        sender_name: senderName.trim(),
        sender_linkedin: senderLinkedin.trim(),
        sender_email: senderEmail.trim(),
        sender_phone: senderPhone.trim(),
      });
      setFollowUpDays(String(next.follow_up_days));
      setSenderName(next.sender_name || "");
      setSenderLinkedin(next.sender_linkedin || "");
      setSenderEmail(next.sender_email || "");
      setSenderPhone(next.sender_phone || "");
      setSaved(true);
      window.setTimeout(() => setSaved(false), 2500);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save settings");
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="page settings-page">
      <header className="page-header">
        <div>
          <span className="eyebrow">WORKSPACE</span>
          <h1>Settings</h1>
          <p className="hint">Save the LinkedIn, email, and phone your messages come from, then set the follow-up wait.</p>
        </div>
      </header>

      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      {saved && (
        <p className="success-banner" role="status">
          Settings saved.
        </p>
      )}

      <section className="panel settings-panel">
        <div className="panel-head">
          <div>
            <h2>Your accounts</h2>
            <p className="section-caption">Drafts use these as the sender. Email can be delivered from your mailbox. LinkedIn does not let this app post into your account.</p>
          </div>
        </div>
        {loading ? (
          <div className="empty-state">Loading…</div>
        ) : (
          <form className="settings-form" onSubmit={onSave}>
            <div className="field">
              <label htmlFor="sender-name">Your name</label>
              <input id="sender-name" value={senderName} onChange={(e) => setSenderName(e.target.value)} placeholder="The name on your messages" />
            </div>
            <div className="field">
              <label htmlFor="sender-linkedin">Your LinkedIn</label>
              <input id="sender-linkedin" value={senderLinkedin} onChange={(e) => setSenderLinkedin(e.target.value)} placeholder="https://www.linkedin.com/in/your-name" />
            </div>
            <div className="field">
              <label htmlFor="sender-email">Your email</label>
              <input id="sender-email" type="email" value={senderEmail} onChange={(e) => setSenderEmail(e.target.value)} placeholder="you@company.com" />
            </div>
            <div className="field">
              <label htmlFor="sender-phone">Your phone</label>
              <input id="sender-phone" value={senderPhone} onChange={(e) => setSenderPhone(e.target.value)} placeholder="+251…" />
            </div>
            <div className="field">
              <label htmlFor="follow-up-days">Days before follow-up</label>
              <input
                id="follow-up-days"
                type="number"
                min={1}
                max={60}
                step={1}
                value={followUpDays}
                onChange={(e) => setFollowUpDays(e.target.value)}
                required
              />
              <p className="field-hint">After an email is sent, the next follow-up is due in this many days.</p>
            </div>
            <button type="submit" className="btn btn-primary" disabled={saving}>
              {saving ? "Saving…" : "Save settings"}
            </button>
          </form>
        )}
      </section>
    </div>
  );
}
