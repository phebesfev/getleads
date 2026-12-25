# Bahir Dar University
# Bahir Dar Institute of Technology
# Faculty of Computing

# Requirement Analysis Document (RAD)
## for
## Industrial project on GetLeads: An AI-Assisted Sales Prospecting System

Submitted to the Faculty of Computing in partial fulfillment of the requirements for the degree of Bachelor of Science in Software Engineering

### Group members

| No. | Name | ID Number |
| --- | --- | --- |
| 1 | ________________________ | _________________ |
| 2 | ________________________ | _________________ |
| 3 | ________________________ | _________________ |
| 4 | ________________________ | _________________ |
| 5 | ________________________ | _________________ |
| 6 | ________________________ | _________________ |

**Advisor:** ____________________________________

**2026**

Bahir Dar University, Bahir Dar Institute of Technology

> Fill in the program, member names, ID numbers, advisor name, and signatures before submission. Page numbers in the lists below should be refreshed after the document is placed in the faculty Word template.

---

## Declaration

The project is our own and has not been presented for a degree in any other university, and all the sources of material used for the project have been duly acknowledged.

| Name | Signature |
| --- | --- |
| ______________________________ | ______________________________ |
| ______________________________ | ______________________________ |
| ______________________________ | ______________________________ |
| ______________________________ | ______________________________ |
| ______________________________ | ______________________________ |
| ______________________________ | ______________________________ |

**Faculty:** Computing

**Program:** Software Engineering

**Project title:** GetLeads: An AI-Assisted Sales Prospecting System

This is to certify that I have read this project and that, in my supervision, the students’ performance is fully adequate, in scope and quality, as a project for the degree of Bachelor of Science.

| Name of advisor | Signature |
| --- | --- |
| ______________________________ | ______________________________ |

**Examining committee members**

| Examiner | Signature | Date |
| --- | --- | --- |
| 1. Examiner 1 ___________________ | | |
| 2. Examiner 2 ___________________ | | |

It is approved that this project has been written in compliance with the formatting rules laid down by the faculty.

---

## Roles and Responsibilities of the Group Members

Put a tick (√) under each member who prepared the draft of that task. The group then reviews the draft together.

| Task | Student 1 | Student 2 | Student 3 | Student 4 | Student 5 | Student 6 |
| --- | --- | --- | --- | --- | --- | --- |
| Problem statement and objectives | | | | | | |
| Requirement gathering and feasibility | | | | | | |
| Functional requirements and business rules | | | | | | |
| Use case model and use case documentation | | | | | | |
| Activity, sequence, and state diagrams | | | | | | |
| Analysis class model and CRC cards | | | | | | |
| Non-functional and system requirements | | | | | | |
| User interface description | | | | | | |
| Document review and formatting | | | | | | |

---

## Acknowledgment

We thank our advisor, ______________________________, for guidance during this industrial project. We also thank the Faculty of Computing at Bahir Dar Institute of Technology for the project format and review process. The GetLeads system uses public vendor services from DeepSeek, OpenAI, and Apify; those services are acknowledged as external tools and are not claimed as our own.

---

## List of acronyms

| Acronym | Expansion |
| --- | --- |
| AI | Artificial Intelligence |
| API | Application Programming Interface |
| B2B | Business to Business |
| CRC | Class, Responsibility, and Collaborator |
| HTTP | Hypertext Transfer Protocol |
| ICP | Ideal Customer Profile |
| JSON | JavaScript Object Notation |
| LLM | Large Language Model |
| NFR | Non-Functional Requirement |
| RAD | Requirement Analysis Document |
| RDD | Requirement Design Document |
| REST | Representational State Transfer |
| SPA | Single Page Application |
| SQL | Structured Query Language |
| UI | User Interface |
| UML | Unified Modeling Language |
| URL | Uniform Resource Locator |

---

## List of Figures

| Figure | Title | Section |
| --- | --- | --- |
| 2.1 | GetLeads system use case diagram | 2.3.2.1 |
| 2.2 | Sales-run state chart | 2.3.5 |
| 2.3 | Contact state chart | 2.3.5 |
| 2.4 | ICP-job state chart | 2.3.5 |
| 2.5 | Activity diagram: build an ICP from a website | 2.3.6 |
| 2.6 | Activity diagram: search and score prospects | 2.3.6 |
| 2.7 | Sequence diagram: log in | 2.3.7 |
| 2.8 | Sequence diagram: run a prospect search | 2.3.7 |
| 2.9 | Analysis class model | 2.3.8 |

---

## List of Tables

| Table | Title | Section |
| --- | --- | --- |
| 2.1 | Functional requirements | 2.3.1 |
| 2.2 | Use case summary | 2.3.2.2 |
| 2.3 | Business rules | 2.3.3 |
| 2.4 | Non-functional requirements | 2.4 |
| 2.5 | Hardware requirements | 2.5.1 |
| 2.6 | Software requirements | 2.5.2 |
| 2.7 | CRC cards | 2.6 |
| 2.8 | Change cases | 2.6.2 |

---

## Table of Contents

1. Declaration
2. Roles and Responsibilities of the Group Members
3. Acknowledgment
4. List of acronyms
5. List of Figures
6. List of Tables
7. Abstract
8. Chapter One: Introduction
9. Chapter Two: System features
10. References
11. Appendices

---

## Abstract

GetLeads is a web system that helps a sales user find people who match an ideal customer profile. The user pastes a company website or describes the product. The system reads that site, drafts who should buy, and then searches the whole public internet for the company and for a named person. A file, a document, a website, a news page, or any other public page can supply that name. LinkedIn is one of those places, not the limit of the search. It does not open personal social-network profiles. Each person receives a fit score and a reason taken from text that was actually found. OpenAI writes the profile explanation, the fit reason, and the message in the language the user selects for the workspace. A person’s location may suggest that language, and the user can change it. Google Translate is limited to a second copy of a finished message. DeepSeek does the research and scoring. Apify collects public pages. Searches, profiles, contacts, and lessons are stored in SQLite, or in PostgreSQL when a database URL is configured. This document follows the faculty Requirement Analysis Document template (Annex I). The subsection numbering, beneficiary split, and use-case tables follow the same writing pattern as the faculty sample requirement analysis. The subject of this document is GetLeads only.

**Keywords:** sales prospecting, ideal customer profile, public web search, LinkedIn, fit score, workspace language, follow-up.

---

# Chapter One: Introduction

## 1.1 Background

Selling from one business to another is a daily job for small companies in Ethiopia: a software team, a design studio, a consultant, or a local service firm. The sale does not start with a shop counter. It starts when someone decides who should buy, finds a real person, and writes the first message. That decision is an ideal customer profile: the roles, the industries, the places, the pains, and the gaps of a likely buyer.

