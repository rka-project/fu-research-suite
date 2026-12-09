# NSF Merit Review, SaTC, and CAREER

Load this at G1 and G2 for any NSF target, and at G5 to configure NSF reviewer personas. It describes how NSF proposals are judged and how to structure a SaTC or CAREER proposal so the judgment lands where you intend.

**Verify first.** NSF revises the PAPPG and program solicitations regularly, and Broader Impacts language and program priorities have shifted in recent cycles. Everything below is a fallback. Read the current documents at G0 and record any difference in the compliance matrix:

- Policy baseline: [nsf_pappg.yaml](../../../resources/funders/nsf_pappg.yaml)
- SaTC: [nsf_satc.yaml](../../../resources/funders/nsf_satc.yaml)
- CAREER: [nsf_career.yaml](../../../resources/funders/nsf_career.yaml)
- Shared failure patterns GA-01 to GA-14: [grant_antipatterns.yaml](../../../resources/pitfalls/grant_antipatterns.yaml)

Mark any policy fact you could not confirm in the live text as `[VERIFY]`.

## 1. Merit review: two criteria, five elements

NSF reviewers rate proposals on two criteria.

- **Intellectual Merit**: the potential to advance knowledge.
- **Broader Impacts**: the potential to benefit society or advance desired societal outcomes.

The PAPPG asks reviewers to apply the same five elements to both criteria:

1. What is the potential for the activity to advance knowledge (IM) or benefit society (BI)?
2. To what extent do the proposed activities suggest and explore creative, original, or potentially transformative concepts?
3. Is the plan well reasoned, well organized, and based on a sound rationale, and does it include a mechanism to assess success?
4. How well qualified is the individual, team, or organization to conduct the activities?
5. Are there adequate resources available, at the home organization or through collaborations?

Solicitations may add criteria. Each added criterion gets its own row in the G0 matrix.

### The 5 x 2 review matrix

At G2, and again at G5, fill one cell per element and criterion. Each cell records: where in the draft the answer lives (section and page), the strongest evidence for it (RKA id where applicable), the weakest point, and the revision option.

| Element | Intellectual Merit | Broader Impacts |
|---|---|---|
| 1. Potential | Thrust questions and the knowledge they produce | Named beneficiaries and outcomes |
| 2. Creativity | The checkable gap and why existing methods fail it | New mechanism of impact, not a standard outreach event |
| 3. Plan and assessment | Evaluation questions, baselines, success thresholds | Logic model with instruments and targets |
| 4. Qualifications | Reviewed preliminary results, prior work | Prior teaching, mentoring, disclosure, transition record |
| 5. Resources | Testbeds, compute, devices, collaborators | Courses, lab space, partner letters |

An empty cell is a GA-07 finding (a criterion with no landing place). Element 3 is the most commonly missed on the BI side: an activity without an assessment mechanism does not satisfy it.

### Ratings

Individual reviewers usually give Excellent, Very Good, Good, Fair, or Poor and write strengths and weaknesses for each criterion; the panel writes a summary. Panel categories vary by program. In panel simulation, report a distribution of ratings and the reasons, never a single prediction of the outcome.

## 2. Required structure to check at G6

- Project Summary with three labeled parts: Overview, Intellectual Merit, Broader Impacts.
- Project Description containing a separately labeled section titled "Broader Impacts".
- Results from Prior NSF Support when the PI or co-PIs had a qualifying award in the look-back window, with separate Intellectual Merit and Broader Impacts headings.
- Research.gov DMSP tool (PAPPG 24-1 Supplement 2, effective April 27, 2026) and, where applicable, Mentoring Plan for postdocs or graduate students, per the current PAPPG and solicitation.
- Page limits, font and margin rules from the live PAPPG `[VERIFY]`.

Thrusts and Tasks are a useful organization for a CISE research plan. The solicitation controls its required structure. A one-page "Specific Aims" section or NIH-style "central hypothesis" framing reads as borrowed from another agency (GA-10).

## 3. SaTC specifics

Security, Privacy, and Trust in Cyberspace (SaTC 2.0, NSF 25-515; verified 2026-12-09) supports RES up to $1.2M for four years and SEED up to $300K for two years with a ten-page Project Description. Check the active SEED topic call. EDU is paused per the March 2026 notice. The individual cap is four per consecutive 12 months: two RES, one EDU, one SEED.

Use the RES or SEED title prefix. For the RES TTE option NSF 25-515 gives `SaTC 2.0: RES: TTE:`. Research.gov prepends `Collaborative Research:` for a separately submitted collaborative set. Close the Project Summary Overview with 1–6 prioritized keywords and select the first from the solicitation’s topic list.

Use the following prompts when the proposal makes the corresponding type of claim.

