import { useEffect, useState } from "react";
import { api, AppSettings, OutreachChannel, Prospect, SalesRun, TrackedContact } from "../lib/api";

type DraftLanguage = "english" | "amharic";

const CHANNELS: { id: OutreachChannel; label: string }[] = [
  { id: "linkedin", label: "LinkedIn" },
  { id: "email", label: "Email" },
  { id: "phone", label: "Phone" },
  { id: "sms", label: "SMS" },
];

export type ConversationId = "new" | "sent" | "due" | "replied";

export function conversationState(contact?: TrackedContact): { id: ConversationId; label: string } {
  if (!contact) return { id: "new", label: "Not contacted" };
  if (contact.reply_text) {
    if (contact.status === "interested") return { id: "replied", label: "Replied · interested" };
    if (contact.status === "booked") return { id: "replied", label: "Replied · booked" };
    return { id: "replied", label: "Replied" };
  }
  if (contact.status === "follow_up_due") return { id: "due", label: "Follow-up due" };
  if (contact.status === "interested" || contact.status === "booked") return { id: "replied", label: contact.status === "booked" ? "Booked" : "Replied" };
  if (contact.last_message || contact.first_message || ["awaiting_reply", "contacted", "replied"].includes(contact.status)) {
    return { id: "sent", label: "Message sent" };
  }
  return { id: "new", label: "Not contacted" };
}

export function matchContact(runId: string, index: number, prospect: Prospect, contacts: TrackedContact[]) {
  return contacts.find((contact) => contact.run_id === runId && contact.prospect_index === index)
    || contacts.find((contact) => prospect.linkedin_url && contact.linkedin_url === prospect.linkedin_url)
    || contacts.find((contact) => contact.name.trim().toLocaleLowerCase() === (prospect.name || "").trim().toLocaleLowerCase()
      && !!contact.company && contact.company.trim().toLocaleLowerCase() === (prospect.company || "").trim().toLocaleLowerCase());
}

function formatDay(value?: string | null) {
  if (!value) return "";
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? "" : new Intl.DateTimeFormat(undefined, { dateStyle: "medium" }).format(date);
}

function EmailSequence({ sent, replied, followUpAt, followDays }: { sent: boolean; replied: boolean; followUpAt?: string | null; followDays: number }) {
  const followWhen = formatDay(followUpAt);
  const steps = [
    { title: "1. First email", detail: sent ? "Sent" : "Send the first email below", state: sent ? "done" : "next" },
    { title: "2. Follow-up", detail: replied ? "Stopped, because they replied" : sent ? `If they stay quiet${followWhen ? `, due ${followWhen}` : ""}` : `${followDays} days after the first email`, state: replied ? "stopped" : sent ? "wait" : "later" },
    { title: "3. Stop", detail: replied ? "Their reply is saved on this person" : "Stops on its own when the email reply arrives", state: replied ? "done" : "later" },
  ];
  return (
    <section className="email-sequence" aria-label="Email sequence">
      <h3>Email sequence</h3>
      <ol>
        {steps.map((step) => (
          <li key={step.title} className={`sequence-step sequence-${step.state}`}>
            <strong>{step.title}</strong>
            <span>{step.detail}</span>
          </li>
        ))}
      </ol>
    </section>
  );
}

function initials(name?: string) {
  return (name || "?").trim().split(/\s+/).slice(0, 2).map((part) => part[0]).join("").toUpperCase();
}