The work is still done by hand. The seller opens the company website and writes a few notes. The seller then guesses job titles and types them into Google or LinkedIn, one person at a time. Each profile is judged from memory. A message is often copied from the last one. The reply stays in a chat, and the follow-up depends on the seller remembering the date. The same person is easy to contact twice. A fact that the page never stated, such as an email or a company size, is easy to invent. A buyer who is named on a company website is missed when the only place the seller looks is LinkedIn.

GetLeads is the workspace for that job. The seller pastes the company website or describes the product. The system reads the site, drafts who should buy, and lets the seller correct that profile. It then looks across the public internet for a named person: company websites, news, literature, directories, and public documents such as exhibitor booklets, and also on LinkedIn. A published document is enough when it names the company and the contact. The person does not have to appear on LinkedIn first. It does not open a personal Facebook, Instagram, or TikTok page. Each person is scored from text that was actually found, with a reason beside the score. The seller chooses the workspace language. The person’s location may suggest the message language, and the seller can change it before anything is sent. Email goes out only after the seller approves it. LinkedIn and phone messages are copied and marked sent. When a reply arrives, the follow-up stops and the lesson is kept for the next message.

The business process being automated is outbound prospecting:

1. Decide what is sold and who should buy it.
2. Find the company and the person anywhere on the public internet, including LinkedIn.
3. Judge fit from the page, not from a guess.
4. Write and approve a message in the chosen language.
5. Record the reply and use that lesson on the next message.

GetLeads is this sales workspace. It is not a study of one named company’s founding year or staff size. Those facts can be added if the project is later tied to one organization.

## 1.2 Statement of the problem

Small businesses in Ethiopia that sell to other businesses still find buyers by hand. The seller may know the product, but the path from that product to a named person is slow, easy to repeat, and easy to fill with guesses. The gap between a growing need for new customers and this manual search creates the following problems.

1. **The target customer is vague.** The seller knows what is sold but does not write down the roles, industries, places, pains, and gaps of the buyer. The next search drifts away from the first one. Time is spent on people who were never the target.

2. **Search is slow and repeated.** The seller opens a website, then Google, then LinkedIn, one person at a time. There is no saved list that the next search can see. The same person is contacted twice, while a new buyer waits.

3. **Fit is guessed.** A job title is treated as proof that the company needs the product. When the page does not state company size, budget, email, or phone, those facts are filled in from memory. The message then claims something the seller cannot show.

4. **The first message is generic.** The seller copies an old paragraph. A past reply is left in a chat, so the next message repeats a line that already failed. A buyer who reads another language receives the seller’s language anyway, because nothing in the current work suggests or writes the buyer’s language.

5. **Follow-up is forgotten.** After the message is sent, the seller must remember who was contacted, who replied, and whose waiting time has passed. There is no single list. A warm reply goes cold, and a quiet person is never contacted again.

6. **The person is taken from one place.** Most names come from LinkedIn only. A buyer named on a company website, in a news article, or in a public document is missed. A public booklet can already list the company, the contact person, the job title, and a published email. One example is the CBI exhibitor document for Ethiopian fresh-fruit companies at Fruit Logistica 2026, which names firms such as Adam Horticulture PLC and a main contact for each firm. Opening a personal Facebook, Instagram, or TikTok page does not fix this. Those pages are private, and they are not the published business contact.

7. **An interrupted search leaves nothing.** If the seller stops halfway, or a page will not open, the notes are scattered. The whole search has to start again. The people already found are not kept as a list that can be continued.

These gaps waste selling time. They produce repeated messages, weak claims, and lost buyers.

## 1.3 Objectives

### 1.3.1 General Objective

To develop GetLeads, a web-based sales prospecting system that turns a product description or company website into a reviewed customer profile, finds and scores matching people from public sources, and supports outreach, follow-up, and learning from replies.

### 1.3.2 Specific Objectives

1. To let one authorized user sign in and open a sales workspace.
2. To draft an ideal customer profile from a website and let the user edit and save it.
3. To search the whole public internet for the matching company and for a named person, in files, documents, websites, news, and any other public page, including LinkedIn, and to score fit only from text those pages actually show.
4. To keep people who were already contacted, or already returned for the same profile, out of a new result list when the user asks for that.
5. To draft a LinkedIn, email, phone, or SMS message, and a later follow-up, using stored lessons.
6. To track each contact from draft through reply, booking, close, or do-not-contact.
7. To store searches, profiles, contacts, lessons, and settings so they remain after the browser is closed.
8. To let the user select a workspace language, to suggest a message language from the person’s location, and to write the profile, the fit reason, and the message in the selected language.
9. To keep Google Translate limited to a second copy of a finished message.

## 1.4 Methodology

### 1.4.1 Requirement gathering methods

Requirements were gathered by:

- **Document analysis** of the sales workflow the system supports: profile, search, score, contact, reply, and follow-up.
- **Observation of the running system**, including login, the workspace, saved profiles, search history, and the prospect workspace.
- **Literature review** of ideal-customer-profile selling and of using a language model only where a source supports the claim.

If the group interviewed a sales team or used a questionnaire, attach those instruments and the answers in the appendix. This analysis does not invent interview answers.

### 1.4.2 Analysis and design Methodology

The analysis and design method is **object-oriented**. The main things in the system are a user session, an ideal customer profile, a search run, a prospect, a contact, a knowledge entry, and settings. Use cases, state charts, activity diagrams, sequence diagrams, and a class model are used because those objects have clear responsibilities and life cycles. Structured data-flow diagrams were not chosen, because the work is a set of collaborating objects rather than one batch report.

Modeling notation is UML. Diagrams in this document are written in Mermaid so they can be redrawn in the faculty’s UML tool.

### 1.4.3 Implementation Methodology

The implementation of the system is carried out using modern software development and AI tools. The key technologies used include:

* Programming Language: Python
* Backend: Python
* Frontend Technologies: React, TypeScript, and Vite
* Database: SQLite
* Research and Scoring: DeepSeek
* Writing: OpenAI
* Public Search: Apify
* Development Environment: Visual Studio Code

These tools are selected due to their reliability, community support, and suitability for an AI-based sales prospecting system. The search first finds the company on the public internet, in a file, a document, a website, or the news. It then reads that page for a contact. LinkedIn is used when the page names no person. A person already named on a public page is kept even when LinkedIn has no profile.

## 1.5 Feasibility

Building GetLeads as a student project depends on three things: what it will cost, whether the team has the skills and tools to build it, and how much of the work can be finished within the academic schedule.

### 1.5.1 Economic feasibility

GetLeads can be built and shown on a small budget. The gain for the seller is time. Each contact stays with the link to the page where the name was found, so a search can be opened again instead of started from the beginning.

