import { useEffect, useMemo, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { api, KnowledgeEntry, Prospect, ReplyOutcome, TrackedContact } from "../lib/api";

const OUTCOMES: { id: ReplyOutcome; label: string }[] = [
  { id: "interested", label: "Interested" },
  { id: "booked", label: "Booked" },
  { id: "objection", label: "Objection" },
  { id: "not_now", label: "Not now" },
  { id: "wrong_person", label: "Wrong person" },
  { id: "no_reply", label: "No reply" },
];

const CATEGORY_LABELS: Record<string, string> = {
  tone_length: "Tone",
  angle_selection: "Angle",
  personalization: "Personalization",
  objection_handling: "Objection",
  channel_fit: "Channel",
  formatting: "Format",
  content: "Content",
  other: "Note",
};

const DRAFT_KEY = (runId: string, idx: number) => `getleads:draft:${runId}:${idx}`;

function initials(name?: string | null) {
  return (name || "?")
    .trim()
    .split(/\s+/)
    .slice(0, 2)
    .map((p) => p[0])
    .join("")
    .toUpperCase();
}

function readStashedDraft(runId: string, idx: number): string {
  try {
    return sessionStorage.getItem(DRAFT_KEY(runId, idx)) || "";
  } catch {
    return "";
  }
}

export default function Learn() {
  const [params] = useSearchParams();
  const navigate = useNavigate();
  const contactId = params.get("contactId") || "";
  const runId = params.get("runId") || "";
  const idx = Number(params.get("idx") ?? -1);
  const hasPerson = Boolean(contactId || (runId && !Number.isNaN(idx) && idx >= 0));

  const [contacts, setContacts] = useState<TrackedContact[]>([]);
  const [loadingList, setLoadingList] = useState(true);
  const [prospect, setProspect] = useState<Partial<Prospect> | null>(null);
  const [activeContact, setActiveContact] = useState<TrackedContact | null>(null);
  const [contextLabel, setContextLabel] = useState("");
  const [ourMessage, setOurMessage] = useState("");
  const [reply, setReply] = useState("");
  const [outcome, setOutcome] = useState<ReplyOutcome>("interested");
  const [channel, setChannel] = useState(params.get("channel") || "linkedin");
  const [entries, setEntries] = useState<KnowledgeEntry[]>([]);
  const [loadingKb, setLoadingKb] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [justSaved, setJustSaved] = useState<KnowledgeEntry | null>(null);

  const waitingContacts = useMemo(
    () =>
      contacts.filter((c) =>
        ["awaiting_reply", "contacted", "follow_up_due", "drafted"].includes(c.status),
      ),
    [contacts],
  );

  useEffect(() => {
    let cancelled = false;
    Promise.all([api.listKnowledge(), api.listContacts()])
      .then(([kb, list]) => {
        if (cancelled) return;
        setEntries(kb);
        setContacts(list);
      })
      .catch((err) => {
        if (!cancelled) setError(err instanceof Error ? err.message : "Failed to load data");
      })
      .finally(() => {
        if (!cancelled) {
          setLoadingKb(false);
          setLoadingList(false);
        }
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const personKey = hasPerson ? `${contactId || ""}|${runId}|${idx}` : "";
  if (!hasPerson && (prospect || activeContact || ourMessage || reply || justSaved || contextLabel)) {
    setProspect(null);
    setActiveContact(null);
    setOurMessage("");
    setReply("");
    setJustSaved(null);
    setContextLabel("");
  }

  useEffect(() => {
    if (!hasPerson) return;

    let cancelled = false;
    (async () => {
      try {
        if (contactId) {
          const contact = await api.listContacts().then((list) => list.find((c) => c.id === contactId) || null);
          if (!contact) throw new Error("Contact not found");
          if (cancelled) return;
          setActiveContact(contact);
          setProspect({
            name: contact.name,
            title: contact.title || undefined,
            company: contact.company || undefined,
            linkedin_url: contact.linkedin_url || undefined,
            email: contact.email || undefined,
            phone: contact.phone || undefined,
          });
          setContextLabel([contact.title, contact.company].filter(Boolean).join(" · "));
          setChannel(params.get("channel") || contact.channel || "linkedin");
          let draft = (contact.first_message || contact.last_message || "").trim();
          if (!draft && contact.run_id != null && contact.prospect_index != null) {
            draft = readStashedDraft(contact.run_id, contact.prospect_index);
          }
          setOurMessage(draft);
          setReply("");
          setJustSaved(null);
          setError(null);
          return;
        }

        const run = await api.getRun(runId);
        const p = run.prospects[idx];
        if (!p) throw new Error("Person not found in this search");
        if (cancelled) return;

        const match =
          contacts.find(
            (c) =>
              (p.linkedin_url && c.linkedin_url && c.linkedin_url === p.linkedin_url) ||
              (c.name === p.name && (c.company || "") === (p.company || "")),
          ) || null;

        setActiveContact(match);
        setProspect(p);
        setContextLabel([p.title, p.company].filter(Boolean).join(" · ") || run.name);
        setChannel(params.get("channel") || match?.channel || p.recommended_channel || "linkedin");

        const stashed = readStashedDraft(runId, idx);
        const realMessage = (stashed || match?.first_message || match?.last_message || p.opener || "").trim();
        setOurMessage(realMessage);
        setReply("");
        setJustSaved(null);
        setError(null);
      } catch (err) {
        if (!cancelled) setError(err instanceof Error ? err.message : "Could not open conversation");
      }
    })();

    return () => {
      cancelled = true;
    };
  }, [hasPerson, personKey, contactId, runId, idx, params, contacts]);

  async function refreshSide() {
    const [kb, list] = await Promise.all([api.listKnowledge(), api.listContacts()]);
    setEntries(kb);
    setContacts(list);
  }

  async function onSaveLearning() {
    if (!ourMessage.trim() && !reply.trim()) {
      setError("Add your first message and their reply");
      return;
    }
    if (!reply.trim() && outcome !== "no_reply") {
      setError("Paste their reply, or mark outcome as No reply");
      return;
    }
    setSaving(true);
    setError(null);
    try {
      const result = await api.learnFromReply({
        reply_text: reply.trim() || "(no reply)",
        outcome,
        our_message: ourMessage.trim() || undefined,
        channel,
        prospect: prospect || undefined,
      });
      setJustSaved(result.learning);
      setReply("");
      await refreshSide();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save learning");
    } finally {
      setSaving(false);
    }
  }

  async function onDelete(id: string) {
    try {
      await api.deleteKnowledge(id);
      setEntries((prev) => prev.filter((e) => e.id !== id));
      if (justSaved?.id === id) setJustSaved(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Delete failed");
    }
  }

  if (!hasPerson) {
    return (
      <div className="page learn-page">
        <header className="page-header">
          <div>
            <span className="eyebrow">IMPROVE OVER TIME</span>
            <h1>Learn from talks</h1>
            <p className="hint">
              Only people you’ve contacted and learnings saved in your database appear here.
            </p>
          </div>
          <Link className="btn btn-ghost" to="/contacted">
            Contacted →
          </Link>
        </header>

        {error && (
          <p className="error" role="alert">
            {error}
          </p>
        )}

        <div className="learn-shell">
          <section className="panel learn-main">
            <div className="panel-head">
              <div>
                <h2>Whose reply are you logging?</h2>
                <p className="section-caption">From your contacted list in SQLite</p>
              </div>
            </div>
            {loadingList ? (
              <div className="empty-state">Loading…</div>
            ) : waitingContacts.length === 0 ? (
              <div className="empty-state">
                <strong>No contacted people yet</strong>
                <span>Mark a message as sent on Write outreach. Then come back when they reply.</span>
                <Link className="btn btn-primary" to="/outreach">
                  Write outreach
                </Link>
              </div>
            ) : (
              <div className="outreach-pick-list">
                {waitingContacts.map((c) => (
                  <button
                    type="button"
                    key={c.id}
                    className="outreach-pick"
                    onClick={() => navigate(`/learn?contactId=${encodeURIComponent(c.id)}`)}
                  >
                    <span className="prospect-avatar" aria-hidden="true">
                      {initials(c.name)}
                    </span>
                    <span className="outreach-pick-copy">
                      <strong>{c.name}</strong>
                      <small>{[c.title, c.company].filter(Boolean).join(" · ") || c.status}</small>
                    </span>
                    <span className="row-chevron" aria-hidden="true">
                      ›
                    </span>
                  </button>
                ))}
              </div>
            )}
          </section>

          <aside className="panel learn-side">
            <div className="panel-head">
              <div>
                <h2>What we’ve learned</h2>
                <p className="section-caption">{entries.length} saved in database</p>
              </div>
            </div>
            {loadingKb ? (
              <div className="empty-state">Loading…</div>
            ) : entries.length === 0 ? (
              <div className="empty-state compact">
                <strong>Nothing saved yet</strong>
                <span>Learnings appear here after you save a real reply.</span>
              </div>
            ) : (
              <div className="kb-list compact">
                {entries.map((entry) => (
                  <article key={entry.id} className="kb-card">
                    <div className="kb-card-top">
                      <span className="channel-chip">{CATEGORY_LABELS[entry.category] || entry.category}</span>
                      {entry.outcome && (
                        <span className="channel-chip muted-chip">{entry.outcome.replace(/_/g, " ")}</span>
                      )}
                    </div>
                    <p className="kb-observation">{entry.observation}</p>
                    {entry.prospect_name && <footer className="kb-meta">{entry.prospect_name}</footer>}
                  </article>
                ))}
              </div>
            )}
          </aside>
        </div>
      </div>
    );
  }

  const displayName = prospect?.name || activeContact?.name || "This person";

  return (
    <div className="page learn-page">
      <header className="page-header">
        <div>
          <span className="eyebrow">CONVERSATION</span>
          <h1>{displayName}</h1>
          <p className="hint">{contextLabel || "From your database"}</p>
        </div>
        <div className="header-actions">
          <Link className="btn btn-ghost" to="/learn">
            ← All talks
          </Link>
          <Link className="btn btn-ghost" to="/contacted">
            Contacted →
          </Link>
        </div>
      </header>

      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}

      {justSaved && (
        <p className="success-banner" role="status">
          Saved to SQLite - next searches and drafts will use this.
        </p>
      )}

      <div className="learn-shell">
        <section className="panel learn-thread">
          <div className="thread-person">
            <span className="prospect-avatar" aria-hidden="true">
              {initials(displayName)}
            </span>
            <div>
              <strong>{displayName}</strong>
              <small>{contextLabel || "-"}</small>
            </div>
            <select
              className="thread-channel"
              value={channel}
              onChange={(e) => setChannel(e.target.value)}
              aria-label="Channel"
            >
              <option value="linkedin">LinkedIn</option>
              <option value="email">Email</option>
              <option value="phone">Phone</option>
              <option value="sms">SMS</option>
            </select>
          </div>

          <div className="thread-bubble you">
            <div className="thread-label">Your first message</div>
            <textarea
              className="thread-textarea"
              rows={6}
              value={ourMessage}
              onChange={(e) => setOurMessage(e.target.value)}
              placeholder={
                ourMessage
                  ? undefined
                  : "No saved message yet - paste the exact text you sent"
              }
            />
            {!ourMessage.trim() && (
              <p className="field-hint">We only show messages stored when you marked outreach as sent.</p>
            )}
          </div>

          <div className="thread-bubble them">
            <div className="thread-label">Their reply</div>
            <textarea
              className="thread-textarea"
              rows={5}
              value={reply}
              onChange={(e) => setReply(e.target.value)}
              placeholder="Paste what they wrote back…"
            />
          </div>

          <div className="thread-outcome">
            <span className="thread-label">How did it go?</span>
            <div className="outcome-row" role="radiogroup" aria-label="Outcome">
              {OUTCOMES.map((item) => (
                <button
                  key={item.id}
                  type="button"
                  role="radio"
                  aria-checked={outcome === item.id}
                  className={outcome === item.id ? "outcome-pill active" : "outcome-pill"}
                  onClick={() => setOutcome(item.id)}
                >
                  {item.label}
                </button>
              ))}
            </div>
          </div>

          <div className="thread-actions">
            <button type="button" className="btn btn-primary" onClick={onSaveLearning} disabled={saving}>
              {saving ? "Saving…" : "Save learning"}
            </button>
            <span className="thread-help">Stored in SQLite and reused on the next research run.</span>
          </div>
        </section>

        <aside className="panel learn-side">
          <div className="panel-head">
            <div>
              <h2>Learnings</h2>
              <p className="section-caption">{entries.length} in database</p>
            </div>
          </div>

          {justSaved && (
            <article className="kb-card kb-card-fresh">
              <div className="kb-card-top">
                <span className="channel-chip">Just saved</span>
                <span className="channel-chip muted-chip">
                  {CATEGORY_LABELS[justSaved.category] || justSaved.category}
                </span>
              </div>
              <p className="kb-observation">{justSaved.observation}</p>
              {(justSaved.example_do || justSaved.example_dont) && (
                <div className="kb-examples">
                  {justSaved.example_do && (
                    <p>
                      <span>Do</span> {justSaved.example_do}
                    </p>
                  )}
                  {justSaved.example_dont && (
                    <p>
                      <span>Don’t</span> {justSaved.example_dont}
                    </p>
                  )}
                </div>
              )}
            </article>
          )}

          {loadingKb ? (
            <div className="empty-state">Loading…</div>
          ) : entries.length === 0 ? (
            <div className="empty-state compact">
              <strong>Empty</strong>
              <span>Save this talk to start the knowledge base.</span>
            </div>
          ) : (
            <div className="kb-list">
              {entries.map((entry) => (
                <article key={entry.id} className="kb-card">
                  <div className="kb-card-top">
                    <span className="channel-chip">{CATEGORY_LABELS[entry.category] || entry.category}</span>
                    {entry.outcome && (
                      <span className="channel-chip muted-chip">{entry.outcome.replace(/_/g, " ")}</span>
                    )}
                    <button
                      type="button"
                      className="btn btn-ghost btn-sm kb-delete"
                      onClick={() => onDelete(entry.id)}
                    >
                      Remove
                    </button>
                  </div>
                  <p className="kb-observation">{entry.observation}</p>
                  {entry.our_message && (
                    <p className="kb-snippet">
                      <span>We sent</span>
                      {entry.our_message}
                    </p>
                  )}
                  {entry.reply_text && entry.reply_text !== "(no reply)" && (
                    <p className="kb-snippet them">
                      <span>They said</span>
                      {entry.reply_text}
                    </p>
                  )}
                  <footer className="kb-meta">
                    {entry.prospect_name && <span>{entry.prospect_name}</span>}
                    <span>{new Date(entry.created_at).toLocaleDateString()}</span>
                  </footer>
                </article>
              ))}
            </div>
          )}
        </aside>
      </div>
    </div>
  );
}