export default function PersonChat({
  prospect,
  run,
  index,
  contact,
  onClose,
  onContactsChange,
}: {
  prospect: Prospect;
  run: SalesRun;
  index: number;
  contact?: TrackedContact;
  onClose: () => void;
  onContactsChange: (contacts: TrackedContact[]) => void;
}) {
  const sentText = contact?.last_message || contact?.first_message || "";
  const [channel, setChannel] = useState<OutreachChannel>((contact?.channel || prospect.recommended_channel || "linkedin") as OutreachChannel);
  const [language, setLanguage] = useState<DraftLanguage>("english");
  const [message, setMessage] = useState(sentText ? "" : prospect.opener || "");
  const [subject, setSubject] = useState("");
  const [accounts, setAccounts] = useState<AppSettings | null>(null);
  const [composing, setComposing] = useState(false);
  const [saving, setSaving] = useState(false);
  const [copied, setCopied] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const state = conversationState(contact);

  useEffect(() => {
    api.getSettings().then(setAccounts).catch(() => setAccounts(null));
  }, []);

  useEffect(() => {
    function onKey(event: KeyboardEvent) {
      if (event.key === "Escape") onClose();
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  async function refreshContacts() {
    const next = await api.listContacts();
    onContactsChange(next);
    return next;
  }

  async function draftMessage() {
    setComposing(true);
    setError(null);
    setNotice(null);
    try {
      if (contact && sentText) {
        const draft = await api.composeFollowUp({
          contact_id: contact.id,
          contact,
          channel,
          language,
          first_message: contact.first_message || sentText,
        });
        setMessage(draft.message);
        setSubject(draft.subject || "");
      } else {
        const draft = await api.composeOutreach({
          prospect,
          icp: run.icp,
          channel,
          language,
          existing_message: message || undefined,
        });
        setMessage(draft.message);
        setSubject(draft.subject || "");
        if (draft.channel) setChannel(draft.channel as OutreachChannel);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not draft this message");
    } finally {
      setComposing(false);
    }
  }

  async function copyMessage() {
    const content = channel === "email" && subject.trim() ? `Subject: ${subject.trim()}\n\n${message}` : message;
    if (!content.trim()) return;
    try {
      await navigator.clipboard.writeText(content);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 2000);
    } catch {
      setError("Clipboard blocked. Select the message and copy it yourself.");
    }
  }

  async function sendEmail() {
    if (!message.trim()) return;
    setSaving(true);
    setError(null);
    setNotice(null);
    try {
      const result = await api.sendOutreach({
        channel: "email",
        to: prospect.email || contact?.email || "",
        subject: subject.trim(),
        message: message.trim(),
        prospect,
        name: prospect.name,
        title: prospect.title,
        company: prospect.company,
        linkedin_url: prospect.linkedin_url,
        phone: prospect.phone,
        run_id: run.id,
        prospect_index: index,
        contact_id: contact?.id,
        bump_follow_up: !!contact,
      });
      await refreshContacts();
      setMessage("");
      setNotice(`Email saved for ${result.to}. This person is now Message sent.`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not send email");
    } finally {
      setSaving(false);
    }
  }

  async function markSent() {
    if (!message.trim()) return;
    setSaving(true);
    setError(null);
    setNotice(null);
    try {
      const common = { last_message: message.trim(), channel, status: "awaiting_reply" };
      if (contact) {
        await api.updateContact(contact.id, { ...common, bump_follow_up: true });
      } else {
        await api.upsertContact({
          name: prospect.name || "Unknown",
          title: prospect.title,
          company: prospect.company,
          linkedin_url: prospect.linkedin_url,
          email: prospect.email,
          phone: prospect.phone,
          ...common,
          first_message: message.trim(),
          run_id: run.id,
          prospect_index: index,
          follow_up_days: 5,
        });
      }
      await refreshContacts();
      setMessage("");
      setNotice("Saved. This person is now Message sent, waiting for a reply.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save this message");
    } finally {
      setSaving(false);
    }
  }

  const roleLine = [prospect.title, prospect.company].filter(Boolean).join(" · ") || "Role and company not listed";

  return (
    <div className="chat-backdrop" role="presentation" onClick={onClose}>
      <aside
        className="person-chat"
        role="dialog"
        aria-modal="true"
        aria-labelledby="person-chat-title"
        onClick={(event) => event.stopPropagation()}
      >
        <header className="person-chat-head">
          <div className="prospect-avatar" aria-hidden="true">{initials(prospect.name)}</div>
          <div className="person-chat-identity">
            <span className="eyebrow">Chat with this person</span>
            <h2 id="person-chat-title">{prospect.name || "Unknown prospect"}</h2>
            <p>{roleLine}</p>
            <span className={`conversation-pill conversation-${state.id}`}>{state.label}</span>
          </div>
          <button type="button" className="btn btn-ghost btn-sm" onClick={onClose}>Close</button>
        </header>

        <div className="person-chat-body">
          {error && <p className="error" role="alert">{error}</p>}
          {notice && <p className="success-banner" role="status">{notice}</p>}

          {channel === "email" && <EmailSequence sent={!!sentText} replied={!!contact?.reply_text} followUpAt={contact?.follow_up_at} followDays={accounts?.follow_up_days || 5} />}

          <section className="person-thread" aria-label="Conversation">
            {sentText ? (
              <div className="thread-bubble you">
                <span className="thread-label">You sent</span>
                <p>{sentText}</p>
              </div>
            ) : (
              <p className="person-thread-empty">No message sent yet. Draft one below, then save it against this person.</p>
            )}
            {contact?.reply_text ? (
              <div className="thread-bubble them">
                <span className="thread-label">They replied</span>
                <p>{contact.reply_text}</p>
              </div>
            ) : sentText ? (
              <p className="person-thread-empty">Waiting for a reply. An email reply is added here on its own.</p>
            ) : null}
          </section>

          <section className="person-chat-compose">
            <div className="panel-head">
              <div>
                <h3>{sentText ? "Next message" : "Draft"}</h3>
                <p className="section-caption">{sentText ? "Write the follow-up for this same person." : "This draft stays with this person."}</p>
              </div>
              <button type="button" className="btn btn-ghost btn-sm" onClick={() => void draftMessage()} disabled={composing}>
                {composing ? "Drafting..." : message.trim() ? "Regenerate" : "Draft message"}
              </button>
            </div>
            <div className="compose-toolbar">
              <div className="channel-tabs" role="tablist" aria-label="Channel">
                {CHANNELS.map((item) => (
                  <button key={item.id} type="button" role="tab" aria-selected={channel === item.id} className={channel === item.id ? "channel-tab active" : "channel-tab"} onClick={() => setChannel(item.id)}>{item.label}</button>
                ))}
              </div>
              <div className="language-switch" role="radiogroup" aria-label="Draft language">
                <button type="button" role="radio" aria-checked={language === "english"} className={language === "english" ? "language-switch-btn active" : "language-switch-btn"} onClick={() => setLanguage("english")}>EN</button>
                <button type="button" role="radio" aria-checked={language === "amharic"} className={language === "amharic" ? "language-switch-btn active" : "language-switch-btn"} onClick={() => setLanguage("amharic")}>አማ</button>
              </div>
            </div>
            {channel === "email" && (
              <div className="field">
                <label htmlFor="person-chat-subject">Subject</label>
                <input id="person-chat-subject" value={subject} onChange={(event) => setSubject(event.target.value)} placeholder="Short, specific subject" />
              </div>
            )}
            <div className="field">
              <label htmlFor="person-chat-message">Message{language === "amharic" ? " (አማርኛ)" : " (English)"}</label>
              <textarea id="person-chat-message" className={language === "amharic" ? "outreach-message-am" : undefined} rows={6} value={message} onChange={(event) => setMessage(event.target.value)} placeholder={language === "amharic" ? "መልዕክቱ እዚህ ይታያል..." : "Write or generate the message for this person"} lang={language === "amharic" ? "am" : "en"} />
            </div>
            <div className="workspace-compose-actions">
              {channel === "email" ? (
                <button type="button" className="btn btn-primary" onClick={() => void sendEmail()} disabled={saving || !message.trim()}>{saving ? "Saving..." : sentText ? "Send follow-up email" : "Send email"}</button>
              ) : (
                <button type="button" className="btn btn-primary" onClick={() => void markSent()} disabled={saving || !message.trim()}>{saving ? "Saving..." : sentText ? "Mark follow-up sent" : "Mark as sent"}</button>
              )}
              <button type="button" className="btn btn-ghost" onClick={() => void copyMessage()} disabled={!message.trim()}>{copied ? "Copied" : "Copy message"}</button>
            </div>
            <p className="workspace-followup-hint">
              {channel === "email"
                ? `Send email uses ${accounts?.sender_email || "your mailbox"}. When they reply to that email, this chat shows it. You do not paste it.`
                : channel === "linkedin"
                  ? "Copy the message and send it from LinkedIn. LinkedIn does not share their reply with GetLeads, so only email replies are tracked automatically."
                  : "Call or text them yourself. Phone and SMS replies stay on your phone, so only email replies are tracked automatically."}
            </p>
          </section>
        </div>
      </aside>
    </div>
  );
}