The development tools do not add a license cost. Python, React, TypeScript, Vite, and SQLite are free for the prototype. The main expenses are internet access and the online services the application calls.

The team already has the laptops needed to build and present the system. The demonstration can run on one of those laptops, so there is no need to buy new equipment or rent a server for the day.

Day-to-day use is where the money goes. Searching public pages, scoring a contact, and drafting an email need an internet connection, and those services can charge for each request. Once Apify returns a company page, GetLeads stores it. If the scoring method changes later, the same saved page is used to test the change, and that search is paid for only once.

### 1.5.2 Technical feasibility

The team can build GetLeads. The members already have experience with web applications and databases. The harder part is checking that the public page supports the score and the introduction the seller reviews.

A workspace can keep the company, the contact, the messages, and the replies together. The interface uses React and TypeScript, with Vite for development. Python connects to the external services, and SQLite stores the records.

The path can be tried with one contact. Apify opens a public page that names the person. DeepSeek scores the match from that text. OpenAI writes the introduction. The email is sent only after the seller approves it. The score and the draft are then compared with the source page.

### 1.5.3 Time feasibility

The work fits the academic schedule when the first milestone is clear and each feature is tested as it becomes ready.

The first milestone is a working search. A seller should be able to enter a product website, review a short list of possible buyers, and open the public page that names each contact.

Once GetLeads can find and score contacts, the next stage adds the email draft, approval before sending, and a record of the buyer’s reply. Before the deadline, the team will test one contact from the first search through the reply. The time that remains is used to fix the problems found and to finish the report.

## 1.6 Beneficiaries or significance of the project

For a small business in Ethiopia, finding a company that might buy the product is only the start. The seller still has to find the right person, decide what to say, and remember to follow up. GetLeads keeps the contact, the reason for writing, and the conversation in one place.

### 1.6.1 Salespeople in small Ethiopian businesses

A salesperson begins with the company’s own website. From that site, GetLeads looks for companies that may need the product and for a person at each company who is worth contacting. The seller sees a score, the reason for that score, and the public page the name came from. The seller chooses who to contact, and the message goes out only after the seller approves it.

### 1.6.2 Freelancers and small agencies

Freelancers and small agencies usually handle their own sales between other jobs. A freelance web designer, for example, can look for a possible client, find someone to write to, and draft a short introduction in the language they choose. When the client replies, the designer continues from that reply instead of starting the conversation again.

### 1.6.3 Sales team leads

A sales lead can see who has already been contacted and which replies are still waiting. If a buyer asks for more detail about a product, the lead can open that conversation and make sure it gets an answer. Because the list is shared, the team is less likely to send the same buyer a second introduction.

### 1.6.4 Prospective buyers

A buyer is better served when the message fits their role and gives a clear reason for writing. GetLeads uses an email address or a phone number only when the same public page that names the person also shows that detail. That makes it less likely that a message reaches the wrong person.

### 1.6.5 Student developers

For us as student developers, the project is a chance to turn a real sales problem into a working application. We learn how search results, contact records, and messages fit together. For every suggested contact we also ask a simple question: does the public page explain why a seller should write to this person?

## 1.7 Limitations of the project

A seller pastes a product website and gets back a short list of companies and people. That list is only as good as the pages those companies have published, how old the pages are, and whether they match the product the seller is trying to sell.

* **Incomplete or outdated information.** Some companies publish little about their products or their staff. A trade brochure may name a purchasing manager who has since moved to another company. The seller can check the original source, but an older listing may still need someone to confirm it.
* **Limited contact details.** A public page may name the right person and list only the company’s reception number. GetLeads uses a direct email address or phone number only when the source lists it for that person. The seller may still need to call the company and ask to speak with the buyer.
* **Uncertainty in lead scores.** A score shows how closely a contact matches the seller’s target customer. A fruit importer may score highly because it handles the seller’s product, even when it already has a supplier. The seller still needs to read the reason behind the score and decide whether to reach out.
* **Dependence on online services.** GetLeads uses Apify for searches, DeepSeek for scoring, and OpenAI for drafting messages. An internet interruption, or a limit on how much a service can be used, can delay that part of the work.
* **Limited testing within the academic schedule.** We plan to test the full process, from entering a product website to tracking a reply. The time we have limits how many industries and businesses we can include, so the prototype’s results may not represent every type of seller.

## 1.8 Scope of the project

GetLeads is for small Ethiopian businesses, freelancers, and agencies that want to find other businesses that may need what they sell. A seller starts with a product website and a short description of the buyer they hope to reach. From there they can find a contact, see why that person looks like a match, and keep the conversation in one place.

### 1.8.1 In-scope functionalities

* **Describing the ideal buyer.** The seller enters a website and describes the kind of customer they want. An Ethiopian fruit exporter, for example, might want importers that buy fresh fruit in a particular country.
* **Finding a company and a person to contact.** GetLeads looks through public websites, directories, documents, and news articles. When those pages name a company and do not name a person, it checks the public LinkedIn information for someone at that company.
* **Choosing who to contact.** Each suggested person comes with a score, a short explanation, and a link to the page that names them. The seller can read the explanation, open the source, and decide whether to save the person.
* **Writing the first message.** GetLeads uses the seller’s product and the contact’s role to draft an introduction in the language the seller chooses. The seller can edit the draft and approve it before it is sent.
* **Keeping up with replies.** Each reply stays next to the earlier messages. When a buyer asks a question, the seller can see what was already said and continue from there.

### 1.8.2 Out-of-scope functionalities

* **Guessing contact details.** If a public page names a buyer and gives only the company’s reception number, the buyer’s direct number stays blank. The same rule applies to an email address.
* **Sending a message before the seller approves it.** The seller decides whether each introduction or follow-up goes out.
* **Completing the sale.** GetLeads stops at outreach and follow-up. Price, contracts, and payment stay between the seller and the buyer, outside the system.

## 1.9 Organization of the project

This document is arranged in two chapters. Each one looks at a different part of the work.

* **Chapter One** introduces the project. It covers the background, the problem, the objectives, the method, the feasibility study, who benefits, the limits, and the scope.
* **Chapter Two** describes the system. It looks at how sellers find buyers today, what GetLeads is meant to do, and the requirements in detail. It also includes the functional and non-functional requirements, the use cases, and the UML diagrams.

The design, the building of the system, and the testing are written in the Requirement Design Document.

---

# Chapter Two: System features

## 2.1 The Existing System

The existing system is the way a seller looks for buyers by hand. The search, the contact list, and the conversations sit in different places. The seller gathers information from public pages, chooses possible buyers, writes the messages, and tries to remember who replied. A website, a spreadsheet, and email can each help, but the seller is the one who has to keep every record current.

