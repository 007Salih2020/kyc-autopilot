"""
KYC Auto — Streamlit UI
"""
import asyncio
import json
import uuid
from pathlib import Path

import streamlit as st

# ── Page config ───────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="KYC Auto",
    page_icon="🔍",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Lazy imports (after page config) ─────────────────────────────────────────
from src.storage.db import init_db, get_session_factory
from src.models.application import Application, ApplicationType, ApplicationStatus
from src.models.decision import Decision, DecisionOutcome
from src.tools.company_profile import classify_enterprise_size
from src.tools.regulatory_checks import PEP_PUBLIC_FUNCTION_ROLES
from src.tools.risk_scoring import build_kyc_review_schedule
from src.workflows.onboarding_workflow import run_onboarding_workflow
from src.utils.ids import generate_reference

DEMO_DIR = Path("mock_data/demo_applications")
ACCOUNT_PURPOSE_OPTIONS = [
    "Salary and everyday banking",
    "Savings and deposits",
    "Personal spending and card usage",
    "Family support / remittances",
    "Investment settlement account",
    "Property / rental income management",
    "Other",
]
ONBOARDING_CHANNEL_OPTIONS = [
    "digital_non_face_to_face",
    "branch_face_to_face",
    "relationship_manager_remote",
    "third_party_intermediary",
]


def _parse_csv_list(raw: str) -> list[str]:
    return [part.strip().upper() for part in raw.replace(";", ",").split(",") if part.strip()]


def _first_or_empty(values: list[str]) -> str:
    return values[0] if values else ""


def _parse_percentage(raw: str):
    cleaned = raw.strip().replace("%", "").replace(",", ".")
    if not cleaned:
        return None
    try:
        return float(cleaned)
    except ValueError:
        return None


def _is_truthy_flag(raw: str) -> bool:
    return raw.strip().lower() in {"y", "yes", "true", "1", "corporate", "company", "corp"}


def _parse_shareholder_lines(raw: str) -> list[dict]:
    shareholders = []
    for line in raw.splitlines():
        if not line.strip():
            continue
        parts = [part.strip() for part in line.split("|")]
        name = parts[0] if parts else ""
        if not name:
            continue
        entry = {
            "name": name,
            "ownership_percentage": _parse_percentage(parts[1]) if len(parts) > 1 else None,
            "jurisdiction": parts[2].upper() if len(parts) > 2 else "",
            "is_corporate": _is_truthy_flag(parts[3]) if len(parts) > 3 else False,
        }
        shareholders.append({key: value for key, value in entry.items() if value not in ("", None)})
    return shareholders


def _parse_signatory_lines(raw: str) -> list[dict]:
    signatories = []
    for line in raw.splitlines():
        if not line.strip():
            continue
        parts = [part.strip() for part in line.split("|")]
        name = parts[0] if parts else ""
        if not name:
            continue
        entry = {
            "name": name,
            "title": parts[1] if len(parts) > 1 else "",
            "signing_rule": parts[2] if len(parts) > 2 else "",
        }
        signatories.append({key: value for key, value in entry.items() if value not in ("", None)})
    return signatories


def _format_percentage(value) -> str:
    if value in (None, ""):
        return "—"
    if isinstance(value, float) and value.is_integer():
        return f"{int(value)}%"
    return f"{value}%"


def _render_people_entries(entries: list[dict], fields: list[tuple[str, str]], empty_message: str) -> None:
    if not entries:
        st.caption(empty_message)
        return
    for index, entry in enumerate(entries, start=1):
        parts = []
        for key, label in fields:
            value = entry.get(key)
            if value in (None, ""):
                continue
            if key == "ownership_percentage":
                value = _format_percentage(value)
            if key == "is_corporate":
                value = "Corporate shareholder" if value else "Natural person"
            parts.append(f"{label}: {value}")
        st.write(f"{index}. " + " | ".join(parts))


