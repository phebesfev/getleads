import { useState } from "react";
import { Link } from "react-router-dom";
import { useQuery, useQueryClient } from "@tanstack/react-query";

interface Contact {
  id: string;
  lead_id: string;
  contact_address: string;
  status: string;
  channel: "email" | "linkedin";
  follow_up_at: string | null;
}
interface Reply {
  id: string;
  contact_id: string;
  reply_text: string;
  received_at: string;
  outcome: string | null;
  asks_to_stop: boolean;
}
interface SentMessage {
  id: string;
  contact_id: string;
  subject: string;
  body: string;
  sent_at: string | null;
}
interface ReplySyncResult { synced: number; skipped_duplicates: number }
interface ReplySuggestion { suggested_outcome: ReplyOutcome; reason: string }
type ReplyOutcome = "interested" | "not_now" | "wrong_person" | "unsubscribe";
const replyOutcomes: { value: ReplyOutcome; label: string }[] = [
  { value: "interested", label: "Interested" },
  { value: "not_now", label: "Not now" },
  { value: "wrong_person", label: "Wrong person" },
  { value: "unsubscribe", label: "Unsubscribe" },
];
interface Lead { id: string; name: string; role: string; company_name: string }
interface Draft { id: string; subject: string; body: string }
type Filter = "all" | "due" | "waiting" | "replied";