Research on Ethiopian micro and small enterprises points to limited market information and weak links with other businesses as obstacles to finding new customers [4]. A study of small and medium-sized manufacturers in Addis Ababa also found that firms had trouble spotting overseas opportunities and reaching possible buyers [6].

### 2.1.1 Current workflow description

1. **Identify the target customer.** The seller decides what kind of business is likely to need the product or service. That means thinking about the industry, the place, what the business needs, and which role to contact.
2. **Search for possible customers.** The seller opens company sites, looks through a directory or a trade booklet, and checks the news for businesses that seem to fit. Doing this search by hand is a familiar way to find business customers [5].
3. **Identify a contact person.** After a company is found, the seller looks in public sources for a person whose job relates to the offer. The seller writes down the name, the role, and any contact details the page shows.
4. **Prepare and order the short list.** Promising contacts go into a spreadsheet or a notebook. The seller then decides who to approach first, using the notes they have and their own sense of how well each business fits.
5. **Prepare the introduction.** The seller writes a message that explains the offer and why it might matter to that person. The seller chooses the language, reads the wording again, and contacts the person through a channel they actually have.
6. **Track replies and follow up.** The seller looks back at earlier messages, notes any reply, and decides whether to answer a question or send a reminder. When the conversation and the contact list live apart, both have to be updated.

### 2.1.2 Drawbacks of the existing system

* **The target is hard to pin down.** With little market information, it is harder to decide which businesses are worth the research. A wide target can send the seller to companies that have little need for the product [4].
* **The same research is done again.** Checking several public sources takes time. If the seller writes down a contact and does not save the page it came from, the search has to be repeated. Work on prospecting methods also treats old or poorly aimed information as a cause of wasted effort [5].
* **The reason for the priority is easy to lose.** A job title can look related to the offer while saying little about who actually buys. Older ways of judging a lead lean on the seller’s own knowledge and experience [2]. If the saved note is only a name and a phone number, it is hard later to remember why that person was put first.
* **The message can miss the buyer’s situation or language.** Using an old introduction again can leave out why the offer fits this particular buyer. Language can get in the way as well. Ethiopian studies have described this among business development service providers working with small enterprises [3] and among manufacturers looking for overseas customers [6].
* **Replies get missed, and some follow-ups are unnecessary.** When the contact list falls behind the email, a seller can miss a reply or send a reminder after the buyer has already answered. Research on sales follow-up found that the way a firm tracks leads affects how much attention the sales people give them [7].

## 2.2 Proposed System

GetLeads is a web workspace for small Ethiopian businesses, freelancers, and agencies that sell to other businesses. The seller enters a company website or a short description of what they sell. GetLeads drafts a picture of the ideal customer, and the seller can read it and change it before the search starts.

The search looks through public websites, directories, documents, and news articles for companies and for a named person. When those pages name a company and do not name a person, GetLeads checks the public LinkedIn information for someone at that company. Each person on the list has a score, a reason for the match, and a link to the page that supports it. The seller can read that evidence and leave out people they have already contacted, or people who already appeared in an earlier search for the same profile.

GetLeads also drafts the first message and later follow-ups in the language the seller chooses. An email goes out only after the seller approves it. When a buyer replies, scheduled follow-ups for that person stop, and the reply sits next to the earlier messages. The seller can answer, change the contact’s status, and come back to a record of what was already said.

### 2.2.1 Key features of the proposed system

- **Website to buyer profile.** The seller’s site is read. The draft profile can be edited and saved. A missing fact stays empty.
- **Whole-internet search.** The search is not limited to LinkedIn. Any public page can supply the company or the person: a file, a document, a website, a news article, literature, a directory, or LinkedIn. A personal social profile is not opened.
- **Fit score with a reason.** The score is the sum of role, use case, industry, place, and evidence quality.
- **Language.** The user selects the workspace language. The person’s location may suggest the message language. OpenAI writes in the language the user keeps. Google Translate may show a second copy of the finished message only.
- **Approved sending and follow-up.** Email is sent only when the user presses send. LinkedIn and phone are copied and marked sent. The follow-up waits the number of days in settings and stops when an email reply arrives.

### 2.2.2 The new workflow

1. The user pastes a website or types the product and target customer, and selects the workspace language.
2. The system reads the page, infers buyers, and drafts a profile. The user reviews it.
3. The search looks through the public internet for the company and for a named person. A file, a document, a website, the news, or LinkedIn can each supply that name. Personal social profiles are skipped.
4. Duplicates and people already contacted are removed. Each remaining person is scored. If a score cannot be read, the person stays on the list.
5. The user opens a person, reviews the draft, sends the email or copies the other channel, and records the reply.

## 2.3 Requirement Analysis

### 2.3.1 Functional requirement

**Table 2.1. Functional requirements**

| ID | Requirement | Priority |
| --- | --- | --- |
| FREQ-1 | The system shall show a public landing page and a login page. | High |
| FREQ-2 | The system shall accept only the configured email and password, and shall reject any other pair. | High |
| FREQ-3 | The workspace screens shall open only after a successful login stored in the browser. The API itself does not check that token on later calls. | High |
| FREQ-4 | The system shall show search counts, in-progress work, people found, and recent searches on the workspace home. | Medium |
| FREQ-5 | The system shall accept a website URL and a search language of English, Amharic, or both. | High |
| FREQ-6 | The system shall read the website, extract the offer, infer buyers, research the public web, and draft an ideal customer profile. | High |
| FREQ-7 | The system shall show the profile job step while the job runs, and shall allow the user to cancel it. | Medium |
| FREQ-8 | The system shall not fill company size, revenue, email, or phone unless the source states them. | High |
| FREQ-9 | The user shall be able to edit, save, update, and delete an ideal customer profile. | High |
| FREQ-10 | The user shall be able to start a search from a profile. A search requires a company name and a product description. | High |
| FREQ-11 | The system shall show the current search step until the run completes or fails. | High |
| FREQ-12 | The system shall search LinkedIn people from the profile and shall accept optional pasted LinkedIn profile URLs. | High |
| FREQ-13 | The system shall remove duplicate profiles. | High |
| FREQ-14 | The system shall skip a person who is already saved as a contact or who already appeared in an earlier search. Other people at the same company may still be returned. | High |
| FREQ-15 | The system shall score each person with a reason, evidence, gaps, and a breakdown that sums to the fit score. | High |
| FREQ-16 | If the score reply cannot be read, the system shall still keep the person and say that the score is unavailable. | High |
| FREQ-17 | The system shall add a contact playbook: readiness, channel, missing information, next steps, and an opener. | Medium |
| FREQ-18 | The user shall be able to list, open, and delete searches, and shall be able to start a “find more” search that asks for 1 to 100 new people. | Medium |
| FREQ-19 | The user shall be able to draft a LinkedIn, email, phone, or SMS message from a prospect and stored lessons. | High |
| FREQ-20 | The user shall be able to save and update a tracked contact, including status, channel, and notes. | High |
| FREQ-21 | The system shall mark a contact follow-up due after the number of days in settings. | Medium |
| FREQ-22 | The user shall be able to paste a reply and an outcome so the system stores a knowledge entry. | High |
| FREQ-23 | The user shall be able to draft a follow-up from the contact history and stored lessons. | Medium |
| FREQ-24 | The user shall be able to read and change the follow-up day setting. | Low |
| FREQ-25 | The system shall expose a health check that reports whether DeepSeek, OpenAI, and Apify are configured. | Medium |
| FREQ-26 | After the seller’s website is read, the system shall search the whole public internet for the matching company and for a named person. A file, a document, a website, a news page, or any other public page may supply that name. LinkedIn is included and is not the only source. | High |
| FREQ-27 | The system shall not open a personal social-network profile or any page that requires a login. | High |
| FREQ-28 | An email or phone shall be stored only when the public page or profile shows it. | High |
| FREQ-29 | The user shall be able to select the workspace language. Menus, explanations, fit reasons, and drafts shall be written in that language. | High |
| FREQ-30 | The system shall suggest a message language from the person’s location. The user shall be able to change that suggestion before sending. | Medium |
| FREQ-31 | Google Translate shall be used only to show a second copy of a finished message. It shall not search, score, or translate the workspace. | Medium |

