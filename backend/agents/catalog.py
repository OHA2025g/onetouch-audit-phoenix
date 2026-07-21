"""Human-readable agent catalog — purpose, what it does, what you achieve."""

# section: controls | evidence | remediation | reporting | workspace
AGENT_CATALOG = [
    # ---- Controls (Workflow Automation) ----
    {
        "id": "controls_run",
        "label": "Run controls and flag failed checks",
        "short": "Executes the control library lens over live parties and lists failures to remediate.",
        "section": "controls",
        "phase": 1,
        "audience": "Group IA, Finance Controller",
        "purpose": (
            "Stop browsing the control library blindly. This agent runs the live control perspective, "
            "summarises failed / at-risk areas, and links you to exceptions and remediations."
        ),
        "what_it_does": [
            "Summarises control library coverage and recent run patterns",
            "Highlights open exceptions by control severity",
            "Links failed-control and exception queues",
            "Optionally proposes investigator comments on top exception tasks",
        ],
        "you_achieve": (
            "A controls health brief you can action from Exceptions / Failed Controls — "
            "with optional HITL comments."
        ),
        "when_to_use": "Start of assurance cycle or after Excel commit.",
        "inputs": "Live STORE controls, exceptions, tasks.",
        "outputs": "Brief + insights + links + optional comment actions.",
        "read_only": False,
        "example_goal": "Run controls health pass",
    },
    {
        "id": "dq_gate",
        "label": "Data quality gate — validate exposure identities",
        "short": "Audits ageing / net O/s / provision formulas and blocks automation on critical fails.",
        "section": "controls",
        "phase": 1,
        "audience": "Finance Controller, Admin, Group IA",
        "purpose": (
            "Protect downstream agents from dirty data. Reconcile bucket totals, net outstanding, "
            "and residual exposure; surface missing/generic reasons."
        ),
        "what_it_does": [
            "Runs deterministic formula audit across all loaded parties",
            "Writes DQ exceptions (critical / warn / info)",
            "Sets the portfolio DQ gate pass/fail flag",
            "Proposes notify actions for controllers when critical issues exist",
        ],
        "you_achieve": (
            "A gated exception register. Critical formula breaks set blocked=true so write-agents pause "
            "until finance clears them (or force-run)."
        ),
        "when_to_use": "After ingest, before remediation packs, or nightly.",
        "inputs": "STORE parties (optional session_id for ingestion context).",
        "outputs": "Gate status + exception summary + optional notifies.",
        "read_only": False,
        "example_goal": "Audit STORE data quality and refresh gate",
    },
    {
        "id": "ingestion",
        "label": "Fix Excel upload / mapping problems",
        "short": "Reads validation failures and proposes how to clean the load before commit.",
        "section": "controls",
        "phase": 1,
        "audience": "Admin, Finance Controller (data load owners)",
        "purpose": (
            "Shorten the Excel ingestion loop. Instead of decoding opaque validation errors yourself, "
            "get plain-language mapping and entity-quality fixes."
        ),
        "what_it_does": [
            "Looks at the active (or latest) ingestion session validation report",
            "Explains common failures (ambiguous columns, mixed entity codes/names)",
            "Proposes remaps, entity normalization, and row flags",
            "Can notify controllers of recommended fixes (approve to send)",
        ],
        "you_achieve": (
            "A checklist of data-quality fixes before you commit Partywise/PPT/Main into the register. "
            "Does not auto-commit Excel — you stay in control of the wizard."
        ),
        "when_to_use": "After validation fails (or before commit) on Excel Data Ingestion.",
        "inputs": "Optional ingestion session_id; otherwise uses guidance from validation patterns.",
        "outputs": "Error/warning interpretation + suggested fixes + optional notifications.",
        "read_only": False,
        "example_goal": "Interpret latest Excel validation issues",
    },
    # ---- Evidence ----
    {
        "id": "evidence",
        "label": "Decide if evidence is enough to clear a task",
        "short": "Reviews a task’s evidence pack and recommends accept or re-request.",
        "section": "evidence",
        "phase": 1,
        "audience": "IA reviewers, Team Leads, Delegates uploading packs",
        "purpose": (
            "Avoid closing tasks on thin evidence or blocking owners forever. "
            "Score the pack against required document types and recommend a clear decision."
        ),
        "what_it_does": [
            "Picks a task (or uses the Task ID you enter)",
            "Compares uploaded files vs required evidence checklist",
            "Scores sufficiency and lists gaps",
            "Proposes accept / request re-upload / reviewer comment",
        ],
        "you_achieve": (
            "A documented accept-or-reject decision. Approving executes the evidence request "
            "or marks the pack reviewed on the task."
        ),
        "when_to_use": "On Evidence Review / AI Evidence pages, or when a delegate says “docs are uploaded”.",
        "inputs": "Optional Task ID (otherwise first evidence-pending open task).",
        "outputs": "Score narrative + gap list + HITL write-actions.",
        "read_only": False,
        "example_goal": "Review evidence pack for the top pending task",
    },
    {
        "id": "reason_intelligence",
        "label": "Classify outstanding reasons into case types",
        "short": "Structures free-text reasons into collection / dispute / litigation / exit codes with confidence.",
        "section": "evidence",
        "phase": 1,
        "audience": "Group IA, Finance Controller, Collections",
        "purpose": (
            "Replace blank or generic ‘under follow-up’ reasons with structured case classes "
            "so routing and reporting become reliable."
        ),
        "what_it_does": [
            "Reads party reason + IA remark",
            "Applies deterministic keyword classification with confidence",
            "Flags low-confidence items for human review",
            "Proposes accept-classification comments on related tasks (HITL)",
        ],
        "you_achieve": (
            "A review queue of classified reasons. High-confidence proposals are ready to accept; "
            "low-confidence stay in needs_review."
        ),
        "when_to_use": "After DQ warn on missing/generic reasons, or weekly assurance pass. Accept/reject on Reason Review (/reasons).",
        "inputs": "Optional party_id; otherwise samples parties missing/weak reasons.",
        "outputs": "Classifications + confidence + HITL on /reasons (accept writes reason to party).",
        "read_only": False,
        "example_goal": "Classify outstanding reasons for top exposure parties",
    },
    # ---- Remediation ----
    {
        "id": "remediation",
        "label": "Close high-impact tasks today",
        "short": "Builds a ranked one-day action pack for overdue / high-exposure work.",
        "section": "remediation",
        "phase": 1,
        "audience": "Team Leads, Delegates, Collections / Finance / Legal owners",
        "purpose": (
            "Stop firefighting randomly. This agent finds which open tasks hurt the portfolio most "
            "(rupees at risk × SLA pressure × risk) and tells you exactly what to do next."
        ),
        "what_it_does": [
            "Scans open tasks and ranks the top 5 by residual exposure and SLA %",
            "Flags blockers (no evidence, breached SLA, already escalated)",
            "Drafts owner messages and proposes escalate / request-evidence / comment actions",
        ],
        "you_achieve": (
            "A ready-to-approve action pack. Approving runs those notifications, escalations, "
            "and evidence requests for you — with an audit trail."
        ),
        "when_to_use": "Start of day on Escalation Center, Overdue Tasks, or when the backlog feels unfocused.",
        "inputs": "Uses live open tasks (optional: limit to top N).",
        "outputs": "Brief + ranked list + pending write-actions (HITL approve required).",
        "read_only": False,
        "example_goal": "Build today's top-5 remediation pack",
    },
    {
        "id": "prioritisation",
        "label": "Build today’s collection priority queue",
        "short": "Scores open work by exposure, ageing, risk, SLA and dispute flags into a daily queue.",
        "section": "remediation",
        "phase": 1,
        "audience": "Collections Lead, Team Leads, CFO Office",
        "purpose": (
            "Create a named daily/weekly collection queue — not just a one-off remediation pack — "
            "using transparent deterministic scores."
        ),
        "what_it_does": [
            "Scores open tasks with weighted exposure / ageing / risk / SLA / litigation factors",
            "Persists a collection_queue snapshot",
            "Surfaces top-N with links to tasks",
            "Optionally proposes escalate/evidence actions for the top slice (HITL)",
        ],
        "you_achieve": (
            "A stable ranked queue you can work and re-build. Scores are explainable — no black box."
        ),
        "when_to_use": "Morning collections huddle or before escalation reviews.",
        "inputs": "horizon=daily|weekly, top_n (default 15).",
        "outputs": "Queue + scores + optional write proposals.",
        "read_only": False,
        "example_goal": "Build daily top-15 collection queue",
    },
    {
        "id": "nba",
        "label": "Recommend next-best collection actions",
        "short": "Policy engine picks action / owner / due / channel per open task for HITL execute.",
        "section": "remediation",
        "phase": 2,
        "audience": "Collections Lead, Team Leads",
        "purpose": (
            "Turn ranked queues into concrete next steps: soft reminder, payment request, evidence, "
            "reason classify, escalate, or legal route — with owner and due date."
        ),
        "what_it_does": [
            "Applies deterministic NBA policy using SLA, evidence, reasons, and broken PTP",
            "Writes proposed recommendations to the NBA queue",
            "Proposes execute actions (comment / escalate / evidence / draft comm) for approval",
        ],
        "you_achieve": (
            "A HITL-ready action list. Approving executes on the task; drafts land in Comms for review."
        ),
        "when_to_use": "After building the daily queue, or from a hot task detail page.",
        "inputs": "Optional task_id; otherwise top SLA-pressure open tasks.",
        "outputs": "NBA recommendations + HITL execute proposals.",
        "read_only": False,
        "example_goal": "Recommend next actions for top SLA-pressure tasks",
    },
    {
        "id": "dunning",
        "label": "Draft collections / dunning communications",
        "short": "Renders templates into drafts, then HITL deliver as comment + in-app notify.",
        "section": "remediation",
        "phase": 2,
        "audience": "Collections, Team Leads",
        "purpose": (
            "Standardise chase language without auto-sending email. Draft → approve → deliver "
            "inside OneTouch (external email remains future)."
        ),
        "what_it_does": [
            "Uses templates (soft reminder, payment request, stmt confirm, escalation, recon, demand draft)",
            "Fills party / residual / SLA tokens from the task",
            "Proposes deliver as task comment + notification (HITL)",
        ],
        "you_achieve": "Audit-trailed dunning drafts ready for human send / comment delivery.",
        "when_to_use": "When NBA suggests a template, or bulk soft-chase on pre-breach work.",
        "inputs": "template_key (default reminder_soft), optional task_id / limit.",
        "outputs": "Draft communications + deliver proposals.",
        "read_only": False,
        "example_goal": "Draft soft reminders for pre-breach tasks",
    },
    {
        "id": "ptp_monitor",
        "label": "Monitor promise-to-pay commitments",
        "short": "Marks past-due open PTPs as broken and proposes follow-up escalate/comment.",
        "section": "remediation",
        "phase": 2,
        "audience": "Collections Lead, Team Leads",
        "purpose": (
            "Keep promises honest. Auto-flag broken PTPs so priority scoring and NBA escalate correctly."
        ),
        "what_it_does": [
            "Scans open promises past promised_date",
            "Marks them broken with timestamp",
            "Proposes task comments and escalations (HITL)",
        ],
        "you_achieve": "Broken PTP feed for queues; owners get chase actions to approve.",
        "when_to_use": "Daily before queue build, or after capturing PTPs on tasks.",
        "inputs": "Live STORE promises (no parameters required).",
        "outputs": "Monitor summary + HITL follow-ups.",
        "read_only": False,
        "example_goal": "Run PTP monitor and flag broken promises",
    },
    {
        "id": "dispute_waiver",
        "label": "Promote disputes and prepare waivers",
        "short": "Turns keyword disputes into structured cases; proposes waiver with SoD dual-approval.",
        "section": "remediation",
        "phase": 3,
        "audience": "Legal, Leasing, Finance Controller",
        "purpose": (
            "Replace unstructured dispute/waiver remarks with case records and dual-role waiver approvals."
        ),
        "what_it_does": [
            "Promotes keyword parties into dispute_cases",
            "Summarises open disputes and pending waivers",
            "Proposes notify actions for SoD approvers (HITL)",
        ],
        "you_achieve": "A structured dispute register with waiver workflow that blocks single-role approve.",
        "when_to_use": "When AC waiver metrics spike or Legal triage starts.",
        "inputs": "Optional limit; otherwise promotes top exposure keyword hits.",
        "outputs": "Cases + insights + HITL notifies.",
        "read_only": False,
        "example_goal": "Promote dispute cases and list waivers needing dual approval",
    },
    {
        "id": "exit_fnf",
        "label": "Open exit / F&F settlement cases",
        "short": "Creates exit_cases with frozen dues snapshot and checklist for close gate.",
        "section": "remediation",
        "phase": 3,
        "audience": "Leasing, Finance",
        "purpose": (
            "Move F&F from keyword list to case workflow with freeze-on-create exposure snapshot."
        ),
        "what_it_does": [
            "Promotes exit/F&F keyword parties into exit_cases",
            "Confirms dues_snapshot is frozen",
            "Flags incomplete checklists blocking close",
        ],
        "you_achieve": "Exit cases that cannot close until checklist is complete.",
        "when_to_use": "Brand exit / F&F settlement cycles.",
        "inputs": "Optional limit for promote.",
        "outputs": "Exit cases + residual narrative + HITL notify.",
        "read_only": False,
        "example_goal": "Promote F&F parties into exit cases with frozen snapshots",
    },
    {
        "id": "litigation_mgmt",
        "label": "Manage litigation chronology and hearing alerts",
        "short": "Promotes litigation cases and proposes HITL reminds when hearing ≤ 7 days.",
        "section": "remediation",
        "phase": 3,
        "audience": "Legal Manager, Group IA",
        "purpose": (
            "Upgrade litigation from exposure keyword list to chronology with hearing reminders."
        ),
        "what_it_does": [
            "Promotes keyword litigation parties into litigation_cases",
            "Lists hearings in the next 7 days",
            "Proposes notify actions for counsel / Legal owners (HITL)",
        ],
        "you_achieve": "Hearing alerts pending approval — no auto legal notice send.",
        "when_to_use": "Weekly legal huddle or before AC pack.",
        "inputs": "Live litigation_cases.",
        "outputs": "Cases + hearing list + HITL notifies.",
        "read_only": False,
        "example_goal": "List hearings in 7 days and propose Legal notify",
    },
    {
        "id": "lease_sd",
        "label": "Review security deposit over-coverage",
        "short": "Lists parties where SD > net O/s and proposes HITL adjustments (no auto-post).",
        "section": "remediation",
        "phase": 3,
        "audience": "Leasing, Finance Controller",
        "purpose": (
            "Surface deposit release/adjust opportunities with dual-role HITL — never posts SD alone."
        ),
        "what_it_does": [
            "Runs SD > net_os review list",
            "Summarises excess exposure",
            "Proposes notify for Finance+Leasing review (HITL)",
        ],
        "you_achieve": "A prioritised SD adjust queue linked to /security-deposit.",
        "when_to_use": "After Partywise ingest or leasing settlement reviews.",
        "inputs": "STORE parties security_deposit / net_os.",
        "outputs": "Review list + HITL notify.",
        "read_only": False,
        "example_goal": "List SD over-coverage parties for dual approval",
    },
    {
        "id": "provision",
        "label": "Recommend provision coverage by ageing band",
        "short": "Applies deterministic band rates vs actual provision; proposes FIN HITL approve (never auto-posts).",
        "section": "remediation",
        "phase": 4,
        "audience": "Finance Controller, CFO, Group IA",
        "purpose": (
            "Turn provision gap lists into reproducible recommendations with band rationale and FIN SoD approval."
        ),
        "what_it_does": [
            "Runs band engine across material net_os parties",
            "Explains recommended % vs actual provision",
            "Proposes notify for Finance Controller review (HITL)",
        ],
        "you_achieve": "A provision recommendation register with approve-only posts (ledger stays outside OneTouch).",
        "when_to_use": "Before AC pack or month-end provision reviews.",
        "inputs": "Optional party_id / limit; otherwise top exposure gaps.",
        "outputs": "Recommendations + HITL notify.",
        "read_only": False,
        "example_goal": "Generate provision recommendations for top gaps",
    },
    {
        "id": "forecast",
        "label": "Run cash recovery forecast scenarios",
        "short": "Rules-based best/base/downside cash expected from ageing recovery curves (no backtest yet).",
        "section": "reporting",
        "phase": 4,
        "audience": "CFO, Finance Controller",
        "purpose": (
            "Provide three cash-recovery scenarios from current book until monthly actuals enable backtesting."
        ),
        "what_it_does": [
            "Applies ageing recovery curve × net_os",
            "Scales best/base/downside scenarios",
            "Surfaces top party components",
        ],
        "you_achieve": "A forecast snapshot for CFO discussion; backtest deferred until actuals.",
        "when_to_use": "Weekly cash outlook or AC prep.",
        "inputs": "Optional as_of date.",
        "outputs": "Forecast record with three scenarios.",
        "read_only": True,
        "example_goal": "Run base/best/downside recovery forecast",
    },
    {
        "id": "payment_recon",
        "label": "Match invoices to bank receipts",
        "short": "Demo AR invoice ↔ bank receipt matching with Finance HITL approve (never posts ERP).",
        "section": "remediation",
        "phase": 4,
        "audience": "Finance Controller, Collections Lead, CFO",
        "purpose": (
            "Clear unallocated receipts against open invoices with dual-control approve until ERP adapters replace demo feed."
        ),
        "what_it_does": [
            "Loads demo (or ERP) invoices and receipts",
            "Proposes party+amount matches with confidence",
            "Requires human approve; never auto-applies cash",
        ],
        "you_achieve": "A recon match register ready for ERP cash application outside OneTouch.",
        "when_to_use": "Daily cash application / bank rec reviews.",
        "inputs": "STORE recon_* collections or adapter feed.",
        "outputs": "Match proposals + HITL approve/reject.",
        "read_only": False,
        "example_goal": "Propose high-confidence invoice-receipt matches",
    },
    {
        "id": "invoice_extract",
        "label": "Extract fields from uploaded invoices",
        "short": "Upload PDF/image invoices → structured AR fields → HITL confirm into recon queue.",
        "section": "remediation",
        "phase": 4,
        "audience": "Finance Controller, Collections Lead, Accounts Receivable",
        "purpose": (
            "Turn invoice uploads into structured invoice records (number, dates, amounts, tenant) "
            "for payment reconciliation without auto-posting to ERP."
        ),
        "what_it_does": [
            "Summarises pending invoice extracts awaiting HITL",
            "Highlights low-confidence or incomplete extractions fields",
            "Links analysts to Invoice Extract and Payment Recon",
        ],
        "you_achieve": "A confirmed recon invoice sourced from an uploaded document.",
        "when_to_use": "When new AR invoices arrive as PDFs/images outside ERP feed.",
        "inputs": "STORE invoice_extracts (from POST /invoices/extract).",
        "outputs": "Brief + pending list; confirm happens on /invoices UI.",
        "read_only": True,
        "example_goal": "Summarise pending invoice extracts needing confirm",
    },
    {
        "id": "sla_watch",
        "label": "Watch SLA breaches and propose escalations",
        "short": "Reads the SLA funnel and proposes who to escalate or notify.",
        "section": "remediation",
        "phase": 1,
        "audience": "Department Heads, Team Leads, CFO Office",
        "purpose": (
            "Replace blind “Run SLA Monitor” clicks with a reasoned pass: "
            "who is breached, which depts are hot, and what leadership actions to take."
        ),
        "what_it_does": [
            "Summarizes on-track / warning / pre-breach / breached / critical counts",
            "Shows department breach concentration",
            "Proposes escalate-to-L3+ and notify actions for breached tasks still at low ladder levels",
        ],
        "you_achieve": (
            "A watch list you can approve so escalations and SLA alerts are filed consistently "
            "with audit trail — not ad-hoc chats."
        ),
        "when_to_use": "Daily on SLA Tracker, or before the weekly ops review.",
        "inputs": "Live tasks + SLA status (no parameters required).",
        "outputs": "Funnel brief + dept insights + HITL escalate/notify actions.",
        "read_only": False,
        "example_goal": "Run SLA / escalation watch pass",
    },
    {
        "id": "investigate",
        "label": "Explain why a KPI or heatmap cell is red",
        "short": "Turns a red number into drivers, parties, and next steps.",
        "section": "remediation",
        "phase": 1,
        "audience": "CFO, Group IA, Finance Controller",
        "purpose": (
            "Answer “why is this red?” for an Entity × Risk Band cell or a CFO KPI deep-dive, "
            "instead of staring at a count with no story."
        ),
        "what_it_does": [
            "Loads the heatmap cell and/or KPI drill analytics",
            "Lists top contributing parties and common risk factors",
            "Links related open exceptions / breached tasks",
            "Optionally proposes investigation notes on related tasks",
        ],
        "you_achieve": (
            "An investigation brief you can take to a stand-up or audit discussion, "
            "plus deep links back into heatmap/KPI/party pages."
        ),
        "when_to_use": "From any heatmap cell or KPI page via “Investigate”, or here with entity/band/KPI context.",
        "inputs": "Entity and/or risk band and/or KPI key (from query string when opened from a drill).",
        "outputs": "Brief + insights + links (mostly read-only; optional comment actions).",
        "read_only": False,
        "example_goal": "Investigate High band concentration",
    },
    # ---- Reporting (also used from AI Reporting workspace) ----
    {
        "id": "ac_pack",
        "label": "Prepare Audit Committee reading pack",
        "short": "Assembles litigation, F&F, provision gaps, escalations, DQ gate into one brief.",
        "section": "reporting",
        "phase": 1,
        "audience": "Audit Committee, Group IA Head, CFO",
        "purpose": (
            "Stop stitching board materials by hand. Pull the live facts the Committee cares about "
            "into one brief with management questions — including DQ gate status."
        ),
        "what_it_does": [
            "Gathers litigation / F&F / missing-evidence / provision-gap signals",
            "Pulls CFO KPIs and L3–L5 escalations",
            "Includes DQ gate summary",
            "Lists questions for management; optional notify when draft ready",
        ],
        "you_achieve": (
            "A reviewable AC-style brief with deep links. Optional notify action when you approve."
        ),
        "when_to_use": "Before an Audit Committee meeting or for an IA pack refresh.",
        "inputs": "Live reports / STORE (no parameters required).",
        "outputs": "Board brief + insights/Qs + optional notify action.",
        "read_only": False,
        "example_goal": "Assemble Audit Committee pack from live data",
    },
    {
        "id": "portfolio_qa",
        "label": "Ask a question about the portfolio",
        "short": "Read-only Q&A over live KPIs, SLA, heatmap, and departments.",
        "section": "reporting",
        "phase": 1,
        "audience": "Any executive role",
        "purpose": (
            "Get a grounded answer from current STORE data — not a generic LLM guess. "
            "Cite counts and departments you can verify on CFO / Heatmap / SLA pages."
        ),
        "what_it_does": [
            "Interprets your question (SLA, risk bands, exposure, departments, parties)",
            "Calls the matching analytics tools",
            "Returns plain-language findings with links to verify",
        ],
        "you_achieve": (
            "A verified snapshot answer. No writes, no approvals — safe to explore."
        ),
        "when_to_use": "Anytime you have a portfolio question (“who owns breached Collections?”).",
        "inputs": "Your question text.",
        "outputs": "Answer + insights + links (read-only).",
        "read_only": True,
        "example_goal": "Which departments have SLA breached tasks?",
    },
]

AGENT_BY_ID = {a["id"]: a for a in AGENT_CATALOG}

WORKFLOW_SECTIONS = [
    {
        "id": "controls",
        "label": "Controls",
        "description": "Run control health checks, enforce the data-quality gate, and clean Excel loads before automation continues.",
    },
    {
        "id": "evidence",
        "label": "Evidence",
        "description": "Score evidence packs and structure outstanding reasons so cases can clear with audit-ready proof.",
    },
    {
        "id": "remediation",
        "label": "Remediation",
        "description": "Prioritise collections, next actions, dunning/PTP, specialised resolution, and provision recommendations.",
    },
    {
        "id": "reporting",
        "label": "Reporting",
        "description": "Audit Committee packs, portfolio Q&A, and cash recovery forecast scenarios.",
    },
]