async function api<T>(path: string, method = "GET", body?: unknown): Promise<T> {
  const token = localStorage.getItem("access_token");
  if (!token) throw new Error("Your session has expired. Please sign in again.");
  const res = await fetch(`/api/v1${path}`, {
    method,
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${token}`,
    },
    body: body ? JSON.stringify(body) : undefined,
  });
  const data = await res.json().catch(() => null);
  if (!res.ok) throw new Error(data?.error?.message || data?.detail || `Request failed (${res.status})`);
  return data as T;
}

// The backend may send UTC times without a zone, so add one.
const toDate = (v: string) => new Date(/(Z|[+-]\d\d:\d\d)$/.test(v) ? v : `${v}Z`);
const formatDate = (v: string | null) => (v ? toDate(v).toLocaleDateString() : "-");
const formatDateTime = (v: string | null) => (v ? toDate(v).toLocaleString() : "-");
const isWaiting = (c: Contact) => c.status === "sent" || c.status === "follow_up_due";
const isDue = (c: Contact) =>
  c.status === "follow_up_due" ||
  (c.status === "sent" && !!c.follow_up_at && toDate(c.follow_up_at) <= new Date());
const matches: Record<Filter, (c: Contact) => boolean> = {
  all: (c) => isWaiting(c) || c.status === "replied" || c.status === "do_not_contact",
  due: isDue,
  waiting: isWaiting,
  replied: (c) => c.status === "replied" || c.status === "do_not_contact",
};
const labels: Record<Filter, string> = { all: "All contacted", due: "Follow-ups due", waiting: "Awaiting reply", replied: "Replied" };

export default function Contacted() {
  const queryClient = useQueryClient();
  const contactsQuery = useQuery({
    queryKey: ["contacted", "contacts"],
    queryFn: () => api<Contact[]>("/contacts?limit=100"),
  });
  const repliesQuery = useQuery({
    queryKey: ["contacted", "replies"],
    queryFn: () => api<Reply[]>("/replies?limit=100"),
  });
  const [activeId, setActiveId] = useState<string | null>(null);
  const messagesQuery = useQuery({
    queryKey: ["contacted", "messages", activeId],
    queryFn: () => api<SentMessage[]>(`/contacts/${activeId}/messages`),
    enabled: !!activeId,
  });
  const leadsQuery = useQuery({
    queryKey: ["contacted", "lead-names"],
    queryFn: async () => {
      let history: { runId: string }[] = [];
      try {
        const saved = JSON.parse(localStorage.getItem("getleads_search_history") || "[]") as unknown;
        if (Array.isArray(saved)) {
          history = saved.filter((item): item is { runId: string } =>
            typeof item === "object" && item !== null && "runId" in item && typeof item.runId === "string",
          );
        }
      } catch {
        history = [];
      }
      const results = await Promise.allSettled(history.map((item) => api<Lead[]>(`/searches/${item.runId}/leads`)));
      const found = results.flatMap((result) => result.status === "fulfilled" ? result.value : []);
      return Object.fromEntries(found.map((lead) => [lead.id, lead])) as Record<string, Lead>;
    },
  });
  const contacts = contactsQuery.data || [];
  const replies = repliesQuery.data || [];
  const leads = leadsQuery.data || {};
  const [filter, setFilter] = useState<Filter>("all");
  const [search, setSearch] = useState("");
  const [draft, setDraft] = useState<Draft | null>(null);
  const [replyText, setReplyText] = useState("");
  const [asksToStop, setAsksToStop] = useState(false);
  const [replySuggestions, setReplySuggestions] = useState<Record<string, ReplySuggestion>>({});
  const [replyOutcomesById, setReplyOutcomesById] = useState<Record<string, ReplyOutcome>>({});
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState<{ text: string; error: boolean } | null>(null);

  async function refresh() {
    await Promise.all([
      contactsQuery.refetch({ throwOnError: true }),
      repliesQuery.refetch({ throwOnError: true }),
      activeId ? messagesQuery.refetch({ throwOnError: true }) : Promise.resolve(),
    ]);
  }

  function checkInbox() {
    void run(async () => {
      const result = await api<ReplySyncResult>("/replies/sync", "POST");
      await refresh();
      setNotice({ text: `${result.synced} new replies found.`, error: false });
    });
  }

  async function run(action: () => Promise<void>) {
    setBusy(true);
    setNotice(null);
    try {
      await action();
    } catch (error) {
      setNotice({ text: error instanceof Error ? error.message : "Something went wrong.", error: true });
    } finally {
      setBusy(false);
    }
  }

  const loading = contactsQuery.isLoading || repliesQuery.isLoading;
  const loadError = contactsQuery.error || repliesQuery.error || messagesQuery.error;
  const sentMessages = messagesQuery.data || [];
  const nameOf = (c: Contact) => leads[c.lead_id]?.name || c.contact_address || "Unknown contact";

  function select(id: string) {
    setActiveId(id);
    setDraft(null);
    setReplyText("");
    setAsksToStop(false);
    setNotice(null);
  }

  const generate = (c: Contact) =>
    run(async () => {
      setDraft(await api<Draft>(`/contacts/${c.id}/follow-up`, "POST", { channel: c.channel, language: "en" }));
    });

  const send = (c: Contact, d: Draft) => {
    if (!window.confirm(`Send to ${c.contact_address}?\n\nSubject: ${d.subject}\n\n${d.body}`)) return;
    void run(async () => {
      const path = `/contacts/${c.id}/messages/${d.id}`;
      await api(path, "PATCH", { subject: d.subject, body: d.body });
      await api(`${path}/approve`, "POST");
      await api(`${path}/send`, "POST");
      setDraft(null);
      await refresh();
      setNotice({ text: "Follow-up sent. The next follow-up date has been updated.", error: false });
    });
  };

  const logReply = (c: Contact) =>
    run(async () => {
      await api("/replies", "POST", {
        contact_id: c.id,
        reply_text: replyText.trim(),
        channel: c.channel,
        asks_to_stop: asksToStop,
      });
      setReplyText("");
      setAsksToStop(false);
      setDraft(null);
      await refresh();
      setNotice({ text: asksToStop ? "Reply saved. Follow-ups have been stopped." : "Reply saved. The pending follow-up has been cancelled.", error: false });
    });

  const copy = (d: Draft) =>
    run(async () => {
      await navigator.clipboard.writeText(d.body);
      setNotice({ text: "Message copied.", error: false });
    });

  const suggestReplyTag = (reply: Reply) =>
    run(async () => {
      const suggestion = await api<ReplySuggestion>(`/replies/${reply.id}/suggest`, "POST");
      setReplySuggestions((current) => ({ ...current, [reply.id]: suggestion }));
      setReplyOutcomesById((current) => ({ ...current, [reply.id]: suggestion.suggested_outcome }));
      setNotice({ text: "Suggested reply tag ready for review.", error: false });
    });

  const confirmReplyTag = (reply: Reply) => {
    const outcome = replyOutcomesById[reply.id] || replySuggestions[reply.id]?.suggested_outcome;
    if (!outcome) return;
    return run(async () => {
      const confirmedReply = await api<Reply>(`/replies/${reply.id}/confirm`, "POST", { outcome });
      queryClient.setQueryData<Reply[]>(["contacted", "replies"], (current) =>
        current?.map((item) => item.id === confirmedReply.id ? confirmedReply : item),
      );
      if (outcome === "unsubscribe") await contactsQuery.refetch({ throwOnError: true });
      setReplySuggestions((current) => {
        const updated = { ...current };
        delete updated[reply.id];
        return updated;
      });
      setReplyOutcomesById((current) => {
        const updated = { ...current };
        delete updated[reply.id];
        return updated;
      });
      setNotice({
        text: outcome === "unsubscribe"
          ? "Reply tagged unsubscribe. This contact is now marked do not contact."
          : `Reply tagged ${replyOutcomes.find((item) => item.value === outcome)?.label.toLowerCase()}.`,
        error: false,
      });
    });
  };

  function saveLesson(reply: Reply) {
    const observation = window.prompt("What lesson should be saved from this reply?");
    if (!observation?.trim()) return;

    const contact = contacts.find((item) => item.id === reply.contact_id);
    void run(async () => {
      await api("/insights", "POST", {
        category: "general",
        channel: contact?.channel || "email",
        outcome: reply.outcome || "unknown",
        observation: observation.trim(),
      });
      setNotice({ text: "Lesson saved.", error: false });
    });
  }

  const term = search.trim().toLowerCase();
  const visible = contacts.filter(matches[filter]).filter((contact) => {
    if (!term) return true;
    const lead = leads[contact.lead_id];
    return `${lead?.name || ""} ${lead?.company_name || ""} ${contact.contact_address}`.toLowerCase().includes(term);
  });
  const active = visible.find((contact) => contact.id === activeId);
  const dueCount = contacts.filter(isDue).length;
  const waitingCount = contacts.filter(matches.waiting).length;
  const repliedCount = contacts.filter(matches.replied).length;

  return (
    <main className="page contacted-page prospect-workspace">
      <header className="page-header workspace-header">
        <div>
          <h1>Contacted people</h1>
          <p className="hint">Track replies, review follow-ups, and keep each conversation current.</p>
        </div>
        <div className="contacted-header-actions">
          <button type="button" className="btn btn-primary" onClick={checkInbox} disabled={busy || loading}>
            {busy ? "Checking…" : "Check inbox"}
          </button>
          <button type="button" className="btn btn-ghost" onClick={() => void run(refresh)} disabled={busy || loading}>
            Refresh
          </button>
        </div>
      </header>

      {(notice || loadError) && <p className={`${notice?.error || loadError ? "error-banner" : "success-banner"} workspace-notice`} role={notice?.error || loadError ? "alert" : "status"}>{notice?.text || (loadError instanceof Error ? loadError.message : "Unable to load contacts and replies.")}</p>}

      <div className="contact-overview workspace-stats">
        <button type="button" className={filter === "all" ? "selected" : ""} onClick={() => setFilter("all")}><span>All contacted</span><strong>{contacts.filter(matches.all).length}</strong></button>
        <button type="button" className={filter === "due" ? "selected contact-stat-due" : "contact-stat-due"} onClick={() => setFilter("due")}><span>Follow-ups due</span><strong>{dueCount}</strong></button>
        <button type="button" className={filter === "waiting" ? "selected" : ""} onClick={() => setFilter("waiting")}><span>Awaiting reply</span><strong>{waitingCount}</strong></button>
        <button type="button" className={filter === "replied" ? "selected" : ""} onClick={() => setFilter("replied")}><span>Replied</span><strong>{repliedCount}</strong></button>
      </div>

      <div className={`contact-shell ${active ? "has-detail" : ""}`}>
        <section className="panel contact-list-panel workspace-list">
          <div className="workspace-list-head">
            <div className="workspace-tabs" role="tablist" aria-label="Contact filters">
              {(Object.keys(labels) as Filter[]).map((id) => (
                <button key={id} type="button" role="tab" aria-selected={filter === id} className={`workspace-tab ${filter === id ? "active" : ""}`} onClick={() => setFilter(id)}>
                  {labels[id]} <small>{contacts.filter(matches[id]).length}</small>
                </button>
              ))}
            </div>
            <label className="workspace-search contact-workspace-search">
              <span aria-hidden="true">Search</span>
              <input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Name or company" aria-label="Search contacted people" />
              {search && <button type="button" onClick={() => setSearch("")} aria-label="Clear search">×</button>}
            </label>
          </div>
          {visible.length === 0 ? (
            <div className="workspace-empty">
              <strong>{loading ? "Loading contacts…" : search ? "No contacts match your search" : "Nothing in this view"}</strong>
              <p>{loading ? "Fetching contacts and replies from your workspace." : search ? "Try a different name or company." : "Sent outreach and replies will appear here."}</p>
              {!loading && !search && <Link className="btn btn-primary" to="/outreach">Write outreach</Link>}
            </div>
          ) : (
            <div className="contact-rows">
              {visible.map((c) => (
                <article key={c.id} className={`contact-row ${activeId === c.id ? "active" : ""} ${isDue(c) ? "due" : ""}`}>
                  <button type="button" className="contact-row-main" onClick={() => select(c.id)} disabled={busy}>
                    <span className="contact-row-copy">
                      <strong>{nameOf(c)}</strong>
                      <small>{leads[c.lead_id]?.company_name || c.contact_address}</small>
                    </span>
                    <span className="status-pill">{c.status === "do_not_contact" ? "Unsubscribed" : c.status === "replied" ? "Replied" : isDue(c) ? "Follow up" : "Waiting"}</span>
                  </button>
                  {isWaiting(c) && <div className="contact-row-meta">Follow up {formatDate(c.follow_up_at)}</div>}
                </article>
              ))}
            </div>
          )}
        </section>

        {active && visible.some((contact) => contact.id === active.id) && (
          <aside className="panel contact-detail workspace-compose">
            <div className="panel-head">
              <div><span className="eyebrow">CONVERSATION</span><h2>{nameOf(active)}</h2><p className="section-caption">{leads[active.lead_id]?.role || "Contact"}{leads[active.lead_id]?.company_name ? ` · ${leads[active.lead_id].company_name}` : ""}</p></div>
              <span className={`status-pill ${isDue(active) ? "status-follow_up_due" : active.status === "replied" ? "status-interested" : "status-awaiting_reply"}`}>{active.status === "do_not_contact" ? "Unsubscribed" : active.status === "replied" ? "Replied" : isDue(active) ? "Follow-up due" : "Awaiting reply"}</span>
            </div>
            <p className="hint contact-address-line">{active.contact_address || "No address saved"} · {active.channel}</p>

            {[
              ...sentMessages.filter((m) => m.contact_id === active.id).map((m) => ({ kind: "you" as const, at: m.sent_at || "", id: m.id, message: m })),
              ...replies.filter((r) => r.contact_id === active.id).map((r) => ({ kind: "them" as const, at: r.received_at, id: r.id, reply: r })),
            ].sort((a, b) => toDate(a.at || "1970-01-01").getTime() - toDate(b.at || "1970-01-01").getTime()).map((item) => item.kind === "you" ? (
              <div key={`you-${item.id}`} className="thread-bubble you">
                <div className="thread-label">Our message, {formatDateTime(item.message.sent_at)}</div>
                {item.message.subject && <p><strong>{item.message.subject}</strong></p>}
                <p className="contact-message-preview">{item.message.body}</p>
              </div>
            ) : (
              <div key={item.reply.id} className="thread-bubble them">
                <div className="thread-label">Their reply, {formatDateTime(item.reply.received_at)}</div>
                <p className="contact-message-preview">{item.reply.reply_text}</p>
                <div className="reply-tag-controls">
                  <label htmlFor={`tag-${item.reply.id}`}>Tag</label>
                  <select
                    id={`tag-${item.reply.id}`}
                    value={replyOutcomesById[item.reply.id] || item.reply.outcome || ""}
                    onChange={(event) => setReplyOutcomesById((current) => ({ ...current, [item.reply.id]: event.target.value as ReplyOutcome }))}
                    disabled={busy}
                  >
                    <option value="" disabled>Choose a tag</option>
                    {replyOutcomes.map((outcome) => <option key={outcome.value} value={outcome.value}>{outcome.label}</option>)}
                  </select>
                  {!item.reply.outcome && (
                    <button type="button" className="btn btn-ghost btn-sm" onClick={() => void suggestReplyTag(item.reply)} disabled={busy}>
                      {busy ? "Working…" : "Suggest tag"}
                    </button>
                  )}
                  <button type="button" className="btn btn-primary btn-sm" onClick={() => void confirmReplyTag(item.reply)} disabled={busy || !replyOutcomesById[item.reply.id]}>
                    Confirm tag
                  </button>
                  <button type="button" className="btn btn-ghost btn-sm" onClick={() => saveLesson(item.reply)} disabled={busy}>
                    Save lesson
                  </button>
                  {replySuggestions[item.reply.id]?.reason && <small>{replySuggestions[item.reply.id].reason}</small>}
                </div>
              </div>
            ))}

            {isWaiting(active) && (
              <div className="follow-compose">
                <div className="panel-head"><div><h3>Follow-up</h3><p className="section-caption">{active.follow_up_at ? `Next follow-up ${formatDate(active.follow_up_at)}` : "No follow-up date scheduled"}</p></div></div>
                <button type="button" className="btn btn-ghost" onClick={() => void generate(active)} disabled={busy}>
                  {draft ? "Regenerate draft" : "Draft Follow-up"}
                </button>
                {draft && (
                  <>
                    {active.channel === "email" && (
                      <div className="field"><label htmlFor="follow-up-subject">Subject</label><input id="follow-up-subject" value={draft.subject ?? ""} onChange={(e) => setDraft({ ...draft, subject: e.target.value })} /></div>
                    )}
                    <div className="field"><label htmlFor="follow-up-body">Message</label><textarea id="follow-up-body" className="outreach-message" rows={8} value={draft.body ?? ""} onChange={(e) => setDraft({ ...draft, body: e.target.value })} /></div>
                    {active.channel === "email" ? (
                      <button type="button" className="btn btn-primary" onClick={() => send(active, draft)} disabled={busy || !draft.body || !active.contact_address}>
                        Send follow-up
                      </button>
                    ) : (
                      <button type="button" className="btn btn-primary" onClick={() => void copy(draft)}>Copy message</button>
                    )}
                  </>
                )}
              </div>
            )}

            <div className="follow-compose">
              <div className="panel-head"><div><h3>Record a reply</h3><p className="section-caption">Saving a reply stops pending follow-ups.</p></div></div>
              <div className="field"><label htmlFor="reply-received">Reply text</label><textarea id="reply-received" rows={4} value={replyText} onChange={(e) => setReplyText(e.target.value)} placeholder="Paste a reply you received" /></div>
              <label className="contact-stop-check"><input type="checkbox" checked={asksToStop} onChange={(event) => setAsksToStop(event.target.checked)} /> They asked not to be contacted again</label>
              <button type="button" className="btn btn-ghost" onClick={() => void logReply(active)} disabled={busy || !replyText.trim()}>
                {busy ? "Saving…" : "Save reply"}
              </button>
            </div>
          </aside>
        )}
      </div>
    </main>
  );
}