### 2.3.2 System Use case

#### 2.3.2.1 Use case Diagram

**Figure 2.1. GetLeads system use case diagram**

```mermaid
flowchart LR
  User((Sales user))
  DS((DeepSeek))
  OA((OpenAI))
  AP((Apify))

  User --- UC1[Log in]
  User --- UC2[Build ICP from website]
  User --- UC3[Manage saved ICP]
  User --- UC4[Search prospects]
  User --- UC5[Review results]
  User --- UC6[Draft outreach]
  User --- UC7[Track contact]
  User --- UC8[Learn from reply]
  User --- UC9[Draft follow-up]
  User --- UC10[Change settings]

  UC2 -. include .-> UC11[Read public page]
  UC4 -. include .-> UC12[Score fit from evidence]
  UC6 -. include .-> UC13[Use knowledge lessons]
  UC8 -. include .-> UC13
  UC4 -. extend .-> UC14[Skip a weak extra search]
  UC2 --- AP
  UC2 --- DS
  UC4 --- AP
  UC4 --- DS
  UC6 --- OA
  UC8 --- OA
  UC9 --- OA
```

The sales user is the only human actor. DeepSeek, OpenAI, and Apify are external systems. `Read public page` is included by profile building. `Use knowledge lessons` is included by drafting and by learning. A wider second search extends the main search only when the first scores are weak, and a failure there does not cancel the people already scored.

#### 2.3.2.2 Use Case documentation

**Table 2.2. Use case summary**

| ID | Name | Actor | Priority |
| --- | --- | --- | --- |
| UC-01 | Log in | Sales user | High |
| UC-02 | Build ICP from website | Sales user, DeepSeek, Apify | High |
| UC-03 | Manage saved ICP | Sales user | High |
| UC-04 | Search prospects | Sales user, DeepSeek, Apify | High |
| UC-05 | Review results | Sales user | High |
| UC-06 | Draft outreach | Sales user, OpenAI | High |
| UC-07 | Track contact | Sales user | High |
| UC-08 | Learn from reply | Sales user, OpenAI | High |
| UC-09 | Draft follow-up | Sales user, OpenAI | Medium |
| UC-10 | Change settings | Sales user | Low |

**UC-01 Log in**

| Field | Description |
| --- | --- |
| Use case ID | UC-01 |
| Use case name | Log in |
| Primary actor | Sales user |
| Description | The user enters the workspace with the configured email and password. |
| Pre-condition | The server is running and the login values are configured. |
| Post-condition | A session is stored and the user is on the workspace, or an error is shown. |
| Priority | High |
| Basic course of action | 1. The user opens Login (UI-02). 2. The user enters email and password and submits. 3. The system compares them with the configured values. 4. On a match it stores the session and opens the workspace (UI-03). |
| Alternate course | The values do not match. The system stays on Login and shows that the email or password is invalid. |

**UC-02 Build ICP from website**

| Field | Description |
| --- | --- |
| Use case ID | UC-02 |
| Use case name | Build ICP from website |
| Primary actor | Sales user. DeepSeek and Apify assist. |
| Description | A website is turned into a draft customer profile. |
| Pre-condition | The user is signed in. Apify and DeepSeek are configured. |
| Post-condition | A draft profile is ready for review, or the job has failed or been cancelled. |
| Priority | High |
| Basic course of action | 1. On Find prospects (UI-04) the user enters a URL and starts the job. 2. The system checks the URL and opens the site. 3. It extracts the offer, infers buyers, and drafts the profile. 4. The user reviews the draft. Rules BR-01 and BR-02 apply. |
| Alternate course | A. The page has too little text. The job fails. B. The user cancels. The job stays cancelled. |

**UC-04 Search prospects**

| Field | Description |
| --- | --- |
| Use case ID | UC-04 |
| Use case name | Search prospects |
| Primary actor | Sales user. DeepSeek and Apify assist. |
| Description | The system finds and scores people for one profile. |
| Pre-condition | The user is signed in. The profile has a company name and a product description. |
| Post-condition | The run is completed with a prospect list, or it fails without deleting people already scored. |
| Priority | High |
| Basic course of action | 1. The user starts the search from UI-04. 2. The system searches the whole public internet for the company and for a named person, in files, documents, websites, news, and other public pages. 3. LinkedIn is searched as one more public source, including for a person the other pages do not name. 4. It skips personal social profiles, duplicates, and people already contacted. 5. It scores the remaining people. Rules BR-03, BR-13, and BR-14 apply. |
| Alternate course | A. A score cannot be read. That person stays on the list. B. A wider pass fails. The current people are kept. C. The user chooses Find more. A new run skips people already returned. |

**UC-06 Draft outreach**

| Field | Description |
| --- | --- |
| Use case ID | UC-06 |
| Use case name | Draft outreach |
| Primary actor | Sales user. OpenAI writes the draft. |
| Description | The system writes a message for one person and one channel. |
| Pre-condition | The user is signed in and has a prospect or contact to write to. |
| Post-condition | A draft is shown. Email is sent only after the user approves it. |
| Priority | High |
| Basic course of action | 1. In the prospect workspace (UI-08) the user chooses LinkedIn, email, phone, or SMS. 2. The system suggests a language from the person’s location. 3. OpenAI writes the draft in the language the user keeps. 4. The user edits it. 5. The user sends the email, or copies the LinkedIn or phone text and marks it sent. Rules BR-15 apply. |
| Alternate course | A. The model call fails. No message is pretended. B. The user asks for a second copy. Google Translate shows that copy only. Rule BR-16 applies. |