def _render_company_information(data: dict) -> None:
    overview_left, overview_right = st.columns(2)
    with overview_left:
        st.markdown("**Company Overview**")
        st.write(f"Legal name: {data.get('company_legal_name', '—')}")
        st.write(f"Registration number: {data.get('registration_number', '—')}")
        st.write(f"Country of incorporation: {data.get('country_of_incorporation', '—')}")
        st.write(f"Industry: {data.get('industry_type', '—')}")
        st.write(f"Business address: {data.get('business_address', '—')}")
        st.write(f"Business postcode: {data.get('business_postcode', '—')}")
    with overview_right:
        st.markdown("**Banking / Size Profile**")
        st.write(f"Branch code: {data.get('branch_code', '—')}")
        st.write(f"Teller / creator: {data.get('teller_id', '—')}")
        st.write(f"Employees: {data.get('employee_count', '—')}")
        turnover = data.get("annual_turnover_eur")
        turnover_display = f"EUR {turnover:,.2f}" if isinstance(turnover, (int, float)) else "—"
        st.write(f"Annual turnover / revenue: {turnover_display}")
        st.write(f"Enterprise size: {data.get('enterprise_size_classification', '—')}")
        if data.get("enterprise_size_notes"):
            st.caption(data["enterprise_size_notes"])

    st.markdown("**Registry / Governance**")
    st.write(f"Trade registry record: {data.get('trade_registry_record', '—')}")
    responsible_manager = data.get("responsible_manager", {})
    st.write(
        "Responsible manager: "
        f"{responsible_manager.get('name', '—')}"
        + (
            f" ({responsible_manager.get('title')})"
            if responsible_manager.get("title")
            else ""
        )
    )

    governance_left, governance_right = st.columns(2)
    with governance_left:
        st.markdown("**Shareholders**")
        _render_people_entries(
            data.get("shareholders") or data.get("beneficial_owners", []),
            [
                ("name", "Name"),
                ("ownership_percentage", "Ownership"),
                ("jurisdiction", "Jurisdiction"),
                ("is_corporate", "Type"),
            ],
            "No shareholder declarations provided.",
        )
    with governance_right:
        st.markdown("**Authorized Signatories**")
        _render_people_entries(
            data.get("authorized_signatories", []),
            [
                ("name", "Name"),
                ("title", "Title"),
                ("signing_rule", "Signing rule"),
            ],
            "No authorized signatories provided.",
        )

# ── DB helpers ────────────────────────────────────────────────────────────────

def run_async(coro):
    import concurrent.futures
    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
        return pool.submit(asyncio.run, coro).result()


@st.cache_resource
def _init_db_once():
    """Run init_db exactly once."""
    run_async(init_db())
    return True


def get_db_factory():
    _init_db_once()
    return get_session_factory()


async def _list_applications():
    from sqlalchemy import select
    factory = get_db_factory()
    async with factory() as session:
        result = await session.execute(
            select(Application).order_by(Application.created_at.desc()).execution_options(populate_existing=True)
        )
        apps = result.scalars().all()
        return [
            {
                "id": str(a.id),
                "reference": a.reference,
                "type": a.application_type.value,
                "status": a.status.value,
                "submitted_by": a.submitted_by or "ui-user",
                "name": a.applicant_data.get("full_name")
                    or a.applicant_data.get("company_legal_name", "—"),
                "applicant_data": a.applicant_data,
                "created_at": str(a.created_at)[:19] if a.created_at else "—",
            }
            for a in apps
        ]


async def _get_decision(application_id: str):
    from sqlalchemy import select
    factory = get_db_factory()
    async with factory() as session:
        result = await session.execute(
            select(Decision).where(
                Decision.application_id == str(application_id)
            ).execution_options(populate_existing=True)
        )
        d = result.scalar_one_or_none()
        if not d:
            return None
        schedule = build_kyc_review_schedule(d.created_at, d.risk_score)
        return {
            "outcome": d.outcome.value,
            "risk_score": d.risk_score,
            "risk_band": schedule["risk_band"],
            "kyc_review_period_years": schedule["kyc_review_period_years"],
            "next_kyc_review_due": schedule["next_kyc_review_due"],
            "next_kyc_review_due_display": schedule["next_kyc_review_due_display"],
            "kyc_review_time_remaining": schedule["kyc_review_time_remaining"],
            "confidence_score": round(d.confidence_score * 100, 1),
            "sanctions_hit": d.sanctions_hit,
            "pep_hit": d.pep_hit,
            "adverse_media_hit": d.adverse_media_hit,
            "human_review_required": d.human_review_required,
            "reasons": d.reasons or [],
            "triggered_rules": d.triggered_rules or [],
            "missing_documents": d.missing_documents or [],
            "evidence_references": d.evidence_references or [],
            "ai_summary": d.ai_summary or "",
        }


