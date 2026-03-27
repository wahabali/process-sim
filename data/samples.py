"""
Deterministic sample event log generator for process-sim demos.
Produces realistic SAP-style event logs for P2P, O2C, and H2R processes.
"""
import pandas as pd
import numpy as np
from datetime import datetime, timedelta


def _next_business_datetime(dt: datetime, hours: float) -> datetime:
    """Advance a datetime by `hours` of business time (Mon–Fri, 08:00–18:00)."""
    remaining = hours
    current = dt
    while remaining > 0:
        if current.weekday() >= 5:  # weekend
            current += timedelta(days=1)
            current = current.replace(hour=8, minute=0, second=0)
            continue
        end_of_day = current.replace(hour=18, minute=0, second=0)
        available = (end_of_day - current).total_seconds() / 3600
        if remaining <= available:
            current += timedelta(hours=remaining)
            remaining = 0
        else:
            remaining -= available
            current += timedelta(days=1)
            current = current.replace(hour=8, minute=0, second=0)
            if current.weekday() >= 5:
                days_ahead = 7 - current.weekday()
                current += timedelta(days=days_ahead)
    return current


def generate_p2p_log(n_cases: int = 150, seed: int = 42) -> pd.DataFrame:
    """Purchase-to-Pay process event log. Bottleneck: Invoice Approval (3-way match)."""
    rng = np.random.default_rng(seed)
    start_date = datetime(2025, 1, 6, 9, 0)  # first Monday of January 2025
    resources = {
        "Create Purchase Requisition": ["Requester_A", "Requester_B", "Requester_C", "Requester_D"],
        "Approve Purchase Requisition": ["Manager_A", "Manager_B"],
        "Create Purchase Order": ["Buyer_A", "Buyer_B"],
        "Send PO to Vendor": ["Buyer_A", "Buyer_B"],
        "Receive Goods": ["Warehouse_A", "Warehouse_B", "Warehouse_C"],
        "Post Goods Receipt": ["Warehouse_A", "Warehouse_B"],
        "Receive Invoice": ["AP_Clerk_A", "AP_Clerk_B"],
        "3-Way Match": ["AP_Clerk_A", "AP_Clerk_B"],
        "Resolve Invoice Discrepancy": ["AP_Clerk_A", "AP_Clerk_B", "Manager_A"],
        "Approve Invoice": ["Manager_A", "Manager_B"],
        "Execute Payment": ["Treasury_A"],
    }

    rows = []
    for i in range(n_cases):
        case_id = f"P2P-{2025001 + i}"
        ts = start_date + timedelta(hours=float(rng.uniform(0, 60 * 24)))

        # Step 1: Create PR
        resource = rng.choice(resources["Create Purchase Requisition"])
        rows.append((case_id, "Create Purchase Requisition", ts, resource, 0.0))

        # Step 2: Approve PR (1–3 business days)
        ts = _next_business_datetime(ts, float(rng.uniform(8, 24)))
        resource = rng.choice(resources["Approve Purchase Requisition"])
        rows.append((case_id, "Approve Purchase Requisition", ts, resource, 0.0))

        # Step 3: Create PO (same or next day)
        ts = _next_business_datetime(ts, float(rng.uniform(1, 8)))
        resource = rng.choice(resources["Create Purchase Order"])
        rows.append((case_id, "Create Purchase Order", ts, resource, 0.0))

        # Step 4: Send PO to Vendor (within the hour)
        ts = _next_business_datetime(ts, float(rng.uniform(0.5, 2)))
        resource = rng.choice(resources["Send PO to Vendor"])
        rows.append((case_id, "Send PO to Vendor", ts, resource, 0.0))

        # Step 5: Receive Goods (5–20 business days — high variance)
        ts = _next_business_datetime(ts, float(rng.uniform(40, 160)))
        resource = rng.choice(resources["Receive Goods"])
        rows.append((case_id, "Receive Goods", ts, resource, 0.0))

        # Step 6: Post Goods Receipt (same day)
        ts = _next_business_datetime(ts, float(rng.uniform(0.5, 4)))
        resource = rng.choice(resources["Post Goods Receipt"])
        rows.append((case_id, "Post Goods Receipt", ts, resource, 0.0))

        # Step 7: Receive Invoice (1–3 days)
        ts = _next_business_datetime(ts, float(rng.uniform(8, 24)))
        resource = rng.choice(resources["Receive Invoice"])
        rows.append((case_id, "Receive Invoice", ts, resource, 0.0))

        # Step 8: 3-Way Match (1–2 days — KEY BOTTLENECK)
        ts = _next_business_datetime(ts, float(rng.uniform(8, 48)))
        resource = rng.choice(resources["3-Way Match"])
        rows.append((case_id, "3-Way Match", ts, resource, 0.0))

        # 25% chance of invoice discrepancy → rework
        if rng.random() < 0.25:
            ts = _next_business_datetime(ts, float(rng.uniform(16, 72)))
            resource = rng.choice(resources["Resolve Invoice Discrepancy"])
            rows.append((case_id, "Resolve Invoice Discrepancy", ts, resource, 0.0))
            # Re-match
            ts = _next_business_datetime(ts, float(rng.uniform(4, 16)))
            resource = rng.choice(resources["3-Way Match"])
            rows.append((case_id, "3-Way Match", ts, resource, 0.0))

        # Step 9: Approve Invoice (2–4 days — BIGGEST BOTTLENECK)
        ts = _next_business_datetime(ts, float(rng.uniform(16, 72)))
        resource = rng.choice(resources["Approve Invoice"])
        rows.append((case_id, "Approve Invoice", ts, resource, 0.0))

        # Step 10: Execute Payment (3–7 days)
        ts = _next_business_datetime(ts, float(rng.uniform(24, 56)))
        resource = rng.choice(resources["Execute Payment"])
        rows.append((case_id, "Execute Payment", ts, resource, 0.0))

    df = pd.DataFrame(rows, columns=["case_id", "activity", "timestamp", "resource", "cost"])
    df["timestamp"] = pd.to_datetime(df["timestamp"])
    return df.sort_values(["case_id", "timestamp"]).reset_index(drop=True)