**UC-03, UC-05, UC-07, UC-08, UC-09, and UC-10**

| ID | Name | Actor | Basic course | Alternate course |
| --- | --- | --- | --- | --- |
| UC-03 | Manage saved ICP | Sales user | The user saves, edits, or deletes a profile. A company name and a product description are required. | Delete removes that record after confirmation. |
| UC-05 | Review results | Sales user | The user opens Search history (UI-07) and selects a run. | Delete removes the run from storage. |
| UC-07 | Track contact | Sales user | The user saves the person, channel, and status. A passed follow-up date becomes follow-up due. | Do-not-contact is stored, and that person is skipped later. |
| UC-08 | Learn from reply | Sales user and OpenAI | The user records the reply and an allowed outcome. The system stores a lesson. | Missing text is rejected. |
| UC-09 | Draft follow-up | Sales user and OpenAI | The user asks for a follow-up. The system uses the earlier message, any reply, and stored lessons. | A reply already received stops the email sequence. |
| UC-10 | Change settings | Sales user | The user opens Settings (UI-09) and saves the follow-up days and the workspace language. | A day count outside 1 to 60 is rejected. |

### 2.3.3 Business Rule Documentation

**Table 2.3. Business rules**

| ID | Name | Description | Reference |
| --- | --- | --- | --- |
| BR-01 | Evidence only | The model may state only facts supported by the supplied page or profile. Missing facts stay empty or are listed as gaps. | FREQ-8, UC-02, UC-04 |
| BR-02 | No assumed headcount | Bands such as 11–50 are forbidden unless the page states that size or the user already entered it. | FREQ-8 |
| BR-03 | Do not return a person twice | Every saved contact, and every person already stored on an earlier search, is removed from a new result list. Another person at that same company can still be returned. | FREQ-14, UC-07 |
| BR-04 | Find more skips earlier people | “Find more” starts a new search for the same profile and again skips people already returned for that profile. | FREQ-18, UC-04 |
| BR-05 | Fit score is the sum of its parts | The score is the sum of role, use case, industry, geography, and evidence quality, each inside its maximum. | FREQ-15 |
| BR-06 | Weak fit does not erase the list | A wider pass runs only when the best fits are below the threshold. If that pass fails, the current list is kept. | FREQ-16, UC-04 |
| BR-07 | One configured login | Access requires the configured email and password. A random token is returned only after that match. | FREQ-2 |
| BR-08 | Minimum profile | A saved profile and a search both require a company name and a product description of useful length. | FREQ-10 |
| BR-09 | Result size | The user may request 1 to 100 profiles. The search does not promise more than that after filtering. | UC-04 |
| BR-10 | Follow-up day | Follow-up days must be from 1 to 60. The default is 5. Opening the contact list changes contacted to awaiting reply, and changes that status to follow-up due when the follow-up time has passed. | FREQ-21 |
| BR-11 | Reply outcomes | A lesson must use one of the allowed outcomes: interested, objection, not now, wrong person, booked, no reply, or other. | UC-08 |
| BR-12 | Cancel stays cancelled | A cancelled profile job is not marked complete by a late progress update. | FREQ-7 |
| BR-13 | Public contact only | A person may be added from any public internet source that names them, including a website, a news item, literature, a directory, a public document such as an exhibitor booklet, or LinkedIn. A personal social profile is not opened. | FREQ-26, FREQ-27 |
| BR-14 | Published contact details | Email and phone stay empty unless the source page shows them. | FREQ-28 |
| BR-15 | Language is chosen, then written | The workspace language is the user’s choice. A location may suggest the message language. OpenAI writes in the language the user keeps. | FREQ-29, FREQ-30 |
| BR-16 | Translate the finished message only | Google Translate may show a second copy of a finished message. It does not search or score. | FREQ-31 |

**Revision note.** BR-06 was tightened after a live search failed while scoring a second pass and saved zero people. The rule is now that a bad score reply cannot wipe people already found.

### 2.3.4 User Interface prototype

| ID | Screen | What the user sees |
| --- | --- | --- |
| UI-01 | Landing | Product name, a short explanation, and a way to open login |
| UI-02 | Login | Email, password, submit, and an error line |
| UI-03 | Workspace | Welcome line, counts for searches, completed, in progress, and people found, plus recent searches |
| UI-04 | Find prospects | Website URL, language, profile fields, job progress, and the action that starts a search |
| UI-05 | Saved ICPs | List of saved profiles, open, edit, and delete |
| UI-06 | Results | One run: status, step text, the scored people, View ICP, Find more, and Delete |
| UI-07 | Search history | All runs, with status and a link to each result |
| UI-08 | Prospect workspace | The person, channel choice, draft, contact status, reply form, and follow-up |
| UI-09 | Settings | Follow-up days and save |

UC-01 uses UI-02 and UI-03. UC-02 and UC-04 use UI-04. UC-05 uses UI-06 and UI-07. UC-06 through UC-09 use UI-08. UC-10 uses UI-09.

### 2.3.5 State chart diagram

**Figure 2.2. Sales-run state chart**

```mermaid
stateDiagram-v2
  [*] --> pending
  pending --> running: search starts
  running --> completed: people scored and saved
  running --> failed: an early step throws and no list can be kept
  completed --> [*]
  failed --> [*]
```

**Figure 2.3. Contact state chart**

```mermaid
stateDiagram-v2
  [*] --> drafted
  drafted --> contacted
  contacted --> awaiting_reply: contact list is opened
  awaiting_reply --> follow_up_due: follow-up time passed
  awaiting_reply --> replied
  follow_up_due --> replied
  replied --> interested
  interested --> booked
  booked --> closed
  drafted --> do_not_contact
  contacted --> do_not_contact
  replied --> do_not_contact
```

**Figure 2.4. ICP-job state chart**

```mermaid
stateDiagram-v2
  [*] --> running
  running --> running: next step
  running --> completed: draft ready
  running --> failed: read or model error
  running --> cancelled: user cancels
  completed --> [*]
  failed --> [*]
  cancelled --> [*]
```

The running profile job moves through these steps: validate, fetch, extract, buyers, research, draft, and ready.

### 2.3.6 Activity Diagram

**Figure 2.5. Activity diagram for UC-02, build an ICP from a website**

```mermaid
flowchart TD
  A[Enter website and language] --> B{URL valid?}
  B -- no --> Z[Show error]
  B -- yes --> C[Open the site in a browser fetch]
  C --> D{Enough text?}
  D -- no --> Y[Fail the job]
  D -- yes --> E[Extract what is sold]
  E --> F[Infer who buys]
  F --> G[Run web queries together]
  G --> H[Draft the profile]
  H --> I[User reviews and may save]
```

