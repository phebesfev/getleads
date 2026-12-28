import { useEffect, useMemo, useState } from "react";
import { Link, useLocation } from "react-router-dom";

interface ProspectLead {
  id: string;
  run_id: string;
  company_id: string;
  company_name: string;
  name: string;
  role: string;
  linkedin_url: string;
  fit_score: number | null;
  fit_reason: string | null;
  factors: Record<string, number>;
  claims: Array<Record<string, string>>;
  unknowns: string[];
}

interface SearchHistoryItem {
  runId: string;
  title: string;
  searchLanguage: string;
  createdAt: string;
  leads: ProspectLead[];
}

interface ContactRead {
  id: string;
  lead_id: string;
  contact_address: string;
  status: string;
  channel: string;
}

interface MessageDraftRead {
  id: string;
  contact_id: string;
  subject: string;
  body: string;
  version: number;
  is_approved: boolean;
  approved_version: number | null;
  status: string;
}

const storageKey = "getleads_search_history";

export default function Outreach() {
  const location = useLocation();
  const routeState = location.state as { runId?: string; leadId?: string } | null;

  const [history, setHistory] = useState<SearchHistoryItem[]>(() => {
    try {
      const saved = JSON.parse(localStorage.getItem(storageKey) || "[]") as unknown;
      return Array.isArray(saved) ? (saved as SearchHistoryItem[]) : [];
    } catch {
      return [];
    }
  });
  const [selectedId, setSelectedId] = useState<string | null>(routeState?.leadId || null);
  const [searchTerm, setSearchTerm] = useState("");
  const [channel, setChannel] = useState("LinkedIn");
  const [language, setLanguage] = useState("EN");
  const [message, setMessage] = useState<MessageDraftRead | null>(null);
  const [subject, setSubject] = useState("");
  const [body, setBody] = useState("");
  const [contactId, setContactId] = useState<string | null>(null);
  const [contactAddress, setContactAddress] = useState("");
  const [recipientEmail, setRecipientEmail] = useState("");
  const [isDrafting, setIsDrafting] = useState(false);
  const [isEditing, setIsEditing] = useState(false);
  const [isSaving, setIsSaving] = useState(false);
  const [isApproving, setIsApproving] = useState(false);
  const [isSending, setIsSending] = useState(false);
  const [statusMessage, setStatusMessage] = useState("");

  const allLeads = useMemo(() => {
    const selectedRun = routeState?.runId
      ? history.find((item) => item.runId === routeState.runId)
      : history[0];

    if (selectedRun) return selectedRun.leads;
    return history.flatMap((item) => item.leads);
  }, [history, routeState?.runId]);

  useEffect(() => {
    if (!selectedId && allLeads.length > 0) setSelectedId(allLeads[0].id);
  }, [allLeads, selectedId]);

  useEffect(() => {
    const latestRun = routeState?.runId
      ? history.find((item) => item.runId === routeState.runId)
      : history[0];
    if (!latestRun?.runId) return;
    const selectedRunId = latestRun.runId;

    const controller = new AbortController();

    async function refreshLeads() {
      const token = localStorage.getItem("access_token");
      if (!token) return;

      try {
        const response = await fetch(`/api/v1/searches/${selectedRunId}/leads`, {
          headers: { Authorization: `Bearer ${token}` },
          signal: controller.signal,
        });
        if (!response.ok) return;

        const leads = (await response.json()) as ProspectLead[];
        setHistory((current) => {
          const updated = current.map((item) =>
            item.runId === selectedRunId ? { ...item, leads } : item,
          );
          localStorage.setItem(storageKey, JSON.stringify(updated));
          return updated;
        });
      } finally {
        // The lead refresh is complete when the request finishes.
      }
    }

    void refreshLeads().catch(() => undefined);
    return () => controller.abort();
  }, [routeState?.runId, history[0]?.runId]);

  const filteredLeads = useMemo(() => {
    const term = searchTerm.trim().toLowerCase();
    if (!term) return allLeads;
    return allLeads.filter((lead) =>
      `${lead.name} ${lead.company_name} ${lead.role}`.toLowerCase().includes(term),
    );
  }, [allLeads, searchTerm]);

  const selectedLead = allLeads.find((lead) => lead.id === selectedId) || filteredLeads[0] || null;

  useEffect(() => {
    setMessage(null);
    setSubject("");
    setBody("");
    setContactId(null);
    setContactAddress("");
    setRecipientEmail("");
    setIsEditing(false);
    setStatusMessage("");
  }, [selectedLead?.id]);

  async function generateDraft() {
    if (!selectedLead) return;

    const token = localStorage.getItem("access_token");
    if (!token) {
      setStatusMessage("Please sign in again.");
      return;
    }

    setIsDrafting(true);
    setStatusMessage("");

    const headers = {
      "Content-Type": "application/json",
      Authorization: `Bearer ${token}`,
    };

    try {
      let resolvedContactId = contactId;

      if (!resolvedContactId) {
        const createResponse = await fetch("/api/v1/contacts", {
          method: "POST",
          headers,
          body: JSON.stringify({
            lead_id: selectedLead.id,
            contact_address: channel === "Email" ? recipientEmail.trim() : selectedLead.linkedin_url,
            channel: channel === "LinkedIn" ? "linkedin" : "email",
          }),
        });

        if (createResponse.ok) {
          const contact = (await createResponse.json()) as ContactRead;
          resolvedContactId = contact.id;
          setContactAddress(contact.contact_address);
          setRecipientEmail(contact.contact_address);
        } else if (createResponse.status === 409) {
          const contactsResponse = await fetch("/api/v1/contacts", { headers });
          if (!contactsResponse.ok) throw new Error("Unable to load the existing contact.");
          const contacts = (await contactsResponse.json()) as ContactRead[];
          const existingContact = contacts.find((contact) => contact.lead_id === selectedLead.id);
          resolvedContactId = existingContact?.id || null;
          if (existingContact) {
            setContactAddress(existingContact.contact_address);
            if (!recipientEmail.trim()) setRecipientEmail(existingContact.contact_address);
          }
        } else {
          throw new Error(await readApiError(createResponse, "Unable to prepare this prospect for drafting."));
        }

        if (!resolvedContactId) throw new Error("Unable to find or create a contact for this prospect.");
        setContactId(resolvedContactId);
      }

      const draftResponse = await fetch(`/api/v1/contacts/${resolvedContactId}/draft`, {
        method: "POST",
        headers,
        body: JSON.stringify({
          channel: channel === "LinkedIn" ? "linkedin" : "email",
          language: language === "AM" ? "am" : "en",
        }),
      });

      if (!draftResponse.ok) {
        throw new Error(await readApiError(draftResponse, "Unable to draft the outreach message."));
      }

      const draft = (await draftResponse.json()) as MessageDraftRead;
      setMessage(draft);
      setSubject(draft.subject);
      setBody(draft.body);
      setIsEditing(false);
    } catch (caughtError) {
      setStatusMessage(caughtError instanceof Error ? caughtError.message : "Unable to generate the draft.");
    } finally {
      setIsDrafting(false);
    }
  }

  async function readApiError(response: Response, fallback: string) {
    try {
      const body = await response.json();
      return body?.error?.message || body?.detail || fallback;
    } catch {
      return fallback;
    }
  }

  async function copyMessage() {
    try {
      await navigator.clipboard.writeText(subject ? `${subject}\n\n${body}` : body);
      setStatusMessage("Message copied.");
    } catch {
      setStatusMessage("Unable to copy the message.");
    }
  }

  function getHeaders() {
    const token = localStorage.getItem("access_token");
    if (!token) throw new Error("Please sign in again.");
    return {
      "Content-Type": "application/json",
      Authorization: `Bearer ${token}`,
    };
  }

  async function saveMessage() {
    if (!contactId || !message) return;
    setIsSaving(true);
    setStatusMessage("");
    try {
      const response = await fetch(`/api/v1/contacts/${contactId}/messages/${message.id}`, {
        method: "PATCH",
        headers: getHeaders(),
        body: JSON.stringify({ subject, body }),
      });
      if (!response.ok) throw new Error(await readApiError(response, "Unable to save message edits."));
      setMessage((await response.json()) as MessageDraftRead);
      setIsEditing(false);
      setStatusMessage("Message edits saved. Approve the updated version before sending.");
    } catch (caughtError) {
      setStatusMessage(caughtError instanceof Error ? caughtError.message : "Unable to save message edits.");
    } finally {
      setIsSaving(false);
    }
  }

  async function approveMessage() {
    if (!contactId || !message) return;
    setIsApproving(true);
    setStatusMessage("");
    try {
      const response = await fetch(`/api/v1/contacts/${contactId}/messages/${message.id}/approve`, {
        method: "POST",
        headers: getHeaders(),
      });
      if (!response.ok) throw new Error(await readApiError(response, "Unable to approve this message."));
      setMessage((await response.json()) as MessageDraftRead);
      setStatusMessage("Message approved and ready to send.");
    } catch (caughtError) {
      setStatusMessage(caughtError instanceof Error ? caughtError.message : "Unable to approve this message.");
    } finally {
      setIsApproving(false);
    }
  }

  async function sendMessage() {
    if (!contactId || !message || channel !== "Email" || !recipientEmail.trim() || isEditing) return;
    if (!window.confirm("Send this email to the recipient now?")) return;

    setIsSending(true);
    setStatusMessage("");
    try {
      const headers = getHeaders();
      const recipientChanged = recipientEmail.trim() !== contactAddress;
      if (recipientChanged) {
        const contactResponse = await fetch(`/api/v1/contacts/${contactId}`, {
          method: "PATCH",
          headers,
          body: JSON.stringify({ contact_address: recipientEmail.trim(), channel: "email" }),
        });
        if (!contactResponse.ok) throw new Error(await readApiError(contactResponse, "Unable to update the recipient email."));
        const contact = (await contactResponse.json()) as ContactRead;
        setContactAddress(contact.contact_address);
      }

      let currentMessage = message;
      if (recipientChanged || !currentMessage.is_approved || currentMessage.approved_version !== currentMessage.version) {
        const approvalResponse = await fetch(`/api/v1/contacts/${contactId}/messages/${message.id}/approve`, {
          method: "POST",
          headers,
        });
        if (!approvalResponse.ok) throw new Error(await readApiError(approvalResponse, "Unable to approve this message."));
        currentMessage = (await approvalResponse.json()) as MessageDraftRead;
        setMessage(currentMessage);
      }

      const response = await fetch(`/api/v1/contacts/${contactId}/messages/${message.id}/send`, {
        method: "POST",
        headers,
      });
      if (!response.ok) throw new Error(await readApiError(response, "Unable to send this message."));
      setMessage((await response.json()) as MessageDraftRead);
      setStatusMessage("Email sent.");
    } catch (caughtError) {
      setStatusMessage(caughtError instanceof Error ? caughtError.message : "Unable to send this message.");
    } finally {
      setIsSending(false);
    }
  }

  const fitScore = selectedLead?.fit_score == null ? null : Math.round(selectedLead.fit_score);
  const evidence = selectedLead?.claims?.slice(0, 3) || [];

  return (
    <main className="page prospect-workspace">
      <header className="page-header workspace-header">
        <div>
          <h1>Prospect workspace</h1>
          <p className="hint">Research prospects and prepare thoughtful outreach from one place.</p>
        </div>
        <Link className="btn btn-primary" to="/find">Find prospects</Link>
      </header>

      {statusMessage && <p className="success-banner workspace-notice" role="status">{statusMessage}</p>}

      <div className="prospect-workspace-layout">
        <section className="workspace-list panel">
          <div className="workspace-list-head">
            <div className="workspace-tabs" role="tablist" aria-label="Prospect list">
              <button type="button" role="tab" aria-selected="true" className="workspace-tab active">
                All prospects <small>{allLeads.length}</small>
              </button>
            </div>
            <label className="workspace-search">
              <span aria-hidden="true">Search</span>
              <input value={searchTerm} onChange={(event) => setSearchTerm(event.target.value)} placeholder="Name or company" aria-label="Search prospects" />
              {searchTerm && <button type="button" onClick={() => setSearchTerm("")} aria-label="Clear search">×</button>}
            </label>
          </div>

          {filteredLeads.length === 0 ? (
            <div className="workspace-empty">
              <strong>{allLeads.length ? "No prospects match your search" : "No prospects found yet"}</strong>
              <p>{allLeads.length ? "Try a different name or company." : "Run a search to see researched prospects here."}</p>
              {!allLeads.length && <Link className="btn btn-primary" to="/find">Find prospects</Link>}
            </div>
          ) : (
            <div className="workspace-lead-list">
              {filteredLeads.map((lead) => (
                <button key={lead.id} type="button" className={`workspace-lead ${selectedLead?.id === lead.id ? "active" : ""}`} onClick={() => setSelectedId(lead.id)}>
                  <span className="prospect-avatar" aria-hidden="true">{lead.name.trim().split(/\s+/).slice(0, 2).map((part) => part[0]).join("").toUpperCase()}</span>
                  <span className="workspace-lead-copy">
                    <strong>{lead.name || "Unknown prospect"}</strong>
                    <small>{lead.role || "Role not listed"}{lead.company_name ? ` · ${lead.company_name}` : ""}</small>
                    <small className="workspace-lead-run">{history.find((item) => item.leads.some((entry) => entry.id === lead.id))?.title || "Prospect search"}</small>
                  </span>
                  <span className="workspace-lead-badges">
                    {lead.fit_score != null ? <span className="workspace-fit">{Math.round(lead.fit_score)} fit</span> : <span className="workspace-fit">New</span>}
                  </span>
                </button>
              ))}
            </div>
          )}
        </section>

        {selectedLead && <div className="workspace-detail">
            <section className="workspace-research panel">
              {selectedLead ? (
                <>
                  <div className="workspace-detail-heading">
                    <div className="prospect-avatar" aria-hidden="true">{selectedLead.name.trim().split(/\s+/).slice(0, 2).map((part) => part[0]).join("").toUpperCase()}</div>
                    <div><span className="eyebrow">PROSPECT DETAILS</span><h2>{selectedLead.name || "Unknown prospect"}</h2><p>{selectedLead.role || "Role not listed"}{selectedLead.company_name ? ` · ${selectedLead.company_name}` : ""}</p></div>
                  </div>

                  <div className="workspace-research-grid">
                    <div><span className="fit-reason-label">Profile fit</span><strong className="workspace-fit-score">{fitScore == null ? "Not scored" : `${fitScore}/100`}</strong></div>
                    <div><span className="fit-reason-label">Company</span><p>{selectedLead.company_name || "Not listed"}</p></div>
                    <div><span className="fit-reason-label">Source search</span><p>{history.find((item) => item.leads.some((lead) => lead.id === selectedLead.id))?.title || "Prospect search"}</p></div>
                  </div>

                  <div className="fit-reason"><span className="fit-reason-label">Why this person matches</span><p>{selectedLead.fit_reason || "No fit explanation was returned."}</p></div>

                  <div className="workspace-evidence">
                    <strong>Evidence</strong>
                    {evidence.length > 0 ? (
                      <ul>
                        {evidence.map((claim, index) => <li key={index}>{Object.values(claim).join(": ")}</li>)}
                      </ul>
                    ) : selectedLead.unknowns?.length > 0 ? (
                      <ul>{selectedLead.unknowns.map((item) => <li key={item}>{item}</li>)}</ul>
                    ) : (
                      <p>No additional evidence returned.</p>
                    )}
                  </div>
                </>
              ) : null}
            </section>

            <section className="workspace-compose panel">
              {selectedLead ? (
                <>
                  <div className="panel-head">
                    <div><h2>Outreach message</h2><p className="section-caption">Draft and copy a message for this prospect.</p></div>
                  </div>

                  <div className="compose-toolbar">
                  <div className="channel-tabs">
                    {["LinkedIn", "Email"].map((item) => (
                      <button key={item} type="button" onClick={() => {
                        setChannel(item);
                        setMessage(null);
                        setSubject("");
                        setBody("");
                        setIsEditing(false);
                        if (item === "Email" && !contactAddress.includes("@")) setRecipientEmail("");
                      }} className={`channel-tab ${channel === item ? "active" : ""}`}>{item}</button>
                    ))}
                  </div>

                  <div className="language-switch" role="group" aria-label="Message language">
                    {["EN", "AM"].map((item) => <button key={item} type="button" onClick={() => {
                      setLanguage(item);
                      setMessage(null);
                      setSubject("");
                      setBody("");
                      setIsEditing(false);
                    }} className={`language-switch-btn ${language === item ? "active" : ""}`}>{item}</button>)}
                  </div>
                  </div>

                  {channel === "Email" && (
                    <div className="field">
                      <label htmlFor="outreach-recipient">Recipient email</label>
                      <input id="outreach-recipient" type="email" value={recipientEmail} onChange={(event) => setRecipientEmail(event.target.value)} placeholder="name@company.com" disabled={isSending || message?.status === "sent"} />
                    </div>
                  )}

                  {channel === "Email" && message && (
                    <div className="field">
                      <label htmlFor="outreach-subject">Subject</label>
                      <input id="outreach-subject" value={subject} onChange={(event) => setSubject(event.target.value)} readOnly={!isEditing} />
                    </div>
                  )}

                  <div className="field">
                    <label htmlFor="outreach-message">Message</label>
                    <textarea id="outreach-message" className="outreach-message" rows={7} value={body} onChange={(event) => setBody(event.target.value)} readOnly={!isEditing} placeholder="Generate a draft from the backend." />
                  </div>

                  {message && <p className="workspace-followup-hint" role="status">Status: {message.status}{message.is_approved ? " · Approved" : " · Approval required"}</p>}

                  {selectedLead.linkedin_url && channel === "LinkedIn" && (
                    <a href={selectedLead.linkedin_url} target="_blank" rel="noreferrer" className="workspace-contact-links">Open LinkedIn profile ↗</a>
                  )}

                  <div className="workspace-compose-actions">
                    <button type="button" onClick={() => void generateDraft()} disabled={isDrafting || isSending} className="btn btn-ghost disabled:opacity-50">
                      {isDrafting ? "Generating…" : "Generate draft"}
                    </button>
                    {message && !isEditing && message.status !== "sent" && (
                      <button type="button" onClick={() => setIsEditing(true)} className="btn btn-ghost">Edit</button>
                    )}
                    {isEditing && (
                      <>
                        <button type="button" onClick={() => { setSubject(message?.subject || ""); setBody(message?.body || ""); setIsEditing(false); }} className="btn btn-ghost">Cancel</button>
                        <button type="button" onClick={() => void saveMessage()} disabled={isSaving || !body.trim()} className="btn btn-primary disabled:opacity-50">{isSaving ? "Saving…" : "Save edits"}</button>
                      </>
                    )}
                    {message && !message.is_approved && message.status !== "sent" && !isEditing && (
                      <button type="button" onClick={() => void approveMessage()} disabled={isApproving} className="btn btn-ghost disabled:opacity-50">{isApproving ? "Approving…" : "Approve"}</button>
                    )}
                    {message && channel === "Email" && (
                      <button type="button" onClick={() => void sendMessage()} disabled={!recipientEmail.trim() || isEditing || isSending || message.status === "sent"} className="btn btn-primary disabled:opacity-50">
                        {isSending ? "Sending…" : message.status === "sent" ? "Sent" : "Send email"}
                      </button>
                    )}
                    <button type="button" onClick={() => void copyMessage()} disabled={!message || !body} className="btn btn-ghost disabled:opacity-50">Copy message</button>
                  </div>
                  {statusMessage && <p className="workspace-followup-hint" role="status">{statusMessage}</p>}
                </>
              ) : null}
            </section>
          </div>}
      </div>
    </main>
  );
}