async def _submit_application(app_type: str, applicant_data: dict, submitted_by: str) -> str:
    factory = get_db_factory()
    async with factory() as session:
        app = Application(
            id=str(uuid.uuid4()),
            reference=generate_reference(),
            application_type=ApplicationType(app_type),
            status=ApplicationStatus.PENDING,
            applicant_data=applicant_data,
            submitted_by=submitted_by,
        )
        session.add(app)
        await session.commit()
        await session.refresh(app)
        return str(app.id)


async def _run_workflow(application_id: str, actor: str):
    factory = get_db_factory()
    async with factory() as session:
        decision = await run_onboarding_workflow(
            application_id, session, actor=actor
        )
        await session.commit()
        schedule = build_kyc_review_schedule(decision.created_at, decision.risk_score)
        return {
            "outcome": decision.outcome.value,
            "risk_score": decision.risk_score,
            "risk_band": schedule["risk_band"],
            "kyc_review_period_years": schedule["kyc_review_period_years"],
            "next_kyc_review_due": schedule["next_kyc_review_due"],
            "next_kyc_review_due_display": schedule["next_kyc_review_due_display"],
            "kyc_review_time_remaining": schedule["kyc_review_time_remaining"],
            "confidence_score": round(decision.confidence_score * 100, 1),
            "human_review_required": decision.human_review_required,
            "reasons": decision.reasons or [],
            "triggered_rules": decision.triggered_rules or [],
            "missing_documents": decision.missing_documents or [],
            "sanctions_hit": decision.sanctions_hit,
            "pep_hit": decision.pep_hit,
            "adverse_media_hit": decision.adverse_media_hit,
            "ai_summary": decision.ai_summary or "",
        }


async def _seed_demo():
    factory = get_db_factory()
    from sqlalchemy import select
    seeded = []
    async with factory() as session:
        for demo_file in sorted(DEMO_DIR.glob("*.json")):
            with open(demo_file) as f:
                data = json.load(f)
            ref = data.get("reference", "")
            existing = await session.execute(
                select(Application).where(Application.reference == ref)
            )
            if existing.scalar_one_or_none():
                continue
            app = Application(
                id=str(uuid.uuid4()),
                reference=ref or generate_reference(),
                application_type=ApplicationType(data["application_type"]),
                status=ApplicationStatus.PENDING,
                applicant_data=data["applicant_data"],
                submitted_by=data.get("submitted_by", "seed"),
            )
            session.add(app)
            seeded.append(ref or app.reference)
        await session.commit()
    return seeded


# ── Sidebar ───────────────────────────────────────────────────────────────────
with st.sidebar:
    st.title("🔍 KYC Auto")
    st.caption("Bootstrap starter for automotive, fleet, and supplier compliance onboarding.")
    st.caption("AI-powered onboarding compliance")
    st.divider()
    page = st.radio(
        "Navigate",
        ["Dashboard", "New Application", "Review Queue"],
        label_visibility="collapsed",
    )
    st.divider()
    if st.button("🌱 Seed Demo Data", use_container_width=True):
        with st.spinner("Seeding..."):
            seeded = run_async(_seed_demo())
        if seeded:
            st.success(f"Seeded {len(seeded)} applications")
        else:
            st.info("Demo data already loaded")