def generate_o2c_log(n_cases: int = 120, seed: int = 99) -> pd.DataFrame:
    """Order-to-Cash process event log. Bottleneck: Credit Check + Billing."""
    rng = np.random.default_rng(seed)
    start_date = datetime(2025, 1, 6, 9, 0)
    resources = {
        "Create Sales Order": ["Sales_A", "Sales_B", "Sales_C"],
        "Credit Check": ["Credit_Analyst_A", "Credit_Analyst_B"],
        "Pick & Pack": ["Warehouse_A", "Warehouse_B", "Warehouse_C"],
        "Goods Issue": ["Warehouse_A", "Warehouse_B"],
        "Ship Goods": ["Logistics_A", "Logistics_B"],
        "Create Invoice": ["Billing_A", "Billing_B"],
        "Send Invoice to Customer": ["Billing_A", "Billing_B"],
        "Post Customer Payment": ["AR_Clerk_A", "AR_Clerk_B"],
        "Reconcile Account": ["AR_Clerk_A"],
    }

    rows = []
    for i in range(n_cases):
        case_id = f"O2C-{2025001 + i}"
        ts = start_date + timedelta(hours=float(rng.uniform(0, 60 * 24)))

        rows.append((case_id, "Create Sales Order", ts, rng.choice(resources["Create Sales Order"]), 0.0))

        # Credit check (same day for 70%, next day for 30%)
        ts = _next_business_datetime(ts, float(rng.uniform(1, 16)))
        rows.append((case_id, "Credit Check", ts, rng.choice(resources["Credit Check"]), 0.0))

        # 10% credit hold → delay
        if rng.random() < 0.10:
            ts = _next_business_datetime(ts, float(rng.uniform(24, 48)))

        # Pick & Pack (1–3 days)
        ts = _next_business_datetime(ts, float(rng.uniform(8, 24)))
        rows.append((case_id, "Pick & Pack", ts, rng.choice(resources["Pick & Pack"]), 0.0))

        ts = _next_business_datetime(ts, float(rng.uniform(1, 4)))
        rows.append((case_id, "Goods Issue", ts, rng.choice(resources["Goods Issue"]), 0.0))

        # Ship (1–5 days)
        ts = _next_business_datetime(ts, float(rng.uniform(8, 40)))
        rows.append((case_id, "Ship Goods", ts, rng.choice(resources["Ship Goods"]), 0.0))

        # Create Invoice (1–2 days after shipment — BOTTLENECK)
        ts = _next_business_datetime(ts, float(rng.uniform(8, 32)))
        rows.append((case_id, "Create Invoice", ts, rng.choice(resources["Create Invoice"]), 0.0))

        ts = _next_business_datetime(ts, float(rng.uniform(1, 4)))
        rows.append((case_id, "Send Invoice to Customer", ts, rng.choice(resources["Send Invoice to Customer"]), 0.0))

        # Customer payment (15–45 days)
        ts = _next_business_datetime(ts, float(rng.uniform(120, 360)))
        rows.append((case_id, "Post Customer Payment", ts, rng.choice(resources["Post Customer Payment"]), 0.0))

        ts = _next_business_datetime(ts, float(rng.uniform(1, 8)))
        rows.append((case_id, "Reconcile Account", ts, rng.choice(resources["Reconcile Account"]), 0.0))

    df = pd.DataFrame(rows, columns=["case_id", "activity", "timestamp", "resource", "cost"])
    df["timestamp"] = pd.to_datetime(df["timestamp"])
    return df.sort_values(["case_id", "timestamp"]).reset_index(drop=True)