- **An explicit threat model.** Attacker goals, capabilities (knowledge, physical or network access, budget), the trusted computing base, and the attacks deliberately out of scope with a reason. Write it as a boundary, not a disclaimer. The paper-side checklist (TM-1 to TM-8) applies here too; see the syssec guide's threat model reference.
- **Adaptive adversaries for every proposed defense.** The evaluation plan says how an attacker who knows the defense will be modeled. A defense evaluated only against known attacks draws an immediate critique.
- **Realistic evaluation.** Name the devices, firmware versions, testbeds, and datasets; state baselines and metrics with their denominators; plan for overhead measurement under real workloads.
- **Ethics and disclosure.** Work on real devices, user data, or new vulnerabilities needs an IRB plan where human subjects are involved and a coordinated disclosure plan. Its absence is a major weakness.
- **Transition to Education (TTE).** NSF 25-515 describes a RES option of up to two pages and $50,000 within the RES budget. The March 2026 pause also mentions education-related proposals. Confirm applicability with the active program if the budget will include a TTE. Connect a research output with an education plan and measurable learning outcomes.
- **Interdisciplinary work, when claimed.** If the proposal invokes social science, human factors, or economics, the team and the methods must actually include that expertise.
- **Collaboration Plan.** Required above $600,000 total when more than one investigator participates, even at a single institution. Above $600,000 a BPC plan is also required when a participating organizational unit primarily works in computing.

For SaTC personas at G5, the primary reviewer is an IoT/CPS security expert checking threat-model realism and novelty over recent work; the secondary reviewer is from an adjacent CISE area and checks whether pages 1 to 3 are understandable without the specialist vocabulary.

## 4. CAREER specifics

Use the CAREER: title prefix. The minimum is $400,000 for CISE and $500,000 only for BIO, ENG and OPP. The signed Departmental Letter addresses eligibility, support and mentoring in up to two pages; collaboration letters follow the single-sentence format.

CAREER supports early-career faculty through an integrated research and education plan over five years. Eligibility and administrative constraints (single PI with no co-PIs, untenured assistant professor or equivalent, department chair letter, a limit on the number of CAREER submissions, directorate-specific minimum budget) are listed in [nsf_career.yaml](../../../resources/funders/nsf_career.yaml); confirm each in the current CAREER solicitation `[VERIFY]`.

### Integration matrix (G2 output)

Rows are research Thrusts; columns are education activities. Every non-empty cell names the research artifact the activity uses and what flows back to the research.

| | Undergraduate IoT security course module | SmartHome Lab research experience | Graduate seminar project |
|---|---|---|---|
| Thrust 1: device timing measurement | Students use benign timing records to compare device reports with observed delays | Students compare timing distributions across device models | none |
| Thrust 2: consequence-aware hub policy | none | Students build policy test cases from lab traces | Policy-consistency project; reviewed discrepancies become Thrust 3 test cases |
| Thrust 3: evaluation of policy decisions | Lab exercise on documented misclassifications | none | Students independently audit missed cases in a frozen evaluation table |

Empty cells are fine. A matrix with every cell filled usually means the cells are generic.

**Stapled-on test (GA-02).** Delete the research plan. If the education plan needs no change, the integration fails. Report this as critical.

### Five-year timeline

Interleave research and education milestones so each year has at least one of each, and so each education milestone follows the research artifact it depends on. A module that uses the Thrust 1 testbed cannot run before the testbed exists.

### Broader Impacts logic model

One row per activity. A missing column is a major finding (GA-06).

| Activity | Owner | Year | Output | Outcome measure | Instrument | Baseline | Target |
|---|---|---|---|---|---|---|---|
| Device-timing lab module in [CLARIFY: course] | PI, TA | 2 to 5 | Module materials, kit | Learning gain on interpreting device reports | Pre/post concept inventory | Year 1 pre-test | [CLARIFY] |
| Public firmware corpus | PI, graduate students | 3 to 5 | Dataset with disclosure-cleared subset | External use | Downloads, citing papers | 0 | [CLARIFY] |
| Coordinated disclosure | PI | 1 to 5 | Vendor reports | Vendor fixes | Disclosure log | 0 | Reported, not promised |
| Undergraduate research in SmartHome Lab | PI | 1 to 5 | Student projects | Retention in computing, co-authored work | Tracking survey, records | Department rate `[VERIFY]` | [CLARIFY] |

Use existing institutional instruments (course evaluations, REU surveys) where possible and name them. Targets come from the PI; never invent them.

## 5. Mapping to the anti-patterns

At G5 and G6, check the draft against [grant_antipatterns.yaml](../../../resources/pitfalls/grant_antipatterns.yaml). The ones NSF panels most often punish in security proposals: Thrusts that are the next three papers (incremental paper trail), Thrust titles that name methods instead of questions, Thrusts that fail together when the first one fails, ambitious claims with no evidence beside them, boilerplate Broader Impacts, criteria with no landing place, and preliminary results that do not resolve to an RKA record. Use the yaml's ids and severities in findings; do not renumber them here.

The prose-level remedies for each are in [prose-craft-grants.md](./prose-craft-grants.md).
