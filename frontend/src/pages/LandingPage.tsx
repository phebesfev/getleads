import { Link } from "react-router-dom";
import { useAuth } from "../lib/auth";

function Brand() {
  return <Link className="landing-brand" to="/" aria-label="GetLeads home"><span className="landing-brand-mark">G</span><span>GetLeads</span></Link>;
}

function Arrow() {
  return <svg aria-hidden="true" viewBox="0 0 20 20"><path d="M3.5 10h12m-5-5 5 5-5 5" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" /></svg>;
}

export default function LandingPage() {
  const { session } = useAuth();
  const primaryHref = session ? "/find" : "/login";
  const primaryLabel = session ? "Find prospects" : "Get started";

  return (
    <main className="landing-page">
      <header className="landing-header">
        <div className="landing-header-inner">
          <Brand />
          <nav className="landing-nav" aria-label="Main navigation">
            <a href="#how-it-works">How it works</a>
            <a href="#built-for-research">Built for thoughtful research</a>
          </nav>
          <div className="landing-header-actions">
            {session ? <Link className="landing-login" to="/workspace">Workspace</Link> : <Link className="landing-login" to="/login">Sign in</Link>}
            <Link className="landing-button landing-button-small" to={primaryHref}>{primaryLabel}<Arrow /></Link>
          </div>
        </div>
      </header>

      <section className="landing-hero">
        <div className="landing-hero-copy">
          <span className="landing-kicker"><span className="landing-kicker-dot" /> Prospect research, with context</span>
          <h1>Find the right people.<br /><span>Know why they fit.</span></h1>
          <p className="landing-lede">Turn your ideal customer profile into a focused list of prospects, with the research and next steps to move forward confidently.</p>
          <div className="landing-hero-actions">
            <Link className="landing-button" to={primaryHref}>{primaryLabel}<Arrow /></Link>
            <a className="landing-text-link" href="#how-it-works">See how it works <span aria-hidden="true">↓</span></a>
          </div>
          <p className="landing-note">Start with what you know. Review every match before you reach out.</p>
        </div>

        <div className="landing-preview" aria-label="Illustration of a prospect research workspace">
          <div className="preview-window">
            <div className="preview-topline"><div className="preview-dots"><i /><i /><i /></div><span>Prospect research</span><span className="preview-topline-mark">G</span></div>
            <div className="preview-body">
              <div className="preview-sidebar"><span className="preview-sidebar-brand">GetLeads</span><div className="preview-nav-item preview-nav-active"><b>⌕</b> Find prospects</div><div className="preview-nav-item"><b>▤</b> Saved ICPs</div><div className="preview-nav-item"><b>↗</b> Outreach</div><div className="preview-sidebar-spacer" /><div className="preview-avatar">A</div></div>
              <div className="preview-main">
                <div className="preview-breadcrumb">New search <span>/</span> Ideal customer profile</div>
                <h3>Your next customers, clearly defined.</h3>
                <p className="preview-subtitle">Set the context before you search.</p>
                <div className="preview-profile">
                  <div className="preview-profile-heading"><span className="preview-profile-icon">✳</span><div><strong>Who are you looking for?</strong><small>Describe the company and the problem you solve.</small></div></div>
                  <div className="preview-input">Schools in Ethiopia looking to modernize student administration</div>
                  <div className="preview-tags"><span>Education</span><span>Ethiopia</span><span>School leadership</span></div>
                  <div className="preview-profile-footer"><span><i /> Profile ready to review</span><span className="preview-continue">Find prospects <Arrow /></span></div>
                </div>
                <div className="preview-footnote"><span className="preview-check">✓</span><span><strong>Research you can inspect</strong><small>Review why each person matches before taking action.</small></span></div>
              </div>
            </div>
          </div>
          <div className="preview-float preview-float-top"><span className="float-icon">◎</span><span><strong>Relevant by design</strong><small>Start with your ICP</small></span></div>
          <div className="preview-float preview-float-bottom"><span className="float-icon float-icon-green">✓</span><span><strong>Evidence alongside fit</strong><small>Understand each match</small></span></div>
        </div>
      </section>

      <section className="landing-workflow" id="how-it-works">
        <div className="landing-section-heading"><span className="landing-section-label">A clearer way to prospect</span><h2>From a good profile to a useful conversation.</h2><p>Keep research, decisions, and follow-up connected in one workspace.</p></div>
        <div className="landing-steps">
          <article className="landing-step"><span className="step-number">01</span><div className="step-icon step-icon-profile">✳</div><h3>Describe your customer</h3><p>Share what you sell, who benefits, and the roles or markets you want to reach.</p><span className="step-link">Build an ideal customer profile <Arrow /></span></article>
          <article className="landing-step"><span className="step-number">02</span><div className="step-icon step-icon-research">⌕</div><h3>Review researched matches</h3><p>See fit scores with the reasons, gaps, and source context that shaped each result.</p><span className="step-link">Understand each match <Arrow /></span></article>
          <article className="landing-step"><span className="step-number">03</span><div className="step-icon step-icon-followup">↗</div><h3>Keep the conversation moving</h3><p>Organize prospects, record outreach, track replies, and learn from what happens.</p><span className="step-link">Manage follow-up in one place <Arrow /></span></article>
        </div>
      </section>

      <section className="landing-proof" id="built-for-research">
        <div className="landing-proof-mark">“</div>
        <div><span className="landing-section-label">Built for thoughtful research</span><h2>Know what the research says.<br /><span>And where it is still uncertain.</span></h2><p>GetLeads keeps the reasoning visible, so you can decide which prospects deserve your attention and what to learn next.</p></div>
        <div className="proof-aside"><div className="proof-aside-row"><span className="proof-check">✓</span><span><strong>Clear fit rationale</strong><small>See the evidence behind a score</small></span></div><div className="proof-aside-row"><span className="proof-check proof-check-outline">?</span><span><strong>Honest about gaps</strong><small>Surface unknowns before outreach</small></span></div><div className="proof-aside-row"><span className="proof-check">↗</span><span><strong>Connected follow-up</strong><small>Keep replies with your research</small></span></div></div>
      </section>

      <section className="landing-bottom-cta"><div><span className="landing-section-label">Your next search starts here</span><h2>Find prospects with a reason to care.</h2><p>Start with your customer profile and build a more focused pipeline.</p></div><Link className="landing-button" to={primaryHref}>{primaryLabel}<Arrow /></Link></section>

      <footer className="landing-footer"><Brand /><span>Make every prospect worth understanding.</span><Link to="/login">Sign in</Link><small>© {new Date().getFullYear()} GetLeads</small></footer>
    </main>
  );
}
