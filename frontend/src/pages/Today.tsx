import { useState } from "react";
import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";

interface ReplyItem {
  contact_id: string;
  lead_id: string;
  lead_name: string;
  contact_address: string;
  reply_text: string;
  received_at: string;
}

interface DueItem {
  contact_id: string;
  lead_id: string;
  lead_name: string;
  contact_address: string;
  follow_up_at: string | null;
  follow_up_count: number;
}

interface LeadItem {
  lead_id: string;
  name: string;
  role: string;
  linkedin_url: string;
  fit_score: number | null;
  fit_reason: string | null;
}

interface TodayData {
  replies_to_answer: ReplyItem[];
  follow_ups_due: DueItem[];
  best_next_leads: LeadItem[];
}

interface ContactRead {
  id: string;
  contact_address: string;
  channel: "email" | "linkedin";
}

interface MessageRead {
  id: string;
  contact_id: string;
  subject: string;
  body: string;
  version: number;
  is_approved: boolean;
  approved_version: number | null;
  status: string;
}

interface ComposerTarget {
  leadId: string;
  leadName: string;
  contactId: string | null;
  contactAddress: string;
  channel: "email" | "linkedin";
}

async function api<T>(path: string, method = "GET", body?: unknown): Promise<T> {
  const token = localStorage.getItem("access_token");
  if (!token) throw new Error("Your session has expired. Please sign in again.");

  const response = await fetch(`/api/v1${path}`, {
    method,
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${token}`,
    },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  const payload = await response.json().catch(() => null);
  if (!response.ok) {
    throw new Error(payload?.error?.message || payload?.detail || `Request failed (${response.status}).`);
  }
  return payload as T;
}

const formatDate = (value: string | null) => {
  if (!value) return "Not scheduled";
  const date = new Date(/(Z|[+-]\d\d:\d\d)$/.test(value) ? value : `${value}Z`);
  return date.toLocaleDateString(undefined, { month: "short", day: "numeric", year: "numeric" });
};

export default function Today() {
  const todayQuery = useQuery({
    queryKey: ["today"],
    queryFn: () => api<TodayData>("/today"),
  });
  const data = todayQuery.data;
  const [target, setTarget] = useState<ComposerTarget | null>(null);
  const [draft, setDraft] = useState<MessageRead | null>(null);
  const [subject, setSubject] = useState("");
  const [body, setBody] = useState("");
  const [isEditing, setIsEditing] = useState(false);
  const [busyAction, setBusyAction] = useState("");
  const [notice, setNotice] = useState<{ text: string; error: boolean } | null>(null);

  async function run(action: string, callback: () => Promise<void>) {
    setBusyAction(action);
    setNotice(null);
    try {
      await callback();
    } catch (error) {
      setNotice({
        text: error instanceof Error ? error.message : "Something went wrong.",
        error: true,
      });
    } finally {
      setBusyAction("");
    }
  }

  function openComposer(item: LeadItem | DueItem) {
    const isFollowUp = "contact_id" in item;
    const contactAddress = isFollowUp ? item.contact_address : item.linkedin_url;
    const channel = contactAddress.startsWith("http") ? "linkedin" : "email";
    const leadName = isFollowUp ? item.lead_name : item.name;
    setTarget({
      leadId: item.lead_id,
      leadName,
      contactId: isFollowUp ? item.contact_id : null,
      contactAddress: isFollowUp || channel === "linkedin" ? contactAddress : "",
      channel,
    });
    setDraft(null);
    setSubject("");
    setBody("");
    setIsEditing(false);
    setNotice(null);
  }

  async function generateDraft() {
    if (!target) return;
    await run("draft", async () => {
      let contactId = target.contactId;
      let channel = target.channel;
      if (!contactId) {
        const contact = await api<ContactRead>("/contacts", "POST", {
          lead_id: target.leadId,
          contact_address: target.contactAddress.trim(),
          channel,
        });
        contactId = contact.id;
        channel = contact.channel;
        setTarget((current) => current ? {
          ...current,
          contactId: contact.id,
          contactAddress: contact.contact_address,
          channel: contact.channel,
        } : current);
      }

      const message = await api<MessageRead>(`/contacts/${contactId}/draft`, "POST", {
        channel,
        language: "en",
      });
      setDraft(message);
      setSubject(message.subject);
      setBody(message.body);
      setIsEditing(false);
      setNotice({ text: "Draft generated. Review it, save any edits, then approve before sending.", error: false });
    });
  }

  async function saveEdits() {
    if (!target?.contactId || !draft) return;
    await run("save", async () => {
      const message = await api<MessageRead>(
        `/contacts/${target.contactId}/messages/${draft.id}`,
        "PATCH",
        { subject, body },
      );
      setDraft(message);
      setIsEditing(false);
      setNotice({ text: "Edits saved. Approve this version before sending.", error: false });
    });
  }

  async function approveDraft() {
    if (!target?.contactId || !draft) return;
    await run("approve", async () => {
      const message = await api<MessageRead>(
        `/contacts/${target.contactId}/messages/${draft.id}/approve`,
        "POST",
      );
      setDraft(message);
      setNotice({ text: "Message approved. It is ready to send.", error: false });
    });
  }

  async function sendDraft() {
    if (!target?.contactId || !draft || !draft.is_approved || draft.approved_version !== draft.version) return;
    if (!window.confirm(`Send this message to ${target.contactAddress}?`)) return;

    await run("send", async () => {
      await api<MessageRead>(
        `/contacts/${target.contactId}/messages/${draft.id}/send`,
        "POST",
      );
      setTarget(null);
      setDraft(null);
      const result = await todayQuery.refetch({ throwOnError: true });
      if (result.error) throw result.error;
      setNotice({ text: "Message sent. Today has been refreshed with the updated follow-up date.", error: false });
    });
  }

  async function syncInbox() {
    await run("sync", async () => {
      const result = await api<{ synced: number; skipped_duplicates: number }>("/replies/sync", "POST");
      await todayQuery.refetch({ throwOnError: true });
      setNotice({
        text: `${result.synced} new ${result.synced === 1 ? "reply" : "replies"} found. Today is up to date.`,
        error: false,
      });
    });
  }

  const canSend = Boolean(
    target?.channel === "email" && target.contactId && target.contactAddress.includes("@") &&
    draft?.is_approved && draft.approved_version === draft.version && !isEditing,
  );

  return (
    <main className="page contacted-page prospect-workspace today-page">
      <header className="page-header workspace-header">
        <div>
          <h1>Today</h1>
          <p className="hint">Replies first, then overdue follow-ups, then the strongest new prospects.</p>
        </div>
        <div className="contacted-header-actions">
          <button type="button" className="btn btn-ghost" onClick={() => void todayQuery.refetch()} disabled={todayQuery.isFetching || Boolean(busyAction)}>
            {todayQuery.isFetching && !busyAction ? "Refreshing…" : "Refresh Today"}
          </button>
          <button type="button" className="btn btn-primary" onClick={() => void syncInbox()} disabled={Boolean(busyAction)}>
            {busyAction === "sync" ? "Checking inbox…" : "Check inbox"}
          </button>
        </div>
      </header>

      {notice && <p className={`${notice.error ? "error-banner" : "success-banner"} workspace-notice`} role={notice.error ? "alert" : "status"}>{notice.text}</p>}
      {todayQuery.error && <p className="error-banner workspace-notice" role="alert">{todayQuery.error instanceof Error ? todayQuery.error.message : "Couldn’t load today’s list."}</p>}
      {todayQuery.isLoading && <p className="workspace-loading" role="status">Loading Today…</p>}

      {data && (
        <>
          <div className="workspace-stats today-stats">
            <div><span>Replies to answer</span><strong>{data.replies_to_answer.length}</strong></div>
            <div><span>Follow-ups due</span><strong>{data.follow_ups_due.length}</strong></div>
            <div><span>Best next leads</span><strong>{data.best_next_leads.length}</strong></div>
            <div><span>Next step</span><strong>{data.replies_to_answer.length ? "Reply" : data.follow_ups_due.length ? "Follow up" : "Prospect"}</strong></div>
          </div>

          <div className="today-sections">
            <section className="panel today-section">
              <div className="panel-head"><div><span className="eyebrow">INBOX</span><h2>Replies to answer</h2></div><span className="status-pill">{data.replies_to_answer.length}</span></div>
              {data.replies_to_answer.length === 0 ? (
                <div className="workspace-empty compact"><strong>No replies waiting</strong><p>Check the inbox to sync the latest replies.</p></div>
              ) : data.replies_to_answer.map((item) => (
                <article key={item.contact_id} className="today-item">
                  <div className="today-item-heading"><div><strong>{item.lead_name}</strong><small>{item.contact_address} · {formatDate(item.received_at)}</small></div><span className="status-pill status-interested">Reply received</span></div>
                  <p className="contact-message-preview">{item.reply_text}</p>
                  <Link className="btn btn-ghost btn-sm" to="/contacted" state={{ contactId: item.contact_id }}>Open conversation</Link>
                </article>
              ))}
            </section>

            <section className="panel today-section">
              <div className="panel-head"><div><span className="eyebrow">NEXT ACTION</span><h2>Follow-ups due</h2></div><span className="status-pill status-follow_up_due">{data.follow_ups_due.length}</span></div>
              {data.follow_ups_due.length === 0 ? (
                <div className="workspace-empty compact"><strong>Nothing is overdue</strong><p>Due contacts will appear here in oldest-first order.</p></div>
              ) : data.follow_ups_due.map((item) => (
                <article key={item.contact_id} className="today-item">
                  <div className="today-item-heading"><div><strong>{item.lead_name}</strong><small>{item.contact_address || "No address saved"}</small></div><span className="status-pill status-follow_up_due">Due {formatDate(item.follow_up_at)}</span></div>
                  <p className="today-item-meta">{item.follow_up_count} follow-ups already sent</p>
                  <button type="button" className="btn btn-primary btn-sm" onClick={() => openComposer(item)}>Prepare follow-up</button>
                </article>
              ))}
            </section>

            <section className="panel today-section">
              <div className="panel-head"><div><span className="eyebrow">PROSPECTING</span><h2>Best next leads</h2></div><span className="status-pill">Top {data.best_next_leads.length}</span></div>
              {data.best_next_leads.length === 0 ? (
                <div className="workspace-empty compact"><strong>No uncontacted leads yet</strong><p>Run a search to add more prospects.</p><Link className="btn btn-ghost btn-sm" to="/find">Find prospects</Link></div>
              ) : data.best_next_leads.map((lead) => (
                <article key={lead.lead_id} className="today-item">
                  <div className="today-item-heading"><div><strong>{lead.name}</strong><small>{lead.role || "Role not listed"}</small></div><span className="workspace-fit">{lead.fit_score == null ? "Not scored" : `${Math.round(lead.fit_score)} fit`}</span></div>
                  {lead.fit_reason && <p className="today-item-reason">{lead.fit_reason}</p>}
                  <div className="today-item-actions">
                    <button type="button" className="btn btn-primary btn-sm" onClick={() => openComposer(lead)}>Write message</button>
                    {lead.linkedin_url && <a className="btn btn-ghost btn-sm" href={lead.linkedin_url} target="_blank" rel="noreferrer">LinkedIn profile</a>}
                  </div>
                </article>
              ))}
            </section>
          </div>

          {target && (
            <section className="panel today-composer" aria-labelledby="today-composer-title">
              <div className="panel-head">
                <div><span className="eyebrow">OUTREACH</span><h2 id="today-composer-title">Message for {target.leadName}</h2><p className="section-caption">Create a contact, review the draft, approve it, and send.</p></div>
                <button type="button" className="btn btn-ghost btn-sm" onClick={() => { setTarget(null); setDraft(null); }} disabled={Boolean(busyAction)}>Close</button>
              </div>

              {!target.contactId && (
                <div className="today-contact-fields">
                  <div className="field">
                    <label htmlFor="today-channel">Channel</label>
                    <select id="today-channel" value={target.channel} onChange={(event) => setTarget({ ...target, channel: event.target.value as "email" | "linkedin", contactAddress: event.target.value === "linkedin" ? (data.best_next_leads.find((lead) => lead.lead_id === target.leadId)?.linkedin_url || "") : "" })} disabled={Boolean(busyAction)}>
                      <option value="email">Email</option>
                      <option value="linkedin">LinkedIn</option>
                    </select>
                  </div>
                  {target.channel === "email" ? (
                    <div className="field"><label htmlFor="today-recipient">Recipient email</label><input id="today-recipient" type="email" value={target.contactAddress} onChange={(event) => setTarget({ ...target, contactAddress: event.target.value })} placeholder="name@company.com" disabled={Boolean(busyAction)} /></div>
                  ) : <p className="today-contact-address">{target.contactAddress || "No LinkedIn profile is available."}</p>}
                </div>
              )}

              {!draft ? (
                <button type="button" className="btn btn-primary" onClick={() => void generateDraft()} disabled={Boolean(busyAction) || (target.channel === "email" && !target.contactId && !target.contactAddress.includes("@")) || (target.channel === "linkedin" && !target.contactAddress)}>
                  {busyAction === "draft" ? "Generating…" : target.contactId ? "Generate follow-up draft" : "Create contact and draft"}
                </button>
              ) : (
                <>
                  {target.channel === "email" && <div className="field"><label htmlFor="today-subject">Subject</label><input id="today-subject" value={subject} onChange={(event) => setSubject(event.target.value)} readOnly={!isEditing} /></div>}
                  <div className="field"><label htmlFor="today-message">Message</label><textarea id="today-message" className="outreach-message" rows={7} value={body} onChange={(event) => setBody(event.target.value)} readOnly={!isEditing} /></div>
                  <p className="today-draft-status">Draft status: {draft.status}{draft.is_approved ? " · Approved" : " · Approval required"}</p>
                  <div className="today-item-actions">
                    {!isEditing && draft.status !== "sent" && <button type="button" className="btn btn-ghost" onClick={() => setIsEditing(true)}>Edit</button>}
                    {isEditing && <>
                      <button type="button" className="btn btn-ghost" onClick={() => { setSubject(draft.subject); setBody(draft.body); setIsEditing(false); }}>Cancel</button>
                      <button type="button" className="btn btn-primary" onClick={() => void saveEdits()} disabled={Boolean(busyAction) || !body.trim()}>{busyAction === "save" ? "Saving…" : "Save edits"}</button>
                    </>}
                    {!draft.is_approved && !isEditing && <button type="button" className="btn btn-ghost" onClick={() => void approveDraft()} disabled={Boolean(busyAction)}>{busyAction === "approve" ? "Approving…" : "Approve"}</button>}
                    {target.channel === "email" ? (
                      <button type="button" className="btn btn-primary" onClick={() => void sendDraft()} disabled={!canSend || Boolean(busyAction)}>{busyAction === "send" ? "Sending…" : "Send"}</button>
                    ) : (
                      <button type="button" className="btn btn-primary" onClick={() => void navigator.clipboard.writeText(body).then(() => setNotice({ text: "Message copied for LinkedIn.", error: false })).catch(() => setNotice({ text: "Unable to copy the message.", error: true }))} disabled={!body.trim()}>Copy message</button>
                    )}
                  </div>
                </>
              )}
            </section>
          )}
        </>
      )}
    </main>
  );
}