"""Default Sample-5 Audit scope and sampling summary rows (4 slides)."""

NOTE = (
    "Note: The audit for these items has been conducted on overall basis for the period "
    "mentioned in the respective line item. Hence, no specific sampling was performed."
)


def _r(sr, area, checkpoint, pc="-", pv="-", sc="-", sv="-", cc="-", cv="-"):
    return {
        "sr_no": sr,
        "area": area,
        "checkpoint": checkpoint,
        "pop_count": pc,
        "pop_value": pv,
        "sample_count": sc,
        "sample_value": sv,
        "cov_count": cc,
        "cov_value": cv,
    }


DEFAULT_SAMPLING_PAGES = [
    {
        "label": "1/4",
        "slide_no": 6,
        "rows": [
            _r("1.", "Revenue (1/2)", "Deal approvals during the period 01-Aug-25 to 28-Feb-26", "22", "-", "12", "-", "55", "-"),
            _r("", "", "Agreement to Sell (ATS) executed with customers during the period 01-Aug-25 to 28-Feb-26", "22", "-", "12", "-", "55", "-"),
            _r("", "", "Sale deeds executed with customers during the period 01-Aug-25 to 28-Feb-26", "25", "-", "14", "-", "56", "-"),
            _r("", "", "Comparison of executed ATS with standard draft for the period 01-Aug-25 to 28-Feb-26", "22", "-", "12", "-", "55", "-"),
            _r("", "", "Timelines for issue of allotment letters, execution of ATS and sale deed during the period 01-Aug-25 to 28-Feb-26", "22", "-", "12", "-", "55", "-"),
            _r("", "", "Demand raised in SFDC v/s agreed payment schedule", "22", "-", "12", "-", "55", "-"),
            _r("", "", "Interest waiver approved for customers during the period 01-Aug-25 to 28-Feb-26", "5", "-", "4", "-", "80", "-"),
            _r("", "", "Unit-wise brokerage tracker as on 28-Feb-26 including review of broker invoices and its supporting documents", "10", "305", "8", "201.5", "80", "66"),
            _r("", "", "Knocking of demand against receipts for the period 01-Aug-25 to 28-Feb-26", "22", "-", "12", "-", "55", "-"),
            _r("", "", "Review of customer outstanding balances as on 05-Mar-26*"),
            _r("", "", "CAM charges billing and collection tracker for the period 01-Aug-25 to 28-Feb-26*"),
            _r("", "", "Tracker of maintenance deposits as on 31-Dec-25*"),
            _r("", "", "Monthly sales MIS as on 31-Jan-26*"),
        ],
    },
    {
        "label": "2/4",
        "slide_no": 7,
        "rows": [
            _r("1.", "Revenue (2/2)", "General ledger scrutiny of customer ledger for the period 01-Aug-25 to 28-Feb-26*"),
            _r("", "", "Banquet sales booking calendar, billing & collection tracker (other income) for the period 01-Aug-25 to 28-Feb-26*"),
            _r("", "", "Lease rental income tracker for the period 01-Aug-25 to 28-Feb-26*"),
            _r("", "", "Review of income booked from sale of property for Jul-25 to Dec-25*"),
            _r("2.", "RA bills of contractors", "RA bills tracker for the period 01-Aug-25 to 28-Feb-26*"),
            _r("", "", "Contracts awarded during the period 01-Aug-25 to 28-Feb-26", "101", "3,459.25", "10", "1,666.17", "10", "48"),
            _r("", "", "Tracker for bank guarantee as on 28-Feb-26 and review of bank guarantees", "2", "-", "1", "-", "50", "-"),
            _r("", "", "Approval of measurement sheet from site team, recovery from mobilization advance, additional claims by contractors and release of retention amount for selected sample RA bills for the period 01-Aug-25 to 28-Feb-26", "78", "649", "11", "450.30", "14", "69"),
            _r("", "", "Budgeted v/s actual expenses (marketing, admin and WO/PO) along with variations, if any, and reasons for the same (FY 25-26)*"),
            _r("", "", "Inventory MIS for the period 01-Aug-25 to 28-Feb-26*"),
            _r("", "", "Party-wise inventory issue register for the period 01-Aug-25 to 28-Feb-26*"),
            _r("", "", "Physical verification of inventory maintained at site as on 12-Mar-26*"),
            _r("", "", "General ledger scrutiny of vendor ledger for the period 01-Aug-25 to 28-Feb-26*"),
        ],
    },
    {
        "label": "3/4",
        "slide_no": 8,
        "rows": [
            _r("3.", "Statutory compliances", "Labour compliances audit report and principal employer certificate for the period 01-Aug-25 to 31-Jan-26*"),
            _r("", "", "Tracker for status of labour law non-compliances reported by the labour law consultant for the period 01-Aug-25 to 31-Jan-26*"),
            _r("", "", "Reconciliation between TDS receivable as per SAP and Form 26AS as on 28-Feb-26*"),
            _r("4.", "Expenses, vendor management and payables (1/2)", "Vouchers, invoices, work orders and other supporting documents for sample expenses incurred during the period 01-Aug-25 to 28-Feb-26", "930", "789", "28", "246", "3", "31"),
            _r("", "", "Provision for expenses and prepaid expenses workings for 01-Aug-25 to 28-Feb-26 along with accounting thereof in SAP*"),
            _r("", "", "List of housekeeping stock maintained as on 12-Mar-26 and physical verification of the same on test check basis*"),
            _r("", "", "AMC schedule tracker and breakdown tracker for the period 01-Aug-25 to 28-Feb-26*"),
            _r("", "", "AMC service reports issued during the period 01-Aug-25 to 28-Feb-26*", "40", "-", "8", "-", "20", "-"),
            _r("", "", "Tracker maintained for property tax collected and paid for the period 01-Aug-25 to 28-Feb-26*"),
            _r("", "", "Gate pass register for the period 01-Aug-25 to 28-Feb-26*"),
        ],
    },
    {
        "label": "4/4",
        "slide_no": 9,
        "rows": [
            _r("4.", "Expenses, vendor management and payables (2/2)", "Review of service report vis-à-vis breakdown tracker for the period 01-Aug-25 to 28-Feb-26", "15", "-", "7", "-", "47", "-"),
            _r("5.", "Finance and accounts", "Bank statement & BRS for bank accounts maintained by site for the period 01-Aug-25 to 28-Feb-26", "10", "-", "10", "-", "100", "-"),
            _r("", "", "Unidentified receipts tracker as on 28-Feb-26*"),
        ],
    },
]


def default_sampling_fields():
    return {
        "note": NOTE,
        "pages": DEFAULT_SAMPLING_PAGES,
    }
