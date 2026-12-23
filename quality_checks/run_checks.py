
from pathlib import Path
import csv
from collections import Counter, defaultdict

BASE_DIR = Path(__file__).resolve().parent.parent
KESTREL_DIR = BASE_DIR / "data" / "kestrel"
BLUE_HERON_DIR = BASE_DIR / "data" / "blue_heron"

# Provisional threshold: confirm with project requirements/team.
APPROVAL_LIMIT_USD = 10000


def read_company_csv(company_dir, filename):
    file_path = company_dir / filename

    with open(file_path, "r", encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file))


def read_kestrel_csv(filename):
    return read_company_csv(KESTREL_DIR, filename)


# --------------------------------------------------
# KESTREL SUPPLY CO. CHECKS
# --------------------------------------------------

def check_duplicate_payments():
    payments = read_kestrel_csv("payments.csv")

    counts = Counter(
        (r["invoice_id"], r["vendor_id"], r["amount_usd"])
        for r in payments
    )

    duplicate_groups = [key for key, count in counts.items() if count > 1]
    duplicate_rows = sum(counts[key] for key in duplicate_groups)

    print("\n1. KESTREL - DUPLICATE PAYMENTS")
    print("Duplicate groups:", len(duplicate_groups))
    print("Rows involved:", duplicate_rows)

    result = len(duplicate_groups) == 6 and duplicate_rows == 12
    print("RESULT:", "PASS" if result else "FAIL")


def check_unknown_vendors():
    vendors = read_kestrel_csv("vendors.csv")
    payments = read_kestrel_csv("payments.csv")

    valid_vendor_ids = {r["vendor_id"] for r in vendors}
    unknown = [r for r in payments if r["vendor_id"] not in valid_vendor_ids]

    print("\n2. KESTREL - PAYMENTS TO UNKNOWN VENDORS")
    print("Unknown vendor payments:", len(unknown))

    result = len(unknown) == 3
    print("RESULT:", "PASS" if result else "FAIL")


def check_same_person_approval():
    invoices = read_kestrel_csv("invoices.csv")

    issues = [
        r for r in invoices
        if r["entered_by"] == r["approved_by"]
    ]

    print("\n3. KESTREL - SAME PERSON ENTERED AND APPROVED")
    print("Problem invoices:", len(issues))

    result = len(issues) == 9
    print("RESULT:", "PASS" if result else "FAIL")


def check_payment_before_approval():
    payments = read_kestrel_csv("payments.csv")

    issues = [
        r for r in payments
        if r["payment_date"] < r["approval_date"]
    ]

    print("\n4. KESTREL - PAYMENT BEFORE APPROVAL")
    print("Problem payments:", len(issues))

    result = len(issues) == 7
    print("RESULT:", "PASS" if result else "FAIL")


def check_payment_invoice_relationships():
    invoices = read_kestrel_csv("invoices.csv")
    payments = read_kestrel_csv("payments.csv")

    invoice_map = {row["invoice_id"]: row for row in invoices}

    invalid_refs = [
        row for row in payments
        if row["invoice_id"] not in invoice_map
    ]

    amount_mismatches = [
        row for row in payments
        if row["invoice_id"] in invoice_map
        and row["amount_usd"] != invoice_map[row["invoice_id"]]["amount_usd"]
    ]

    vendor_mismatches = [
        row for row in payments
        if row["invoice_id"] in invoice_map
        and row["vendor_id"] != invoice_map[row["invoice_id"]]["vendor_id"]
    ]

    payment_counts = Counter(row["invoice_id"] for row in payments)

    paid_more_than_once = sum(
        1 for count in payment_counts.values() if count > 1
    )

    unpaid_invoices = sum(
        1 for invoice_id in invoice_map
        if payment_counts[invoice_id] == 0
    )

    print("\n5. KESTREL - PAYMENT AND INVOICE RELATIONSHIPS")
    print("Invalid invoice references:", len(invalid_refs))
    print("Amount mismatches:", len(amount_mismatches))
    print("Vendor mismatches (intentional):", len(vendor_mismatches))
    print("Invoices paid more than once:", paid_more_than_once)
    print("Unpaid invoices:", unpaid_invoices)

    result = (
        len(invalid_refs) == 0
        and len(amount_mismatches) == 0
        and len(vendor_mismatches) == 3
        and paid_more_than_once == 6
        and unpaid_invoices == 106
    )

    print("RESULT:", "PASS" if result else "FAIL")

