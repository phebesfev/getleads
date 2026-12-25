import { useEffect, useMemo, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { api, AppSettings, KnowledgeEntry, OutreachChannel, Prospect, ReplyOutcome, SalesRun, TrackedContact } from "../lib/api";

type Lead = { key: string; run: SalesRun; index: number; prospect: Prospect; contact?: TrackedContact };
type View = "all" | "discovered" | "contacted";
type WorkspaceTab = "prospects" | "learning";
const OUTCOMES: { id: ReplyOutcome; label: string }[] = [
  { id: "interested", label: "Interested" }, { id: "booked", label: "Booked" },
  { id: "objection", label: "Objection" }, { id: "not_now", label: "Not now" },
  { id: "wrong_person", label: "Wrong person" }, { id: "no_reply", label: "No reply" },
  { id: "other", label: "Other" },
];
const CHANNELS: { id: OutreachChannel; label: string }[] = [
  { id: "linkedin", label: "LinkedIn" }, { id: "email", label: "Email" },
  { id: "phone", label: "Phone" }, { id: "sms", label: "SMS" },
];
type DraftLanguage = "english" | "amharic";
const DRAFT_LANGUAGES: { id: DraftLanguage; label: string; short: string }[] = [
  { id: "english", label: "English", short: "EN" },
  { id: "amharic", label: "Amharic", short: "አማ" },
];
const STATUS_LABEL: Record<string, string> = {
  drafted: "Drafted", contacted: "Sent", awaiting_reply: "Waiting for reply",
  follow_up_due: "Follow-up due", replied: "Replied", interested: "Interested",
  booked: "Booked", closed: "Closed", do_not_contact: "Do not contact",
};

function outcomeForContact(contact?: TrackedContact): ReplyOutcome {
  if (contact?.status === "interested") return "interested";
  if (contact?.status === "booked") return "booked";
  return "other";
}

function initials(name?: string) {
  return (name || "?").trim().split(/\s+/).slice(0, 2).map((part) => part[0]).join("").toUpperCase();
}
function daysUntil(value?: string | null) {
  if (!value) return null;
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? null : Math.ceil((date.getTime() - Date.now()) / 86400000);
}
function formatDate(value?: string | null) {
  if (!value) return "Not set";
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? value : new Intl.DateTimeFormat(undefined, { dateStyle: "medium" }).format(date);
}
function contactForLead(run: SalesRun, index: number, prospect: Prospect, contacts: TrackedContact[]) {
  return contacts.find((contact) => contact.run_id === run.id && contact.prospect_index === index)
    || contacts.find((contact) => prospect.linkedin_url && contact.linkedin_url === prospect.linkedin_url)
    || contacts.find((contact) => contact.name.trim().toLocaleLowerCase() === (prospect.name || "").trim().toLocaleLowerCase()
      && !!contact.company && contact.company.trim().toLocaleLowerCase() === (prospect.company || "").trim().toLocaleLowerCase());
}

export default function Outreach() {
  const [params] = useSearchParams();
  const navigate = useNavigate();
  const [runs, setRuns] = useState<SalesRun[]>([]);
  const [contacts, setContacts] = useState<TrackedContact[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [query, setQuery] = useState("");
  const [view, setView] = useState<View>(params.get("view") === "contacted" ? "contacted" : "all");
  const [workspaceTab, setWorkspaceTab] = useState<WorkspaceTab>(params.get("tab") === "learning" ? "learning" : "prospects");
  const [entries, setEntries] = useState<KnowledgeEntry[]>([]);
  const [learningContactId, setLearningContactId] = useState(params.get("contactId") || "");
  const [ourMessage, setOurMessage] = useState("");
  const [reply, setReply] = useState("");
  const [outcome, setOutcome] = useState<ReplyOutcome>("other");
  const [learningSaving, setLearningSaving] = useState(false);
  const [savedLearning, setSavedLearning] = useState<KnowledgeEntry | null>(null);
  const [activeKey, setActiveKey] = useState("");
  const [channel, setChannel] = useState<OutreachChannel>("linkedin");
  const [draftLanguage, setDraftLanguage] = useState<DraftLanguage>("english");
  const [message, setMessage] = useState("");
  const [subject, setSubject] = useState("");
  const [notes, setNotes] = useState("");
  const [angle, setAngle] = useState("");
  const [checklist, setChecklist] = useState<string[]>([]);
  const [composing, setComposing] = useState(false);
  const [saving, setSaving] = useState(false);
  const [copied, setCopied] = useState(false);
  const [sentNotice, setSentNotice] = useState<string | null>(null);
  const [accounts, setAccounts] = useState<AppSettings | null>(null);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const [runList, contactList, knowledgeList, settings] = await Promise.all([
          api.listRuns(),
          api.listContacts(),
          api.listKnowledge(),
          api.getSettings(),
        ]);
        if (cancelled) return;
        setAccounts(settings);
        setRuns(runList);
        setContacts(contactList);
        setEntries(knowledgeList);
        setError(null);
      } catch (err) {
        if (!cancelled) setError(err instanceof Error ? err.message : "Could not load prospects");
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, []);

  const leads = useMemo<Lead[]>(() => {
    const found = runs.flatMap((run) => run.status === "completed"
      ? run.prospects.map((prospect, index) => ({ key: `${run.id}:${index}`, run, index, prospect, contact: contactForLead(run, index, prospect, contacts) }))
      : []);
    const linkedContactIds = new Set(found.map((lead) => lead.contact?.id).filter(Boolean));
    const standalone = contacts.filter((contact) => !linkedContactIds.has(contact.id)).map((contact) => {
      const run: SalesRun = {
        id: "", name: "Previously contacted", status: "completed", prospects: [],
        created_at: contact.created_at, updated_at: contact.updated_at,
        icp: { company_name: "Saved contact", product_description: "", target_roles: [], target_industries: [], target_geographies: [], linkedin_profile_urls: [] },
      };
      const prospect: Prospect = { name: contact.name, title: contact.title || undefined, company: contact.company || undefined, linkedin_url: contact.linkedin_url || undefined, email: contact.email || undefined, phone: contact.phone || undefined };
      return { key: `contact:${contact.id}`, run, index: -1, prospect, contact };
    });
    return [...found, ...standalone];
  }, [runs, contacts]);
  const contactedCount = leads.filter((lead) => lead.contact).length;
  const waitingReplyCount = contacts.filter((contact) =>
    ["awaiting_reply", "contacted", "follow_up_due"].includes(contact.status) && !contact.reply_text
  ).length;
  const loggedReplyCount = contacts.filter((contact) => !!contact.reply_text).length;
  const visible = useMemo(() => {
    const needle = query.trim().toLocaleLowerCase();
    return leads.filter((lead) => {
      const inView = view === "all" || (view === "contacted" ? !!lead.contact : !lead.contact);
      const inSearch = !needle || [lead.prospect.name, lead.prospect.title, lead.prospect.company, lead.run.name, lead.run.icp.company_name]
        .filter(Boolean).join(" ").toLocaleLowerCase().includes(needle);
      return inView && inSearch;
    }).sort((a, b) => {
      if (view === "contacted") return (daysUntil(a.contact?.follow_up_at) ?? 99999) - (daysUntil(b.contact?.follow_up_at) ?? 99999);
      return (b.prospect.fit_score ?? -1) - (a.prospect.fit_score ?? -1);
    });
  }, [leads, view, query]);
  const active = leads.find((lead) => lead.key === activeKey) || null;
  const learningContact = contacts.find((contact) => contact.id === learningContactId) || null;
  const learningLead = learningContact ? leads.find((lead) => lead.contact?.id === learningContact.id) || null : null;

  const requestedContactId = params.get("contactId") || "";
  if (requestedContactId && contacts.some((contact) => contact.id === requestedContactId) && learningContactId !== requestedContactId) {
    setLearningContactId(requestedContactId);
  } else if (
    workspaceTab === "learning" &&
    !learningContactId &&
    !requestedContactId &&
    active?.contact &&
    learningContactId !== active.contact.id
  ) {
    setLearningContactId(active.contact.id);
  }

  const runIdParam = params.get("runId");
  const indexParam = Number(params.get("idx"));
  const fromUrl =
    runIdParam && Number.isInteger(indexParam)
      ? leads.find((lead) => lead.run.id === runIdParam && lead.index === indexParam) || null
      : null;
  const fallbackKey = visible[0]?.key || "";
  if (fromUrl && activeKey !== fromUrl.key) {
    setActiveKey(fromUrl.key);
  } else if (!fromUrl && leads.length > 0 && activeKey && !visible.some((lead) => lead.key === activeKey) && activeKey !== fallbackKey) {
    setActiveKey(fallbackKey);
  } else if (!fromUrl && !activeKey && fallbackKey) {
    setActiveKey(fallbackKey);
  }

  const [draftKey, setDraftKey] = useState(activeKey);
  if (active && activeKey !== draftKey) {
    setDraftKey(activeKey);
    setChannel((active.contact?.channel || active.prospect.recommended_channel || "linkedin") as OutreachChannel);
    setMessage(active.contact?.last_message || active.contact?.first_message || active.prospect.opener || "");
    setSubject("");
    setAngle("");
    setChecklist([]);
    setNotes("");
    setCopied(false);
  }

  const [syncedLearningId, setSyncedLearningId] = useState(learningContactId);
  if (learningContact && learningContact.id !== syncedLearningId) {
    setSyncedLearningId(learningContact.id);
    setOurMessage(learningContact.last_message || learningContact.first_message || "");
    setReply(learningContact.reply_text || "");
    setChannel((learningContact.channel || "linkedin") as OutreachChannel);
    setOutcome(outcomeForContact(learningContact));
  }

  const fromUrlKey = fromUrl?.key || "";
  useEffect(() => {
    if (!fromUrlKey) return;
    const nextParams = new URLSearchParams();
    if (view === "contacted") nextParams.set("view", "contacted");
    if (workspaceTab === "learning") nextParams.set("tab", "learning");
    const queryString = nextParams.toString();
    navigate(`/outreach${queryString ? `?${queryString}` : ""}`, { replace: true });
  }, [fromUrlKey, navigate, view, workspaceTab]);

  async function saveConversationLearning() {
    if (!learningContact) return;
    if (!ourMessage.trim() && !reply.trim()) { setError("Add the message you sent or the reply you received."); return; }
    if (!reply.trim() && outcome !== "no_reply") { setError("Paste their reply, or select No reply as the outcome."); return; }
    setLearningSaving(true); setError(null);
    try {
      const result = await api.learnFromReply({
        reply_text: reply.trim() || "(no reply)", outcome, our_message: ourMessage.trim() || undefined,
        channel, prospect: learningLead?.prospect,
      });
      setSavedLearning(result.learning);
      setReply("");
      const [nextKnowledge, nextContacts] = await Promise.all([api.listKnowledge(), api.listContacts()]);
      setEntries(nextKnowledge); setContacts(nextContacts);
    } catch (err) { setError(err instanceof Error ? err.message : "Could not save this learning"); }
    finally { setLearningSaving(false); }
  }

  async function deleteLearning(id: string) {
    try { await api.deleteKnowledge(id); setEntries((previous) => previous.filter((entry) => entry.id !== id)); if (savedLearning?.id === id) setSavedLearning(null); }
    catch (err) { setError(err instanceof Error ? err.message : "Could not delete this learning"); }
  }

  async function compose(refine = false) {
    if (!active) return;
    setComposing(true);
    setError(null);
    try {
      if (active.contact) {
        const draft = await api.composeFollowUp({
          contact_id: active.contact.id,
          contact: active.contact,
          channel,
          language: draftLanguage,
          first_message: active.contact.first_message || undefined,
        });
        setMessage(draft.message);
        setSubject(draft.subject || "");
      } else {
        const draft = await api.composeOutreach({
          prospect: active.prospect,
          icp: active.run.icp,
          channel,
          language: draftLanguage,
          notes: notes || undefined,
          existing_message: refine ? message : undefined,
        });
        setMessage(draft.message);
        setSubject(draft.subject || "");
        setAngle(draft.angle || "");
        setChecklist(draft.checklist || []);
        if (draft.channel) setChannel(draft.channel as OutreachChannel);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not draft message");
    } finally {
      setComposing(false);
    }
  }

  async function copyMessage() {
    const content = channel === "email" && subject.trim() ? `Subject: ${subject.trim()}\n\n${message}` : message;
    if (!content.trim()) return;
    try { await navigator.clipboard.writeText(content); setCopied(true); window.setTimeout(() => setCopied(false), 2000); }
    catch { setError("Clipboard blocked. Select and copy the message manually."); }
  }

  async function sendEmail() {
    if (!active || !message.trim()) return;
    setSaving(true);
    setError(null);
    try {
      const result = await api.sendOutreach({
        channel: "email",
        to: active.prospect.email || active.contact?.email || "",
        subject: subject.trim(),
        message: message.trim(),
        prospect: active.prospect,
        name: active.prospect.name,
        title: active.prospect.title,
        company: active.prospect.company,
        linkedin_url: active.prospect.linkedin_url,
        phone: active.prospect.phone,
        run_id: active.run.id,
        prospect_index: active.index,
        contact_id: active.contact?.id,
        bump_follow_up: !!active.contact,
      });
      setContacts(await api.listContacts());
      setSentNotice(`Email sent to ${result.to}.`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not send email");
    } finally {
      setSaving(false);
    }
  }

  async function markSent() {
    if (!active || !message.trim()) return;
    setSaving(true); setError(null);
    try {
      const common = { last_message: message.trim(), channel, status: "awaiting_reply" };
      if (active.contact) await api.updateContact(active.contact.id, { ...common, bump_follow_up: true });
      else await api.upsertContact({ name: active.prospect.name || "Unknown", title: active.prospect.title, company: active.prospect.company, linkedin_url: active.prospect.linkedin_url, email: active.prospect.email, phone: active.prospect.phone, ...common, first_message: message.trim(), run_id: active.run.id, prospect_index: active.index, follow_up_days: 5 });
      const nextContacts = await api.listContacts();
      setContacts(nextContacts);
    } catch (err) { setError(err instanceof Error ? err.message : "Could not save outreach"); }
    finally { setSaving(false); }
  }

  async function updateStatus(status: string) {
    if (!active?.contact) return;
    setSaving(true);
    try { await api.updateContact(active.contact.id, { status }); setContacts(await api.listContacts()); }
    catch (err) { setError(err instanceof Error ? err.message : "Could not update status"); }
    finally { setSaving(false); }
  }

  function openLearning() {
    if (!active) return;
    setWorkspaceTab("learning");
    setLearningContactId(active.contact?.id || "");
    const contactQuery = active.contact ? `&contactId=${encodeURIComponent(active.contact.id)}` : "";
    navigate(`/outreach?tab=learning${contactQuery}`);
  }

  return (
    <div className="page prospect-workspace">
      <header className="page-header workspace-header">
        <div><span className="eyebrow">SALES WORKSPACE</span><h1>Prospect workspace</h1><p className="hint">Research prospects, manage conversations, and improve future outreach in one place.</p></div>
        <Link className="btn btn-primary" to="/find">Find prospects</Link>
      </header>
      {error && <p className="error" role="alert">{error}</p>}
      <div className="workspace-mode-switch" role="tablist" aria-label="Workspace sections">
        <button type="button" role="tab" aria-selected={workspaceTab === "prospects"} className={workspaceTab === "prospects" ? "active" : ""} onClick={() => { setWorkspaceTab("prospects"); navigate(view === "contacted" ? "/outreach?view=contacted" : "/outreach"); }}>Prospects <small>{leads.length}</small></button>
        <button type="button" role="tab" aria-selected={workspaceTab === "learning"} className={workspaceTab === "learning" ? "active" : ""} onClick={() => { setWorkspaceTab("learning"); navigate("/outreach?tab=learning"); }}>Reply tracker <small>{waitingReplyCount}</small></button>
      </div>
      {workspaceTab === "learning" ? (
        <div className="conversation-learning-layout">
          <section className="panel conversation-learning-form">
            <div className="panel-head"><div><h2>Track a reply or outcome</h2><p className="section-caption">Choose someone you contacted, record their reply or no reply, and save the outcome. We also save a reusable insight.</p></div></div>
            <div className="reply-tracker-summary"><span><strong>{waitingReplyCount}</strong> waiting for a reply</span><span><strong>{loggedReplyCount}</strong> replies recorded</span></div>
            {loading ? <div className="workspace-loading">Loading contacts and saved learnings...</div> : contacts.length === 0 ? <div className="workspace-empty"><strong>No contacted people yet</strong><p>Mark outreach as sent from the Prospects tab. Then record what happened here.</p><button className="btn btn-primary" onClick={() => { setWorkspaceTab("prospects"); navigate("/outreach"); }}>Open prospects</button></div> : <>
              <div className="field"><label htmlFor="learning-contact">Choose a contacted person</label><select id="learning-contact" value={learningContactId} onChange={(event) => { const id = event.target.value; setLearningContactId(id); setSavedLearning(null); setOutcome(outcomeForContact(contacts.find((contact) => contact.id === id))); navigate(id ? `/outreach?tab=learning&contactId=${encodeURIComponent(id)}` : "/outreach?tab=learning"); }}><option value="">Select a person</option>{[...contacts].sort((a, b) => {
                const priority = (contact: TrackedContact) => contact.reply_text ? 2 : ["awaiting_reply", "contacted", "follow_up_due"].includes(contact.status) ? 0 : 1;
                return priority(a) - priority(b) || a.name.localeCompare(b.name);
              }).map((contact) => <option key={contact.id} value={contact.id}>{contact.name}{contact.company ? ` / ${contact.company}` : ""} / {STATUS_LABEL[contact.status] || contact.status}</option>)}</select></div>
              {learningContact && <>
                <div className="learning-selected-contact"><span className="prospect-avatar" aria-hidden="true">{initials(learningContact.name)}</span><div><strong>{learningContact.name}</strong><small>{[learningContact.title, learningContact.company].filter(Boolean).join(" / ") || "Contact"}</small></div><span className={`status-pill status-${learningContact.status}`}>{STATUS_LABEL[learningContact.status] || learningContact.status}</span></div>
                <div className="field"><label htmlFor="learning-channel">Channel</label><select id="learning-channel" value={channel} onChange={(event) => setChannel(event.target.value as OutreachChannel)}>{CHANNELS.map((item) => <option key={item.id} value={item.id}>{item.label}</option>)}</select></div>
                <div className="field"><label htmlFor="learning-message">Last message you sent</label><textarea id="learning-message" value={ourMessage} onChange={(event) => setOurMessage(event.target.value)} rows={4} placeholder="Paste the exact message you sent" /></div>
                <div className="field"><label htmlFor="learning-reply">Reply received</label><textarea id="learning-reply" value={reply} onChange={(event) => setReply(event.target.value)} rows={5} placeholder="Paste their reply here. Leave blank if they have not replied." /></div>
                <div className="thread-outcome"><span className="thread-label">Outcome</span><div className="outcome-row" role="radiogroup" aria-label="Conversation outcome">{OUTCOMES.map((item) => <button key={item.id} type="button" role="radio" aria-checked={outcome === item.id} className={outcome === item.id ? "outcome-pill active" : "outcome-pill"} onClick={() => setOutcome(item.id)}>{item.label}</button>)}</div></div>
                <div className="thread-actions"><button type="button" className="btn btn-primary" onClick={() => void saveConversationLearning()} disabled={learningSaving}>{learningSaving ? "Saving..." : "Save reply & outcome"}</button><span className="thread-help">This updates the contact record and saves an insight for future searches and drafts.</span></div>
                {savedLearning && <p className="success-banner" role="status">Reply or outcome tracked. The insight is saved for future research and drafts.</p>}
              </>}
            </>}
          </section>
          <aside className="panel conversation-learning-list">
            <div className="panel-head"><div><h2>Conversation insights</h2><p className="section-caption">{entries.length} saved insights. {loggedReplyCount} contacts have a recorded reply.</p></div></div>
            {entries.length === 0 ? <div className="workspace-empty compact-empty"><strong>No conversation insights yet</strong><p>When you save a reply or outcome, the reusable insight will appear here.</p></div> : <div className="kb-list">{entries.map((entry) => <article className="kb-card" key={entry.id}><div className="kb-card-top"><span className="channel-chip">{entry.category.replace(/_/g, " ")}</span>{entry.outcome && <span className="channel-chip muted-chip">{entry.outcome.replace(/_/g, " ")}</span>}<button type="button" className="btn btn-ghost btn-sm kb-delete" onClick={() => void deleteLearning(entry.id)} aria-label="Delete learning">Delete</button></div><p className="kb-observation">{entry.observation}</p>{entry.source === "reply" && <div className="reply-log-preview"><strong>{entry.outcome === "no_reply" || entry.reply_text === "(no reply)" ? "No reply recorded" : "Reply received"}</strong>{entry.reply_text && entry.reply_text !== "(no reply)" && <p>&ldquo;{entry.reply_text}&rdquo;</p>}{entry.our_message && <small>Message sent: {entry.our_message}</small>}</div>}{entry.prospect_name && <div className="kb-meta">{entry.prospect_name}{entry.prospect_company ? ` / ${entry.prospect_company}` : ""} &middot; {formatDate(entry.created_at)}</div>}</article>)}</div>}
          </aside>
        </div>
      ) : <>
      <div className="workspace-stats">
        <div><span>Found</span><strong>{leads.length}</strong></div>
        <div><span>Contacted</span><strong>{contactedCount}</strong></div>
        <div><span>Follow-ups due</span><strong>{contacts.filter((contact) => contact.status === "follow_up_due" || ((daysUntil(contact.follow_up_at) ?? 999) <= 0 && ["awaiting_reply", "contacted"].includes(contact.status))).length}</strong></div>
        <Link to="/results"><span>Search history</span><strong>View searches <b aria-hidden="true">↗</b></strong></Link>
      </div>

      <div className="prospect-workspace-layout">
        <section className="workspace-list panel">
          <div className="workspace-list-head">
            <div className="workspace-tabs" role="tablist" aria-label="Lead list view">
              {([ ["all", "All leads", leads.length], ["discovered", "Discovered", leads.length - contactedCount], ["contacted", "Contacted", contactedCount] ] as [View, string, number][]).map(([id, label, count]) => <button key={id} type="button" role="tab" aria-selected={view === id} className={view === id ? "workspace-tab active" : "workspace-tab"} onClick={() => { setView(id); const next = leads.find((lead) => id === "all" || (id === "contacted" ? !!lead.contact : !lead.contact)); setActiveKey(next?.key || ""); }}><span>{label}</span><small>{count}</small></button>)}
            </div>
            <label className="workspace-search"><span aria-hidden="true">Search</span><input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Name, company, search" aria-label="Search prospects" />{query && <button type="button" onClick={() => setQuery("")} aria-label="Clear search">x</button>}</label>
          </div>
          {loading ? <div className="workspace-loading" role="status">Loading your prospect workspace...</div> : visible.length === 0 ? (
            <div className="workspace-empty"><strong>{leads.length ? "No leads match this view" : "No prospects found yet"}</strong><p>{leads.length ? "Change the filter or search term." : "Run an ICP search to see matched people here. Your research and outreach will stay together."}</p>{!leads.length && <Link className="btn btn-primary" to="/find">Find prospects</Link>}</div>
          ) : (
            <div className="workspace-lead-list">{visible.map((lead) => {
              const dueIn = daysUntil(lead.contact?.follow_up_at);
              const due = !!lead.contact && (lead.contact.status === "follow_up_due" || (dueIn != null && dueIn <= 0 && ["awaiting_reply", "contacted"].includes(lead.contact.status)));
              return <button key={lead.key} type="button" className={`workspace-lead ${lead.key === activeKey ? "active" : ""} ${due ? "due" : ""}`} onClick={() => setActiveKey(lead.key)}>
                <span className="prospect-avatar" aria-hidden="true">{initials(lead.prospect.name)}</span>
                <span className="workspace-lead-copy"><strong>{lead.prospect.name || "Unknown prospect"}</strong><small>{[lead.prospect.title, lead.prospect.company].filter(Boolean).join(" · ") || lead.run.name}</small><small className="workspace-lead-run">{lead.run.icp.company_name} · {lead.run.name}</small></span>
                <span className="workspace-lead-badges">{lead.contact ? <span className={`status-pill status-${lead.contact.status}`}>{STATUS_LABEL[lead.contact.status] || lead.contact.status}</span> : <span className="workspace-fit">{lead.prospect.fit_score != null ? `${Math.round(lead.prospect.fit_score)} fit` : "New"}</span>}{due && <small>Due</small>}</span>
              </button>;
            })}</div>
          )}
        </section>

        {active && <section className="workspace-detail">
          <div className="workspace-research panel">
            <div className="workspace-detail-heading"><div className="prospect-avatar" aria-hidden="true">{initials(active.prospect.name)}</div><div><span className="eyebrow">{active.run.icp.company_name}</span><h2>{active.prospect.name || "Unknown prospect"}</h2><p>{[active.prospect.title, active.prospect.company].filter(Boolean).join(" · ") || "Role and company not listed"}</p></div>{active.run.id ? <Link className="btn btn-ghost btn-sm" to={`/results/${active.run.id}`}>Search results</Link> : <span className="channel-chip">Saved contact</span>}</div>
            <div className="workspace-research-grid"><div><span className="fit-reason-label">ICP fit</span><strong className="workspace-fit-score">{active.prospect.fit_score != null ? `${Math.round(active.prospect.fit_score)}/100` : "Not scored"}</strong></div><div><span className="fit-reason-label">Location</span><p>{active.prospect.location || "Not listed"}</p></div><div><span className="fit-reason-label">Source search</span><p>{active.run.name}</p></div></div>
            {active.prospect.fit_reason && <div className="fit-reason"><span className="fit-reason-label">Why this person matches</span><p>{active.prospect.fit_reason}</p></div>}
            {active.run.id ? (
              <details className="workspace-icp-context">
                <summary>Defined ICP for this search</summary>
                <p>{active.run.icp.product_description || "Product description not saved."}</p>
                <div>
                  {[
                    ...(active.run.icp.target_roles || []),
                    ...(active.run.icp.target_industries || []),
                    ...(active.run.icp.target_geographies || []),
                    ...(active.run.icp.opportunity_gaps || []),
                  ].map((item) => <span className="channel-chip" key={item}>{item}</span>)}
                </div>
                <Link className="btn btn-ghost btn-sm" to={`/results/${active.run.id}#defined-icp`}>Open full ICP</Link>
              </details>
            ) : null}
            {!!active.prospect.fit_evidence?.length && <div className="workspace-evidence"><strong>Evidence</strong><ul>{active.prospect.fit_evidence.map((item, i) => <li key={`${i}-${item}`}>{item}</li>)}</ul></div>}
            {!!active.prospect.fit_gaps?.length && <div className="workspace-evidence workspace-gaps"><strong>Still unconfirmed</strong><ul>{active.prospect.fit_gaps.map((item, i) => <li key={`${i}-${item}`}>{item}</li>)}</ul></div>}
            {active.prospect.sales_strategy?.recommended_approach && <div className="workspace-evidence"><strong>Suggested approach</strong><p>{active.prospect.sales_strategy.recommended_approach}</p></div>}
            {active.contact && <div className="workspace-contact-state"><div><span className="fit-reason-label">Contact status</span><select aria-label="Contact status" value={active.contact.status} onChange={(event) => void updateStatus(event.target.value)} disabled={saving}>{Object.entries(STATUS_LABEL).map(([key, label]) => <option key={key} value={key}>{label}</option>)}</select></div><div><span className="fit-reason-label">Follow-up</span><p>{formatDate(active.contact.follow_up_at)}{daysUntil(active.contact.follow_up_at) != null && ` · ${daysUntil(active.contact.follow_up_at)! <= 0 ? "due now" : `in ${daysUntil(active.contact.follow_up_at)} days`}`}</p></div></div>}
            <div className="workspace-contact-links">{active.prospect.email && <a href={`mailto:${active.prospect.email}`}>{active.prospect.email}</a>}{active.prospect.phone && <a href={`tel:${active.prospect.phone}`}>{active.prospect.phone}</a>}{active.prospect.linkedin_url && <a href={active.prospect.linkedin_url} target="_blank" rel="noopener noreferrer">LinkedIn profile ↗</a>}</div>
            {active.contact?.reply_text && <div className="thread-bubble them"><div className="thread-label">Their reply</div><p className="contact-message-preview">{active.contact.reply_text}</p></div>}
            {active.contact && <button type="button" className="btn btn-primary btn-sm workspace-log-reply" onClick={openLearning}>Track reply or outcome</button>}
          </div>

          <div className="workspace-compose panel">
            <div className="panel-head"><div><h2>{active.contact ? "Follow-up" : "Outreach"}</h2><p className="section-caption">{active.contact ? `Follow-up ${Number(active.contact.follow_up_count || 0) + 1}` : "Draft a message using the research above."}</p></div><button type="button" className="btn btn-ghost btn-sm" onClick={() => void compose(!!message)} disabled={composing}>{composing ? "Drafting..." : message ? "Regenerate" : "Draft message"}</button></div>
            <div className="compose-toolbar">
              <div className="channel-tabs" role="tablist" aria-label="Outreach channel">{CHANNELS.map((item) => <button key={item.id} type="button" role="tab" aria-selected={channel === item.id} className={channel === item.id ? "channel-tab active" : "channel-tab"} onClick={() => setChannel(item.id)}>{item.label}</button>)}</div>
              <div className="language-switch" role="radiogroup" aria-label="Draft language">
                {DRAFT_LANGUAGES.map((item) => (
                  <button
                    key={item.id}
                    type="button"
                    role="radio"
                    aria-checked={draftLanguage === item.id}
                    title={item.label}
                    className={draftLanguage === item.id ? "language-switch-btn active" : "language-switch-btn"}
                    onClick={() => setDraftLanguage(item.id)}
                  >
                    {item.short}
                  </button>
                ))}
              </div>
            </div>
            {channel === "email" && <div className="field"><label htmlFor="workspace-subject">Subject</label><input id="workspace-subject" value={subject} onChange={(event) => setSubject(event.target.value)} placeholder="Short, specific subject" /></div>}
            <div className="field"><label htmlFor="workspace-message">{active.contact ? "Follow-up message" : "Message"}{draftLanguage === "amharic" ? " (አማርኛ)" : " (English)"}</label><textarea id="workspace-message" className={`outreach-message${draftLanguage === "amharic" ? " outreach-message-am" : ""}`} rows={7} value={message} onChange={(event) => setMessage(event.target.value)} placeholder={draftLanguage === "amharic" ? "መልዕክቱ እዚህ ይታያል..." : "Draft a message based on the verified evidence..."} lang={draftLanguage === "amharic" ? "am" : "en"} /></div>
            {!active.contact && <div className="field"><label htmlFor="workspace-note">Notes for the draft</label><input id="workspace-note" value={notes} onChange={(event) => setNotes(event.target.value)} placeholder="Optional context or tone" /></div>}
            {angle && <div className="fit-reason"><span className="fit-reason-label">Suggested angle</span><p>{angle}</p></div>}
            {!!checklist.length && <ul className="outreach-checklist">{checklist.map((item) => <li key={item}>{item}</li>)}</ul>}
            <div className="workspace-compose-actions">{channel === "email" ? <button type="button" className="btn btn-primary" onClick={() => void sendEmail()} disabled={saving || !message.trim()}>{saving ? "Sending..." : active.contact ? "Send follow-up email" : "Send email"}</button> : <button type="button" className="btn btn-primary" onClick={() => void markSent()} disabled={saving || !message.trim()}>{saving ? "Saving..." : active.contact ? "Mark follow-up sent" : "Mark as contacted"}</button>}<button type="button" className="btn btn-ghost" onClick={() => void copyMessage()} disabled={!message.trim()}>{copied ? "Copied" : "Copy message"}</button></div>
            {sentNotice && <p className="success-banner" role="status">{sentNotice}</p>}
            <p className="workspace-followup-hint">{channel === "email"
              ? `Send email delivers this message${accounts?.sender_email ? ` from ${accounts.sender_email}` : " from your mailbox"} and saves the contact.`
              : channel === "linkedin"
                ? (accounts?.sender_linkedin
                  ? `Your LinkedIn is saved (${accounts.sender_linkedin}). LinkedIn does not let GetLeads post this message into your account, so use Copy message and send it there.`
                  : "Add your LinkedIn in Settings first. LinkedIn still does not let GetLeads post the message for you.")
                : (accounts?.sender_phone
                  ? `Your phone is saved (${accounts.sender_phone}). Phone and SMS are not connected, so GetLeads cannot place the call or text.`
                  : "Add your phone in Settings. Phone and SMS still cannot be sent from this app.")}</p>
          </div>
        </section>}
      </div>
      </>}
    </div>
  );
}