# ── DASHBOARD ─────────────────────────────────────────────────────────────────
if page == "Dashboard":
    st.header("Applications Dashboard")

    apps = run_async(_list_applications())

    if not apps:
        st.info("No applications yet. Use 'Seed Demo Data' in the sidebar or submit a new application.")
    else:
        total = len(apps)
        approved = sum(1 for a in apps if a["status"] == "approved")
        review = sum(1 for a in apps if a["status"] == "review")
        rejected = sum(1 for a in apps if a["status"] == "rejected")
        pending = sum(1 for a in apps if a["status"] in ("pending", "processing"))

        c1, c2, c3, c4, c5 = st.columns(5)
        c1.metric("Total", total)
        c2.metric("Approved", approved)
        c3.metric("In Review", review)
        c4.metric("Rejected", rejected)
        c5.metric("Pending", pending)

        st.divider()

        STATUS_COLOUR = {
            "approved": "🟢", "rejected": "🔴", "review": "🟡",
            "pending": "⚪", "processing": "🔵", "incomplete": "⚫",
        }
        OUTCOME_ICON = {"APPROVE": "✅", "REJECT": "❌", "REVIEW": "🔍"}

        for app in apps:
            icon = STATUS_COLOUR.get(app["status"], "⚪")
            decision = run_async(_get_decision(app["id"]))

            with st.expander(
                f"{icon} {app['reference']} — {app['name']} ({app['type'].upper()})  |  Status: {app['status'].capitalize()}",
                expanded=(app["status"] in ("review", "approved", "rejected"))
            ):
                col1, col2 = st.columns([4, 1])

                with col2:
                        if app["status"] in ("pending", "incomplete"):
                            if st.button("▶ Run KYC", key=f"run_{app['id']}", use_container_width=True):
                                with st.spinner("Running KYC..."):
                                    try:
                                        result = run_async(_run_workflow(app["id"], app["submitted_by"]))
                                        st.session_state[f"result_{app['id']}"] = result
                                    except Exception as e:
                                        st.session_state[f"result_{app['id']}"] = {"error": str(e)}
                            st.rerun()

                with col1:
                    st.caption(f"Submitted: {app['created_at']}")

                    if app["type"] in ("sme", "corporate"):
                        with st.expander("Company / Registry Details", expanded=False):
                            _render_company_information(app.get("applicant_data", {}))

                    # Show inline result from session state (just ran)
                    fresh = st.session_state.get(f"result_{app['id']}")
                    if fresh and "error" in fresh:
                        st.error(f"Workflow error: {fresh['error']}")

                    # Show decision from DB
                    if decision:
                        o_icon = OUTCOME_ICON.get(decision["outcome"], "❓")

                        # KYC Report card
                        st.markdown("---")
                        st.markdown(f"### {o_icon} KYC Decision: `{decision['outcome']}`")

                        m1, m2, m3, m4 = st.columns(4)
                        m1.metric("Risk Score", f"{decision['risk_score']}/100",
                                  delta=decision["risk_band"].replace("_", " "),
                                  delta_color="inverse")
                        m2.metric("Confidence", f"{decision['confidence_score']}%")
                        m3.metric("Human Review", "Required" if decision["human_review_required"] else "Not required")
                        m4.metric("KYC Refresh", f"{decision['kyc_review_period_years']} year(s)")
                        st.caption(
                            f"Next KYC review due: {decision['next_kyc_review_due_display']} "
                            f"({decision['kyc_review_time_remaining']})"
                        )

                        # Flags
                        flags = []
                        if decision["sanctions_hit"]: flags.append("🚨 Sanctions Hit")
                        if decision["pep_hit"]: flags.append("⚠️ PEP Match")
                        if decision["adverse_media_hit"]: flags.append("📰 Adverse Media")
                        if decision["missing_documents"]: flags.append(f"📄 Missing Docs: {', '.join(decision['missing_documents'])}")
                        if flags:
                            st.error("  |  ".join(flags))

                        # Reasons
                        if decision["reasons"]:
                            st.markdown("**Decision Reasons:**")
                            for r in decision["reasons"]:
                                st.markdown(f"- {r}")

                        # Triggered rules
                        if decision["triggered_rules"]:
                            with st.expander("Triggered Rules"):
                                for rule in decision["triggered_rules"]:
                                    st.code(rule)

                        if decision["evidence_references"]:
                            with st.expander("Evidence / Regulatory Findings"):
                                for ref in decision["evidence_references"]:
                                    st.write(f"• {ref}")

                        # AI Summary
                        if decision["ai_summary"]:
                            st.info(f"🤖 **AI Summary:** {decision['ai_summary']}")

                    elif app["status"] in ("pending", "incomplete"):
                        st.caption("No decision yet — click ▶ Run KYC to process.")