**Figure 2.6. Activity diagram for UC-04, search prospects**

```mermaid
flowchart TD
  A[Start search] --> B{Profile already has gaps?}
  B -- yes --> D[Plan LinkedIn filters]
  B -- no --> C[Research the web, then plan]
  C --> D
  D --> E[Search LinkedIn and optional URLs]
  E --> F[Drop duplicates and excluded people]
  F --> G[Check companies together]
  G --> H[Score in groups of four]
  H --> I{Group reply unreadable?}
  I -- yes --> J[Retry once, else keep the person unscored]
  I -- no --> K[Keep the score]
  J --> L{Fits weak and a wider pass is allowed?}
  K --> L
  L -- yes --> M[One wider LinkedIn search]
  M --> N{Wider pass failed?}
  N -- yes --> O[Keep the current people]
  N -- no --> H
  L -- no --> O
  O --> P[Build contact playbooks and finish]
```

### 2.3.7 Sequence diagram

**Figure 2.7. Sequence diagram for UC-01, log in**

```mermaid
sequenceDiagram
  actor User
  participant Login as Login page
  participant API as GetLeads API
  User->>Login: email and password
  Login->>API: POST /api/auth/login
  alt match
    API-->>Login: name, email, token
    Login-->>User: open workspace
  else no match
    API-->>Login: 401 invalid email or password
    Login-->>User: show error
  end
```

**Figure 2.8. Sequence diagram for UC-04, search prospects**

```mermaid
sequenceDiagram
  actor User
  participant UI as Find and Results
  participant API as GetLeads API
  participant DS as DeepSeek
  participant AP as Apify
  User->>UI: start search
  UI->>API: POST /api/sales/runs
  API-->>UI: run id, status pending
  loop until complete or failed
    UI->>API: GET /api/sales/runs/{id}
    API-->>UI: step text
  end
  API->>DS: plan search filters
  par public lookups
    API->>AP: LinkedIn people search
    API->>AP: company evidence queries
  end
  AP-->>API: profiles and snippets
  API->>DS: score each small group
  DS-->>API: scores or unreadable text
  API-->>UI: completed run with prospects
```

### 2.3.8 Analysis Class Model

**Figure 2.9. Analysis class model**

```mermaid
classDiagram
  class UserSession {
    email
    name
    token
  }
  class IdealCustomerProfile {
    companyName
    productDescription
    roles
    industries
    geographies
    pains
    gaps
    language
  }
  class SavedIcp {
    id
    name
    websiteUrl
    summary
  }
  class IcpJob {
    id
    status
    step
    result
  }
  class SalesRun {
    id
    name
    status
    progress
  }
  class Prospect {
    name
    title
    company
    fitScore
    fitReason
    evidence
    gaps
  }
  class Contact {
    id
    status
    channel
    nextFollowUp
  }
  class KnowledgeEntry {
    observation
    outcome
    channel
  }
  class AppSettings {
    followUpDays
  }
  UserSession --> SalesRun
  SavedIcp o-- IdealCustomerProfile
  IcpJob --> IdealCustomerProfile
  SalesRun o-- IdealCustomerProfile
  SalesRun o-- Prospect
  Prospect --> Contact
  Contact --> KnowledgeEntry
  AppSettings --> Contact
```

Multiplicity: one saved profile contains one customer profile. One run contains one profile and zero or many prospects. A prospect may become one tracked contact. A contact may produce many knowledge entries. Settings are one row used by every contact’s follow-up date.

### 2.3.9 Logic model

**Score a group of profiles**

```text
function scoreProspects(icp, profiles):
    if profiles is empty:
        return empty list
    split profiles into groups of 4
    for each group, in parallel up to 3 groups:
        try:
            reply = ask DeepSeek for a JSON array of scores
            scores = parse JSON, repairing a cut-off array if needed
            match each score to the same profile index
            if some profiles were missing from the array:
                mark those profiles unscored
        catch a parse or network error:
            try the group one more time
            if it fails again:
                return each profile with an empty score and a manual-review reason
    sort by fit score, highest first
    return the list
```

**Decide whether a wider search is allowed**

```text
function needsStrongerLeads(prospects, wanted, threshold):
    if no prospects:
        return true
    best = highest fit score
    strong = count of prospects at or above threshold
    return best < threshold or strong is too small for the wanted count
```

**Refresh follow-up**

```text
function refreshContact(contact, today):
    if status is contacted, awaiting_reply, or follow_up_due:
        if followUpAt is set and followUpAt is before or equal to today
           and status is not already follow_up_due:
            status = follow_up_due
        else if status is contacted:
            status = awaiting_reply
    return contact
```

## 2.4 Non-functional requirements

GetLeads can find a person and still be awkward to use if the list is slow, a saved contact is gone the next day, or an email leaves before the seller has read it. This section sets those limits. What follows covers speed, saved records, sign-in, clear screens, and a contact list that gets longer.

### 2.4.1 Performance requirements

* **Opening a saved list.** In a local test, a short list of 50 saved contacts should show its first page within 30 seconds. That time is for records we already have. A new search is a separate job and can take longer.
* **While a search is running.** When GetLeads is reading public pages or working out a score, the screen should say that the work is still going. The seller should still be able to open people and conversations that were saved earlier. A full search can take several minutes, because the pages and the outside services are slow.

### 2.4.2 Reliability and availability

* **Saved records.** Once GetLeads says a record is saved, the seller should find it again after signing out or after the application is restarted. A message and a reply stay with the person they belong to, even when several people work at the same company.
* **When a service stops.** If the search, the score, or the writing cannot be reached, GetLeads should say which task failed. The seller can still read what is already saved and try that task again when the service is back.
* **An email goes out once.** If the connection drops after the seller approves an email, pressing send again should not deliver that same email a second time.

### 2.4.3 Security requirements

* **Signing in.** GetLeads should ask the seller to sign in before the workspace opens. The contacts, messages, and searches belong to that workspace.
* **Keys stay on the server.** The email, search, and AI keys stay on the server. They should not show up in the browser or in the logs.
* **Approval has to match the message.** The seller approves one person and one message. If the address or the words change before sending, GetLeads should ask for approval again.

### 2.4.4 Usability requirements

* **The reason sits with the contact.** From the same record, the seller should see the score, read why it was given, and open the page the name came from.
* **The language should stay the same.** Menus, the customer profile, and the score explanation should use the language the seller picked. The language of the buyer’s message should be visible before the seller approves it.
* **Status and errors should be easy to tell apart.** A draft, a sent email, and a buyer’s reply should not look the same. If something fails, the note should say what happened and what the seller can do next.