def generate_h2r_log(n_cases: int = 80, seed: int = 7) -> pd.DataFrame:
    """Hire-to-Retire process event log. Bottleneck: Interview rounds + system provisioning."""
    rng = np.random.default_rng(seed)
    start_date = datetime(2025, 1, 6, 9, 0)
    resources = {
        "Submit Job Request": ["Hiring_Manager_A", "Hiring_Manager_B", "Hiring_Manager_C"],
        "Approve Job Request": ["HR_Director"],
        "Post Job Opening": ["Recruiter_A", "Recruiter_B"],
        "Screen Candidates": ["Recruiter_A", "Recruiter_B"],
        "Schedule Interviews": ["Recruiter_A", "Recruiter_B"],
        "Conduct Interviews": ["Hiring_Manager_A", "Hiring_Manager_B", "Interviewer_A"],
        "Make Offer": ["HR_Director", "Hiring_Manager_A"],
        "Offer Accepted": ["Recruiter_A"],
        "Onboarding": ["HR_Coordinator_A", "HR_Coordinator_B"],
        "System Access Provisioning": ["IT_Admin_A", "IT_Admin_B"],
        "Employee Active": ["HR_Coordinator_A"],
    }

    rows = []
    for i in range(n_cases):
        case_id = f"H2R-{2025001 + i}"
        ts = start_date + timedelta(hours=float(rng.uniform(0, 60 * 24)))

        rows.append((case_id, "Submit Job Request", ts, rng.choice(resources["Submit Job Request"]), 0.0))

        ts = _next_business_datetime(ts, float(rng.uniform(8, 24)))
        rows.append((case_id, "Approve Job Request", ts, rng.choice(resources["Approve Job Request"]), 0.0))

        ts = _next_business_datetime(ts, float(rng.uniform(8, 24)))
        rows.append((case_id, "Post Job Opening", ts, rng.choice(resources["Post Job Opening"]), 0.0))

        # Screening (5–15 business days)
        ts = _next_business_datetime(ts, float(rng.uniform(40, 120)))
        rows.append((case_id, "Screen Candidates", ts, rng.choice(resources["Screen Candidates"]), 0.0))

        ts = _next_business_datetime(ts, float(rng.uniform(8, 24)))
        rows.append((case_id, "Schedule Interviews", ts, rng.choice(resources["Schedule Interviews"]), 0.0))

        # Interview rounds (1–3 rounds, 3–7 days each — BOTTLENECK)
        n_rounds = int(rng.choice([1, 2, 3], p=[0.2, 0.5, 0.3]))
        for _ in range(n_rounds):
            ts = _next_business_datetime(ts, float(rng.uniform(24, 56)))
            rows.append((case_id, "Conduct Interviews", ts, rng.choice(resources["Conduct Interviews"]), 0.0))

        ts = _next_business_datetime(ts, float(rng.uniform(8, 32)))
        rows.append((case_id, "Make Offer", ts, rng.choice(resources["Make Offer"]), 0.0))

        ts = _next_business_datetime(ts, float(rng.uniform(16, 48)))
        rows.append((case_id, "Offer Accepted", ts, rng.choice(resources["Offer Accepted"]), 0.0))

        ts = _next_business_datetime(ts, float(rng.uniform(80, 160)))
        rows.append((case_id, "Onboarding", ts, rng.choice(resources["Onboarding"]), 0.0))

        # System provisioning — BIGGEST BOTTLENECK (2–8 days)
        ts = _next_business_datetime(ts, float(rng.uniform(16, 64)))
        rows.append((case_id, "System Access Provisioning", ts, rng.choice(resources["System Access Provisioning"]), 0.0))

        ts = _next_business_datetime(ts, float(rng.uniform(1, 8)))
        rows.append((case_id, "Employee Active", ts, rng.choice(resources["Employee Active"]), 0.0))

    df = pd.DataFrame(rows, columns=["case_id", "activity", "timestamp", "resource", "cost"])
    df["timestamp"] = pd.to_datetime(df["timestamp"])
    return df.sort_values(["case_id", "timestamp"]).reset_index(drop=True)


SAMPLE_DATASETS = {
    "Purchase-to-Pay (P2P)": generate_p2p_log,
    "Order-to-Cash (O2C)": generate_o2c_log,
    "Hire-to-Retire (H2R)": generate_h2r_log,
}

SAMPLE_DESCRIPTIONS = {
    "Purchase-to-Pay (P2P)": "150 cases · 10 activities · Key bottleneck: Invoice Approval",
    "Order-to-Cash (O2C)": "120 cases · 9 activities · Key bottleneck: Customer Payment cycle",
    "Hire-to-Retire (H2R)": "80 cases · 11 activities · Key bottleneck: Interview rounds + IT provisioning",
}