def check_kestrel_invoice_po_relationships():
    invoices = read_kestrel_csv("invoices.csv")
    orders = read_kestrel_csv("purchase_orders.csv")

    order_map = {row["po_id"]: row for row in orders}

    invalid_po_refs = [
        row for row in invoices
        if row["po_id"] not in order_map
    ]

    vendor_mismatches = [
        row for row in invoices
        if row["po_id"] in order_map
        and row["vendor_id"] != order_map[row["po_id"]]["vendor_id"]
    ]

    amount_mismatches = [
        row for row in invoices
        if row["po_id"] in order_map
        and row["amount_usd"] != order_map[row["po_id"]]["amount_usd"]
    ]

    date_mismatches = [
        row for row in invoices
        if row["po_id"] in order_map
        and row["invoice_date"] < order_map[row["po_id"]]["order_date"]
    ]

    invalid_date_range = [
        row for row in invoices
        if not ("2026-01-01" <= row["invoice_date"] <= "2026-06-30")
    ]

    print("\n8. KESTREL - INVOICE AND PURCHASE ORDER RELATIONSHIPS")
    print("Total invoices:", len(invoices))
    print("Invalid PO references:", len(invalid_po_refs))
    print("Vendor mismatches:", len(vendor_mismatches))
    print("Amount mismatches:", len(amount_mismatches))
    print("Invoice before PO date:", len(date_mismatches))
    print("Invoices outside Jan-Jun 2026:", len(invalid_date_range))

    result = (
        len(invoices) == 2400
        and len(invalid_po_refs) == 0
        and len(vendor_mismatches) == 0
        and len(amount_mismatches) == 0
        and len(date_mismatches) == 0
        and len(invalid_date_range) == 0
    )

    print("RESULT:", "PASS" if result else "FAIL")


def check_split_purchases():
    orders = read_kestrel_csv("purchase_orders.csv")
    groups = defaultdict(list)

    for row in orders:
        key = (row["vendor_id"], row["order_date"])
        groups[key].append(row)

    issues = []

    for key, rows in groups.items():
        amounts = [float(r["amount_usd"]) for r in rows]
        total = sum(amounts)

        if (
            len(rows) > 1
            and all(amount <= APPROVAL_LIMIT_USD for amount in amounts)
            and total > APPROVAL_LIMIT_USD
        ):
            issues.append((key, total))

    print("\n6. KESTREL - SPLIT PURCHASES")
    print("Approval threshold (provisional):", APPROVAL_LIMIT_USD)
    print("Potential split purchase groups:", len(issues))

    result = len(issues) == 4
    print("RESULT:", "PASS" if result else "FAIL")


def check_terminated_employee_access():
    leavers = read_kestrel_csv("hr_leavers.csv")
    access_records = read_kestrel_csv("system_access.csv")

    leaver_ids = {
        row["employee_id"]
        for row in leavers
    }

    active_access = [
        row for row in access_records
        if row["employee_id"] in leaver_ids
        and row["access_status"] == "Active"
    ]

    active_leaver_ids = sorted({
        row["employee_id"]
        for row in active_access
    })

    print("\n7. KESTREL - TERMINATED EMPLOYEES WITH ACTIVE ACCESS")
    print("Total HR leavers:", len(leavers))
    print("Total system access records:", len(access_records))
    print("Active access records for leavers:", len(active_access))
    print("Unique leavers with active access:", len(active_leaver_ids))
    print("Employees with active access:", active_leaver_ids)

    result = (
        len(leavers) == 40
        and len(access_records) == 600
        and len(active_leaver_ids) == 5
    )

    print("RESULT:", "PASS" if result else "FAIL")


# --------------------------------------------------
# BLUE HERON CLINICS CHECKS
# --------------------------------------------------