### 2.4.5 Maintainability and scalability

* **The main jobs can be changed one at a time.** Search, scoring, writing a message, and sending email should be separate enough that one of them can be updated and tested without reworking the others.
* **Long lists come in pages.** GetLeads should bring back only the contacts needed for the page on the screen, rather than the whole saved list at once.

## 2.5 System Requirement

### 2.5.1 Hardware requirements

**Table 2.5. Hardware requirements**

| Device | Minimum for a local demo |
| --- | --- |
| Processor | Dual-core 64-bit CPU |
| Memory | 4 GB RAM |
| Disk | 2 GB free for the application, database, and built interface |
| Network | Internet access to DeepSeek, OpenAI, and Apify during a real search |
| Display | 1280 × 720 or wider for the workspace layout |

A hosted deployment uses the platform’s machine for the API and a separate database service if PostgreSQL is chosen.

### 2.5.2 Software requirements

**Table 2.6. Software requirements**

| Software | Role |
| --- | --- |
| Windows, Linux, or macOS | Operating system for the server |
| Python 3.11 or newer | API process. The standard library is enough for the running server |
| A current Chrome, Edge, or Firefox | User’s browser |
| Node.js 18 or newer | Only needed to rebuild the React interface |
| SQLite | Local database, included with Python |
| PostgreSQL 14 or newer | Optional hosted database |
| DeepSeek API account | Research, profile drafting, and scoring |
| OpenAI API account | Outreach, follow-up, and lessons |
| Apify account | Website fetch, web research, and LinkedIn actors |

## 2.6 Key abstraction with CRC analysis

**Table 2.7. CRC cards**

| Class | Responsibility | Collaborators |
| --- | --- | --- |
| UserSession | Remember who is signed in | Login API |
| IdealCustomerProfile | Hold the offer and the target customer | SavedIcp, SalesRun, IcpJob |
| IcpJob | Track website-to-profile progress and cancellation | Apify, DeepSeek, IdealCustomerProfile |
| SalesRun | Track one search from queued to complete or failed | IdealCustomerProfile, Prospect |
| Prospect | Hold one person, the score, the evidence, and the gaps | SalesRun, Contact |
| Contact | Hold status, channel, and follow-up | Prospect, AppSettings, KnowledgeEntry |
| KnowledgeEntry | Hold one lesson from a reply | Contact, outreach draft |
| AppSettings | Hold the follow-up day count | Contact |
| Store | Save and load the records | All persistent classes |

### 2.6.1 Conceptual modeling: Class diagram

Figure 2.9 is the conceptual class diagram. It is the source for the design class model in the Requirement Design Document. Attributes there gain types, and the store tables gain keys.

### 2.6.2 Identifying change cases

**Table 2.8. Change cases**

| ID | Possible change | Likelihood | Impact |
| --- | --- | --- | --- |
| CH-1 | Many users, each with a private workspace | High | Login, every table, and every query need an owner id |
| CH-2 | Read websites, news, literature, and public documents for a named contact, not only LinkedIn | High | Search adds those public sources. Personal social pages stay excluded |
| CH-6 | Switch the whole workspace into the selected language | High | Screen text is stored per language. OpenAI writes new explanations in that language |
| CH-3 | Replace DeepSeek or OpenAI with another model | Medium | The chat caller changes. Prompts and JSON repair stay |
| CH-4 | Add a team approval step before a message is used | Low | New state on the draft and a second actor |
| CH-5 | Offline demo with no paid APIs | Medium | Search would return a clear “not configured” result instead of live people |

### 2.6.3 User Interface Prototyping

The working interface is the prototype. It is a React workspace with a left navigation column and a main panel. The navigation items are Overview, Find prospects, Saved ICPs, Prospect workspace, Search history, and Settings. Long jobs stay on the same page and replace the step sentence as the server updates the job. Empty history shows a short empty state and a link to the first search. Login errors stay on the form. This prototype was used to check the requirements in Table 2.1 against the screens UI-01 to UI-09.

---

## References

[2] Wu, M., Andreev, P., & Benyoucef, M. (2024). The state of lead scoring models and their impact on sales performance. *Information Technology and Management, 25*(1), 69–98. https://doi.org/10.1007/s10799-023-00388-w

[4] Teka, B. M. (2022). Determinants of the sustainability and growth of micro and small enterprises (MSEs) in Ethiopia: Literature review. *Journal of Innovation and Entrepreneurship, 11*, Article 58. https://doi.org/10.1186/s13731-022-00261-0

[5] Stadlmann, C., & Zehetner, A. (2022). Comparing AI-based and traditional prospect generating methods. *Journal of Promotion Management, 28*(2), 160–174. https://doi.org/10.1080/10496491.2021.1987973

[7] Sabnis, G., Chatterjee, S. C., Grewal, R., & Lilien, G. L. (2013). The sales lead black hole: On sales reps’ follow-up of marketing leads. *Journal of Marketing, 77*(1), 52–67. https://doi.org/10.1509/jm.10.0047

Bahir Dar Institute of Technology, Faculty of Computing. (n.d.). *Annex I: Documentation template for the Requirement Analysis Document*.

Apify. (n.d.). *Apify API documentation*. https://docs.apify.com/api

DeepSeek. (n.d.). *DeepSeek API documentation*. https://api-docs.deepseek.com/

Fielding, R. T. (2000). *Architectural styles and the design of network-based software architectures* (Doctoral dissertation). University of California, Irvine.

OpenAI. (n.d.). *OpenAI API reference*. https://platform.openai.com/docs/api-reference

PostgreSQL Global Development Group. (n.d.). *PostgreSQL documentation*. https://www.postgresql.org/docs/

SQLite Consortium. (n.d.). *SQLite documentation*. https://www.sqlite.org/docs.html

---

## Appendices

**Appendix A. Suggested interview questions**

Use these only if the group collects field answers. Do not present them as answers that were already gathered.

1. How do you write your target customer today?
2. Where do you search for people, and how long does one list take?
3. How do you decide that a person is a real fit?
4. What do you do to avoid contacting the same person twice?
5. Where do replies and follow-up dates live now?
6. Which facts must the system never guess?

**Appendix B. Sample status meanings**

| Status | Meaning |
| --- | --- |
| drafted | A message exists and has not been sent |
| contacted | The user has reached out |
| awaiting_reply | The user is waiting |
| follow_up_due | The waiting time in settings has passed |
| replied | The person answered |
| interested | The reply shows interest |
| booked | A meeting was booked |
| closed | The opportunity is finished |
| do_not_contact | The person must be skipped in later searches |

**Appendix C. Source location**

The running system is the GetLeads project. The API and prospecting flow are in `backend/server.py`. Persistence is in `backend/store.py`. The screens are in `frontend/src/pages`.