# ── NEW APPLICATION ───────────────────────────────────────────────────────────
elif page == "New Application":
    st.header("Submit New Application")

    app_type = st.selectbox("Application Type", ["retail", "sme", "corporate"])

    with st.form("new_app_form"):
        st.subheader("Applicant Details")

        if app_type == "retail":
            col1, col2 = st.columns(2)
            first_name = col1.text_input("First Name")
            last_name = col2.text_input("Last Name")
            dob = st.text_input("Date of Birth (YYYY-MM-DD)")
            st.caption("Use ISO country codes, e.g. `DE`, `GB`, `US`.")

            col3, col4 = st.columns(2)
            nationalities_raw = col3.text_input(
                "Current Nationalities (comma-separated ISO codes)",
                placeholder="DE, GB",
            )
            former_nationalities_raw = col4.text_input(
                "Former Nationalities (comma-separated ISO codes)",
                placeholder="US",
            )

            col5, col6 = st.columns(2)
            tax_residencies_raw = col5.text_input(
                "Tax Residencies (comma-separated ISO codes)",
                placeholder="DE",
            )
            place_of_birth_country = col6.text_input(
                "Country of Birth (ISO code)",
                placeholder="DE",
            )

            address = st.text_input("Residential Address")
            postcode = st.text_input("Postcode")
            contact1, contact2 = st.columns(2)
            email_address = contact1.text_input("Email Address")
            phone_number = contact2.text_input("Phone Number")
            purpose_of_account = st.selectbox("Purpose of Account", ACCOUNT_PURPOSE_OPTIONS)
            onboarding_channel = st.selectbox("Onboarding Channel", ONBOARDING_CHANNEL_OPTIONS)
            if purpose_of_account == "Other":
                purpose_of_account_other = st.text_input("Purpose Details")
            else:
                purpose_of_account_other = ""

            st.markdown("**Identification**")
            col7, col8, col9 = st.columns(3)
            id_type = col7.selectbox("ID Type", ["passport", "national_id"])
            id_country = col8.text_input("ID Issuing Country (ISO code)", placeholder="DE")
            id_number = col9.text_input("ID Number")
            tax_identification_number = st.text_input("Tax Identification Number (optional)")

            st.markdown("**PEP Declaration**")
            pep_self_declared = st.checkbox(
                "Applicant is a current or former PEP / holds a qualifying public function",
                help="You can also fill the fields below directly; if you provide a PEP role or country, the declaration will be treated as active.",
            )
            col10, col11 = st.columns(2)
            pep_status = col10.selectbox(
                "PEP Status",
                ["current", "former"],
            )
            pep_country = col11.text_input(
                "PEP Country (ISO code)",
                placeholder="DE",
            )
            pep_roles = st.multiselect(
                "PEP Function",
                PEP_PUBLIC_FUNCTION_ROLES,
                help=(
                    "Examples include heads of state/government, ministers, parliament members, "
                    "senior judges or senior state authorities, ambassadors, and state-owned enterprise executives."
                ),
            )

            st.markdown("**Tax Reporting Self-Certification**")
            col12, col13 = st.columns(2)
            fatca_form_type = col12.selectbox("FATCA Form Provided", ["none", "W-8BEN", "W-9"])
            fatca_form_completed = col13.checkbox("FATCA form completed", value=False)
            crs_self_certification_completed = st.checkbox(
                "CRS self-certification completed",
                value=False,
            )

        elif app_type in ("sme", "corporate"):
            company_name = st.text_input("Company Legal Name")
            reg_number = st.text_input("Registration Number")
            country_inc = st.text_input("Country of Incorporation (ISO code)")
            business_address = st.text_input("Business Address")
            business_postcode = st.text_input("Business Postcode")
            industry_type = st.text_input("Industry Type")
            st.caption(
                "For business onboarding, use employee count and annual turnover / revenue "
                "in EUR equivalent. This supports an SME size classification aligned to EU banking practice."
            )
            corp_col_1, corp_col_2 = st.columns(2)
            employee_count = corp_col_1.number_input(
                "Number of Employees",
                min_value=0,
                step=1,
                value=0,
            )
            annual_turnover_eur = corp_col_2.number_input(
                "Annual Turnover / Revenue (EUR equivalent)",
                min_value=0.0,
                step=1000.0,
                value=0.0,
                format="%.2f",
            )
            with st.expander("Registry and Governance Details", expanded=True):
                trade_registry_record = st.text_area(
                    "Trade Registry Record / Extract Details",
                    placeholder="Registry office, extract reference, registered seat, entry date...",
                )
                gov_col_1, gov_col_2 = st.columns(2)
                responsible_manager_name = gov_col_1.text_input("Responsible Manager")
                responsible_manager_title = gov_col_2.text_input("Responsible Manager Title")
                st.caption(
                    "Shareholders: one entry per line in the format "
                    "`Name | Ownership % | Jurisdiction | Corporate Y/N`."
                )
                shareholders_raw = st.text_area(
                    "Shareholders",
                    placeholder=(
                        "Ersa Holdings GmbH | 60 | DE | Y\n"
                        "Mert Yilmaz | 40 | TR | N"
                    ),
                )
                st.caption(
                    "Authorized signatories: one entry per line in the format "
                    "`Name | Title | Signing Rule`."
                )
                authorized_signatories_raw = st.text_area(
                    "Authorized Signatories",
                    placeholder=(
                        "Anna Becker | Managing Director | sole\n"
                        "Lukas Braun | CFO | joint"
                    ),
                )

        st.markdown("**Submission Details**")
        col_sub_1, col_sub_2 = st.columns(2)
        branch_code = col_sub_1.text_input("Bank Branch Code")
        teller_id = col_sub_2.text_input("Teller / Creator ID")

        submitted = st.form_submit_button("Submit Application")

    if submitted:
        if app_type == "retail":
            if not first_name or not last_name:
                st.error("First and last name are required.")
            elif not branch_code or not teller_id:
                st.error("Branch code and teller ID are required.")
            else:
                nationalities = _parse_csv_list(nationalities_raw)
                former_nationalities = _parse_csv_list(former_nationalities_raw)
                tax_residencies = _parse_csv_list(tax_residencies_raw)
                account_purpose = purpose_of_account_other.strip() if purpose_of_account == "Other" else purpose_of_account
                effective_pep_declared = pep_self_declared or bool(pep_roles) or bool(pep_country.strip())
                applicant_data = {
                    "first_name": first_name,
                    "last_name": last_name,
                    "full_name": f"{first_name} {last_name}",
                    "date_of_birth": dob,
                    "email_address": email_address.strip(),
                    "phone_number": phone_number.strip(),
                    "nationality": _first_or_empty(nationalities),
                    "nationalities": nationalities,
                    "former_nationalities": former_nationalities,
                    "tax_residency": _first_or_empty(tax_residencies),
                    "tax_residencies": tax_residencies,
                    "place_of_birth_country": place_of_birth_country.strip().upper(),
                    "residential_address": address,
                    "address": address,
                    "postcode": postcode,
                    "purpose_of_account": account_purpose,
                    "onboarding_channel": onboarding_channel,
                    "identification_type": id_type,
                    "identification_number": id_number,
                    "national_id_country": id_country.strip().upper(),
                    "tax_identification_number": tax_identification_number.strip(),
                    "pep_self_declared": effective_pep_declared,
                    "pep_status": pep_status,
                    "pep_country": pep_country.strip().upper(),
                    "pep_roles": pep_roles,
                    "fatca_form_type": fatca_form_type,
                    "fatca_form_completed": fatca_form_completed,
                    "crs_self_certification_completed": crs_self_certification_completed,
                    "branch_code": branch_code.strip().upper(),
                    "teller_id": teller_id.strip(),
                }
                with st.spinner("Submitting..."):
                    app_id = run_async(_submit_application("retail", applicant_data, teller_id.strip()))
                st.success(f"Application submitted. Running KYC...")
                with st.spinner("Running KYC workflow..."):
                    try:
                        run_async(_run_workflow(app_id, teller_id.strip()))
                        st.success("KYC complete. Check the Dashboard for results.")
                    except Exception as e:
                        st.error(f"Workflow error: {e}")
        else:
            if not company_name:
                st.error("Company name is required.")
            elif not branch_code or not teller_id:
                st.error("Branch code and teller ID are required.")
            else:
                size_profile = classify_enterprise_size(employee_count, annual_turnover_eur)
                shareholders = _parse_shareholder_lines(shareholders_raw)
                authorized_signatories = _parse_signatory_lines(authorized_signatories_raw)
                applicant_data = {
                    "company_legal_name": company_name,
                    "registration_number": reg_number,
                    "country_of_incorporation": country_inc,
                    "business_address": business_address,
                    "business_postcode": business_postcode,
                    "industry_type": industry_type.strip(),
                    "employee_count": int(employee_count),
                    "annual_turnover_eur": float(annual_turnover_eur),
                    "enterprise_size_classification": size_profile["classification"],
                    "enterprise_size_standard": size_profile["standard"],
                    "enterprise_size_notes": size_profile["notes"],
                    "trade_registry_record": trade_registry_record.strip(),
                    "responsible_manager": {
                        "name": responsible_manager_name.strip(),
                        "title": responsible_manager_title.strip(),
                    },
                    "shareholders": shareholders,
                    "authorized_signatories": authorized_signatories,
                    "beneficial_owners": shareholders,
                    "branch_code": branch_code.strip().upper(),
                    "teller_id": teller_id.strip(),
                }
                with st.spinner("Submitting..."):
                    app_id = run_async(_submit_application(app_type, applicant_data, teller_id.strip()))
                st.success("Application submitted. Running KYC...")
                with st.spinner("Running KYC workflow..."):
                    try:
                        run_async(_run_workflow(app_id, teller_id.strip()))
                        st.success("KYC complete. Check the Dashboard for results.")
                    except Exception as e:
                        st.error(f"Workflow error: {e}")