def check_blue_heron_relationships():
    vendors = read_company_csv(BLUE_HERON_DIR, "vendors.csv")
    employees = read_company_csv(BLUE_HERON_DIR, "employees.csv")
    orders = read_company_csv(BLUE_HERON_DIR, "purchase_orders.csv")
    invoices = read_company_csv(BLUE_HERON_DIR, "invoices.csv")
    payments = read_company_csv(BLUE_HERON_DIR, "payments.csv")
    access_records = read_company_csv(BLUE_HERON_DIR, "access_records.csv")

    vendor_ids = {row["vendor_id"] for row in vendors}
    employee_ids = {row["employee_id"] for row in employees}
    order_map = {row["po_id"]: row for row in orders}
    invoice_map = {row["invoice_id"]: row for row in invoices}

    # Vendor references in purchase orders and invoices
    invalid_po_vendors = [
        row for row in orders
        if row["vendor_id"] not in vendor_ids
    ]

    invalid_invoice_vendors = [
        row for row in invoices
        if row["vendor_id"] not in vendor_ids
    ]

    # Employee references and approval separation
    invalid_employee_refs = [
        row for row in invoices
        if row["entered_by"] not in employee_ids
        or row["approved_by"] not in employee_ids
    ]

    same_person_approvals = [
        row for row in invoices
        if row["entered_by"] == row["approved_by"]
    ]

    # Invoice to purchase order relationships
    invalid_po_refs = [
        row for row in invoices
        if row["po_id"] not in order_map
    ]

    invoice_po_vendor_mismatches = [
        row for row in invoices
        if row["po_id"] in order_map
        and row["vendor_id"] != order_map[row["po_id"]]["vendor_id"]
    ]

    invoice_po_amount_mismatches = [
        row for row in invoices
        if row["po_id"] in order_map
        and row["amount_usd"] != order_map[row["po_id"]]["amount_usd"]
    ]

    # Payment to invoice relationships
    invalid_payment_refs = [
        row for row in payments
        if row["invoice_id"] not in invoice_map
    ]

    payment_vendor_mismatches = [
        row for row in payments
        if row["invoice_id"] in invoice_map
        and row["vendor_id"] != invoice_map[row["invoice_id"]]["vendor_id"]
    ]

    payment_amount_mismatches = [
        row for row in payments
        if row["invoice_id"] in invoice_map
        and row["amount_usd"] != invoice_map[row["invoice_id"]]["amount_usd"]
    ]

    payment_before_approval = [
        row for row in payments
        if row["payment_date"] < row["approval_date"]
    ]

    # Access records must reference existing employees
    invalid_access_refs = [
        row for row in access_records
        if row["employee_id"] not in employee_ids
    ]

    # Primary-key uniqueness
    duplicate_primary_keys = {}

    datasets = {
        "vendors": (vendors, "vendor_id"),
        "employees": (employees, "employee_id"),
        "purchase_orders": (orders, "po_id"),
        "invoices": (invoices, "invoice_id"),
        "payments": (payments, "payment_id"),
        "access_records": (access_records, "access_id"),
    }

    for name, (rows, key) in datasets.items():
        counts = Counter(row[key] for row in rows)
        duplicate_primary_keys[name] = sum(
            1 for count in counts.values() if count > 1
        )

    print("\n8. BLUE HERON - DATA QUALITY AND RELATIONSHIPS")
    print("Vendors:", len(vendors))
    print("Employees:", len(employees))
    print("Purchase orders:", len(orders))
    print("Invoices:", len(invoices))
    print("Payments:", len(payments))
    print("Access records:", len(access_records))

    print("\nVendor references:")
    print("Invalid PO vendor references:", len(invalid_po_vendors))
    print("Invalid invoice vendor references:", len(invalid_invoice_vendors))

    print("\nEmployee references:")
    print("Invalid employee references:", len(invalid_employee_refs))
    print("Same-person approvals:", len(same_person_approvals))

    print("\nInvoice and PO relationships:")
    print("Invalid PO references:", len(invalid_po_refs))
    print("Vendor mismatches:", len(invoice_po_vendor_mismatches))
    print("Amount mismatches:", len(invoice_po_amount_mismatches))

    print("\nPayment and invoice relationships:")
    print("Invalid invoice references:", len(invalid_payment_refs))
    print("Vendor mismatches:", len(payment_vendor_mismatches))
    print("Amount mismatches:", len(payment_amount_mismatches))
    print("Payments before approval:", len(payment_before_approval))

    print("\nAccess references:")
    print("Invalid access employee references:", len(invalid_access_refs))

    print("\nDuplicate primary keys:")
    for name, count in duplicate_primary_keys.items():
        print(name + ":", count)

    all_duplicate_keys = sum(duplicate_primary_keys.values())

    result = (
        len(invalid_po_vendors) == 0
        and len(invalid_invoice_vendors) == 0
        and len(invalid_employee_refs) == 0
        and len(same_person_approvals) == 0
        and len(invalid_po_refs) == 0
        and len(invoice_po_vendor_mismatches) == 0
        and len(invoice_po_amount_mismatches) == 0
        and len(invalid_payment_refs) == 0
        and len(payment_vendor_mismatches) == 0
        and len(payment_amount_mismatches) == 0
        and len(payment_before_approval) == 0
        and len(invalid_access_refs) == 0
        and all_duplicate_keys == 0
    )

    print("\nBLUE HERON RESULT:", "PASS" if result else "FAIL")


# --------------------------------------------------
# MAIN
# --------------------------------------------------

if __name__ == "__main__":
    print("=" * 55)
    print("KESTREL SUPPLY CO. DATA QUALITY CHECKS")
    print("=" * 55)

    check_duplicate_payments()
    check_unknown_vendors()
    check_same_person_approval()
    check_payment_before_approval()
    check_payment_invoice_relationships()
    check_kestrel_invoice_po_relationships()
    check_split_purchases()
    check_terminated_employee_access()

    print("\n" + "=" * 55)
    print("BLUE HERON CLINICS DATA QUALITY CHECKS")
    print("=" * 55)

    check_blue_heron_relationships()
