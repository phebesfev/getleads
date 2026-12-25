import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { api, TrackedContact } from "../lib/api";

type Filter = "all" | "due" | "waiting" | "replied" | "won";

const STATUS_LABEL: Record<string, string> = {
  drafted: "Drafted",
  contacted: "Sent",
  awaiting_reply: "Waiting",
  follow_up_due: "Follow up",
  replied: "Replied",
  interested: "Interested",
  booked: "Booked",
  closed: "Closed",
  do_not_contact: "Do not contact",
};

function initials(name?: string) {
  return (name || "?")
    .trim()
    .split(/\s+/)
    .slice(0, 2)
    .map((p) => p[0])
    .join("")
    .toUpperCase();
}

function formatWhen(value?: string | null) {
  if (!value) return "-";
  const d = new Date(value);
  if (Number.isNaN(d.getTime())) return value;
  return new Intl.DateTimeFormat(undefined, { dateStyle: "medium" }).format(d);
}

function daysUntil(value?: string | null) {
  if (!value) return null;
  const d = new Date(value);
  if (Number.isNaN(d.getTime())) return null;
  const diff = Math.ceil((d.getTime() - Date.now()) / (1000 * 60 * 60 * 24));
  return diff;
}

export default function Contacted() {
  const [contacts, setContacts] = useState<TrackedContact[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [filter, setFilter] = useState<Filter>("all");
  const [activeId, setActiveId] = useState<string | null>(null);
  const [followDraft, setFollowDraft] = useState("");
  const [followSubject, setFollowSubject] = useState("");
  const [composing, setComposing] = useState(false);
  const [copied, setCopied] = useState(false);
  const [saving, setSaving] = useState(false);
  const [query, setQuery] = useState("");

  async function refresh() {
    const list = await api.listContacts();
    setContacts(list);
    return list;
  }

  useEffect(() => {
    let cancelled = false;
    api
      .listContacts()
      .then((list) => {
        if (!cancelled) setContacts(list);
      })
      .catch((err) => {
        if (!cancelled) setError(err instanceof Error ? err.message : "Failed to load contacts");
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const counts = useMemo(() => {
    const due = contacts.filter((c) => c.status === "follow_up_due" || (daysUntil(c.follow_up_at) != null && daysUntil(c.follow_up_at)! <= 0 && ["awaiting_reply", "contacted"].includes(c.status))).length;
    const waiting = contacts.filter((c) => c.status === "awaiting_reply" || c.status === "contacted").length;
    const replied = contacts.filter((c) => ["replied", "interested"].includes(c.status)).length;
    const won = contacts.filter((c) => c.status === "booked").length;
    return { due, waiting, replied, won, all: contacts.length };
  }, [contacts]);

  const visible = useMemo(() => {
    const needle = query.trim().toLocaleLowerCase();
    const matching = contacts.filter((c) => {
      const dueIn = daysUntil(c.follow_up_at);
      const isDue = c.status === "follow_up_due" || (dueIn != null && dueIn <= 0 && ["awaiting_reply", "contacted"].includes(c.status));
      const inFilter = filter === "all" || (filter === "due" && isDue) ||
        (filter === "waiting" && ["awaiting_reply", "contacted"].includes(c.status)) ||
        (filter === "replied" && ["replied", "interested"].includes(c.status)) || (filter === "won" && c.status === "booked");
      const inSearch = !needle || [c.name, c.title, c.company, c.email, c.phone].filter(Boolean).join(" ").toLocaleLowerCase().includes(needle);
      return inFilter && inSearch;
    });
    return matching.sort((a, b) => (daysUntil(a.follow_up_at) ?? Number.POSITIVE_INFINITY) - (daysUntil(b.follow_up_at) ?? Number.POSITIVE_INFINITY));
  }, [contacts, filter, query]);

  const active = contacts.find((c) => c.id === activeId) || null;

  async function openFollowUp(contact: TrackedContact) {
    setActiveId(contact.id);
    setFollowDraft("");
    setFollowSubject("");
    setCopied(false);
    setComposing(true);
    setError(null);
    try {
      const draft = await api.composeFollowUp({
        contact_id: contact.id,
        contact,
        channel: contact.channel || "linkedin",
        first_message: contact.first_message || contact.last_message || undefined,
      });
      setFollowDraft(draft.message);
      setFollowSubject(draft.subject || "");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not draft follow-up");
    } finally {
      setComposing(false);
    }
  }

  async function copyFollowUp() {
    if (!followDraft.trim()) return;
    const payload =
      active?.channel === "email" && followSubject.trim()
        ? `Subject: ${followSubject.trim()}\n\n${followDraft}`
        : followDraft;
    try {
      await navigator.clipboard.writeText(payload);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 2000);
    } catch {
      setError("Clipboard blocked. Copy the message manually.");
    }
  }

  async function markFollowUpSent() {
    if (!active) return;
    setSaving(true);
    setError(null);
    try {
      await api.updateContact(active.id, {
        bump_follow_up: true,
        last_message: followDraft || active.last_message || undefined,
        status: "awaiting_reply",
      });
      await refresh();
      setFollowDraft("");
      setFollowSubject("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not update contact");
    } finally {
      setSaving(false);
    }
  }

  async function setStatus(contact: TrackedContact, status: string) {
    setSaving(true);
    try {
      await api.updateContact(contact.id, { status });
      await refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Update failed");
    } finally {
      setSaving(false);
    }
  }

  async function removeContact(id: string) {
    try {
      await api.deleteContact(id);
      setContacts((prev) => prev.filter((c) => c.id !== id));
      if (activeId === id) setActiveId(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Delete failed");
    }
  }

  return (
    <div className="page contacted-page">
      <header className="page-header">
        <div>
          <span className="eyebrow">PIPELINE</span>
          <h1>Contacted people</h1>
          <p className="hint">
            Track outreach, manage follow-ups, and keep your prospect searches up to date.
          </p>
        </div>
        <Link className="btn btn-ghost" to="/outreach">
          Write outreach
        </Link>
      </header>

      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}

      <div className="contact-overview" aria-label="Contact pipeline summary">
        <button type="button" className={`contact-stat ${filter === "all" ? "selected" : ""}`} onClick={() => setFilter("all")}><span>All contacts</span><strong>{counts.all}</strong></button>
        <button type="button" className={`contact-stat contact-stat-due ${filter === "due" ? "selected" : ""}`} onClick={() => setFilter("due")}><span>Follow-ups due</span><strong>{counts.due}</strong></button>
        <button type="button" className={`contact-stat ${filter === "waiting" ? "selected" : ""}`} onClick={() => setFilter("waiting")}><span>Awaiting reply</span><strong>{counts.waiting}</strong></button>
        <button type="button" className={`contact-stat ${filter === "replied" ? "selected" : ""}`} onClick={() => setFilter("replied")}><span>Replied</span><strong>{counts.replied}</strong></button>
        <button type="button" className={`contact-stat ${filter === "won" ? "selected" : ""}`} onClick={() => setFilter("won")}><span>Booked</span><strong>{counts.won}</strong></button>
      </div>
      <div className="contact-toolbar">
      <div className="contact-filters" role="tablist" aria-label="Filter contacts">
        {(
          [
            ["all", "All"],
            ["due", "Follow up"],
            ["waiting", "Waiting"],
            ["replied", "Replied"],
            ["won", "Booked"],
          ] as [Filter, string][]
        ).map(([id, label]) => (
          <button
            key={id}
            type="button"
            role="tab"
            className={filter === id ? "contact-filter active" : "contact-filter"}
            aria-selected={filter === id}
            onClick={() => setFilter(id)}
          >
            {label}
          </button>
        ))}
      </div>
      <label className="contact-search"><span aria-hidden="true">Find</span><input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Search people or companies" aria-label="Search contacted people" />{query && <button type="button" aria-label="Clear search" onClick={() => setQuery("")}>x</button>}</label>
      </div>

      <div className={`contact-shell ${active ? "has-detail" : ""}`}>
        <section className="panel contact-list-panel">
          {loading ? (
            <div className="contact-skeleton-list" aria-label="Loading contacts" aria-busy="true">{[0, 1, 2].map((n) => <div className="contact-skeleton" key={n}><i /><i /><i /></div>)}</div>
          ) : visible.length === 0 ? (
            <div className="empty-state">
              <strong>{filter === "all" ? "No one contacted yet" : "Nothing in this view"}</strong>
              <span>
                {filter === "all"
                  ? "When you mark an outreach message as sent, the person appears here with a follow-up date."
                  : "Try another filter or clear your search."}
              </span>
              {filter === "all" && (
                <Link className="btn btn-primary" to="/outreach">
          Write outreach
                </Link>
              )}
            </div>
          ) : (
            <div className="contact-rows">
              {visible.map((contact) => {
                const dueIn = daysUntil(contact.follow_up_at);
                const isDue = contact.status === "follow_up_due" || (dueIn != null && dueIn <= 0 && ["awaiting_reply", "contacted"].includes(contact.status));
                return (
                  <article
                    key={contact.id}
                    className={`contact-row ${activeId === contact.id ? "active" : ""} ${isDue ? "due" : ""}`}
                  >
                    <button type="button" className="contact-row-main" onClick={() => setActiveId(contact.id)}>
                      <span className="prospect-avatar" aria-hidden="true">
                        {initials(contact.name)}
                      </span>
                      <span className="contact-row-copy">
                        <strong>{contact.name}</strong>
                        <small>
                          {[contact.title, contact.company].filter(Boolean).join(" / ") || "No company listed"}
                        </small>
                      </span>
                      <span className={`status-pill status-${contact.status}`}>
                        {STATUS_LABEL[contact.status] || contact.status}
                      </span>
                    </button>
                    <div className="contact-row-meta">
                      <span>
                        Follow up {formatWhen(contact.follow_up_at)}
                        {dueIn != null && contact.status !== "booked" && contact.status !== "closed" ? (
                          <em>{dueIn <= 0 ? " · due now" : ` · in ${dueIn}d`}</em>
                        ) : null}
                      </span>
                      <div className="contact-row-actions">
                        {(isDue || contact.status === "awaiting_reply") && (
                          <button type="button" className="btn btn-primary btn-sm" onClick={() => openFollowUp(contact)}>
                            Write follow-up
                          </button>
                        )}
                        <Link
                          className="btn btn-ghost btn-sm"
                          to={`/learn?contactId=${encodeURIComponent(contact.id)}&channel=${encodeURIComponent(contact.channel || "linkedin")}`}
                        >
                          Log reply
                        </Link>
                      </div>
                    </div>
                  </article>
                );
              })}
            </div>
          )}
        </section>

        {active && (
          <aside className="panel contact-detail">
            <div className="thread-person">
              <span className="prospect-avatar" aria-hidden="true">
                {initials(active.name)}
              </span>
              <div>
                <strong>{active.name}</strong>
                <small>{[active.title, active.company].filter(Boolean).join(" / ") || "Company not listed"}</small>
              </div>
              <button type="button" className="btn btn-ghost btn-sm" onClick={() => setActiveId(null)}>
                Close
              </button>
            </div>

            <div className="contact-detail-grid">
              <div>
                <span className="fit-reason-label">Status</span>
                <select
                  value={active.status}
                  onChange={(e) => setStatus(active, e.target.value)}
                  disabled={saving}
                >
                  {Object.entries(STATUS_LABEL).map(([id, label]) => (
                    <option key={id} value={id}>
                      {label}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <span className="fit-reason-label">Channel</span>
                <p>{active.channel || "linkedin"}</p>
              </div>
              <div>
                <span className="fit-reason-label">First touch</span>
                <p>{formatWhen(active.contacted_at)}</p>
              </div>
              <div>
                <span className="fit-reason-label">Follow up</span>
                <p>{formatWhen(active.follow_up_at)}</p>
              </div>
            </div>

            {(active.email || active.phone) && <div className="contact-detail-links">{active.email && <a href={`mailto:${active.email}`}>{active.email}</a>}{active.phone && <a href={`tel:${active.phone}`}>{active.phone}</a>}</div>}

            {active.first_message && (
              <div className="thread-bubble you">
                <div className="thread-label">First message</div>
                <p className="contact-message-preview">{active.first_message}</p>
              </div>
            )}

            {active.reply_text && (
              <div className="thread-bubble them">
                <div className="thread-label">Their reply</div>
                <p className="contact-message-preview">{active.reply_text}</p>
              </div>
            )}

            <div className="follow-compose">
              <div className="panel-head">
                <div>
                  <h2>Follow-up draft</h2>
                  <p className="section-caption">
                    {composing
                      ? "Writing…"
                      : active.follow_up_count
                        ? `Follow-up #${(active.follow_up_count || 0) + 1}`
                        : "Generate when they go quiet"}
                  </p>
                </div>
                <button type="button" className="btn btn-sm" onClick={() => openFollowUp(active)} disabled={composing}>
                  {followDraft ? "Regenerate" : "Generate"}
                </button>
              </div>

              {active.channel === "email" && followDraft && (
                <div className="field">
                  <label htmlFor="fu-subject">Subject</label>
                  <input id="fu-subject" value={followSubject} onChange={(e) => setFollowSubject(e.target.value)} />
                </div>
              )}

              <textarea
                className="outreach-message"
                rows={7}
                value={followDraft}
                onChange={(e) => setFollowDraft(e.target.value)}
                placeholder="Generate a follow-up when there’s been no reply…"
              />

              <div className="outreach-actions">
                <button type="button" className="btn btn-primary" onClick={copyFollowUp} disabled={!followDraft.trim()}>
                  {copied ? "Copied" : "Copy follow-up"}
                </button>
                <button
                  type="button"
                  className="btn"
                  onClick={markFollowUpSent}
                  disabled={saving || !followDraft.trim()}
                >
                  Mark follow-up sent
                </button>
              </div>
            </div>

            <div className="contact-detail-foot">
              {active.linkedin_url && (
                <a className="linkedin-link" href={active.linkedin_url} target="_blank" rel="noopener noreferrer">
                  LinkedIn ↗
                </a>
              )}
              <button type="button" className="btn btn-ghost btn-sm" onClick={() => removeContact(active.id)}>
                Remove
              </button>
            </div>
          </aside>
        )}
      </div>
    </div>
  );
}