# ── REVIEW QUEUE ──────────────────────────────────────────────────────────────
elif page == "Review Queue":
    st.header("Human Review Queue")

    apps = run_async(_list_applications())
    review_apps = [a for a in apps if a["status"] == "review"]

    if not review_apps:
        st.success("No cases pending human review.")
    else:
        st.warning(f"{len(review_apps)} case(s) require human review")
        for app in review_apps:
            with st.expander(f"🔍 {app['reference']} — {app['name']} ({app['type'].upper()})"):
                if app["type"] in ("sme", "corporate"):
                    with st.expander("Company / Registry Details", expanded=False):
                        _render_company_information(app.get("applicant_data", {}))
                decision = run_async(_get_decision(app["id"]))
                if decision:
                    col1, col2, col3, col4 = st.columns(4)
                    col1.metric("Risk Score", f"{decision['risk_score']}/100")
                    col2.metric("Confidence", f"{decision['confidence_score']}%")
                    col3.metric("Outcome", decision["outcome"])
                    col4.metric("KYC Refresh", f"{decision['kyc_review_period_years']} year(s)")
                    st.caption(
                        f"Next KYC review due: {decision['next_kyc_review_due_display']} "
                        f"({decision['kyc_review_time_remaining']})"
                    )

                    if decision["reasons"]:
                        st.write("**Flagged reasons:**")
                        for r in decision["reasons"]:
                            st.write(f"  • {r}")

                    if decision["ai_summary"]:
                        st.info(decision["ai_summary"])
                    if decision["evidence_references"]:
                        with st.expander("Evidence / Regulatory Findings"):
                            for ref in decision["evidence_references"]:
                                st.write(f"• {ref}")
                else:
                    st.write("No decision data available.")
