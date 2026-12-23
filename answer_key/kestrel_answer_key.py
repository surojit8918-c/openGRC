from pathlib import Path
import csv
import json
from collections import defaultdict

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data" / "kestrel"

# Expected results are defined independently of generated CSV data.
APPROVAL_LIMIT_USD = 10000

EXPECTED = {
    "duplicate_payment_groups": 6,
    "unknown_vendor_payments": 3,
    "same_person_approvals": 9,
    "payments_before_approval": 7,
    "split_purchase_groups": 4,
    "invalid_invoice_references": 0,
    "amount_mismatches": 0,
    "vendor_mismatches": 3,
    "invoices_paid_more_than_once": 6,
    "unpaid_invoices": 106,
    "total_leavers": 40,
    "total_access_records": 600,
    "active_leavers": 5,
    "active_leaver_access_records": 20,
}

EXPECTED_ACTIVE_LEAVER_IDS = [
    "EMP001", "EMP002", "EMP003", "EMP004", "EMP005"
]


def read_csv(filename):
    with open(DATA_DIR / filename, "r", encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file))


def check_result(expected, actual):
    return "PASS" if expected == actual else "FAIL"


def build_answer_key():
    answer_key = {}

    payments = read_csv("payments.csv")
    invoices = read_csv("invoices.csv")
    vendors = read_csv("vendors.csv")
    orders = read_csv("purchase_orders.csv")

    # 1. Duplicate payments
    duplicate_groups = defaultdict(list)

    for row in payments:
        key = (
            row["invoice_id"],
            row["vendor_id"],
            row["payment_date"],
            row["amount_usd"],
            row["approval_date"]
        )
        duplicate_groups[key].append(row["payment_id"])

    duplicates = [
        {
            "payment_ids": ids,
            "invoice_id": key[0],
            "vendor_id": key[1],
            "amount_usd": key[4 - 1]
        }
        for key, ids in duplicate_groups.items()
        if len(ids) > 1
    ]

    answer_key["duplicate_payments"] = {
        "expected": EXPECTED["duplicate_payment_groups"],
        "actual": len(duplicates),
        "result": check_result(
            EXPECTED["duplicate_payment_groups"], len(duplicates)
        ),
        "records": duplicates
    }

    # 2. Unknown vendors
    valid_vendor_ids = {row["vendor_id"] for row in vendors}
    unknown = [
        row for row in payments
        if row["vendor_id"] not in valid_vendor_ids
    ]

    answer_key["unknown_vendor_payments"] = {
        "expected": EXPECTED["unknown_vendor_payments"],
        "actual": len(unknown),
        "result": check_result(
            EXPECTED["unknown_vendor_payments"], len(unknown)
        ),
        "payment_ids": [row["payment_id"] for row in unknown]
    }

    # 3. Same person entered and approved
    same_person = [
        row for row in invoices
        if row["entered_by"] == row["approved_by"]
    ]

    answer_key["same_person_approval"] = {
        "expected": EXPECTED["same_person_approvals"],
        "actual": len(same_person),
        "result": check_result(
            EXPECTED["same_person_approvals"], len(same_person)
        ),
        "invoice_ids": [row["invoice_id"] for row in same_person]
    }

    # 4. Payment before approval
    early_payments = [
        row for row in payments
        if row["payment_date"] < row["approval_date"]
    ]

    answer_key["payment_before_approval"] = {
        "expected": EXPECTED["payments_before_approval"],
        "actual": len(early_payments),
        "result": check_result(
            EXPECTED["payments_before_approval"], len(early_payments)
        ),
        "payment_ids": [row["payment_id"] for row in early_payments]
    }

    # 5. Split purchases: same vendor and same date
    split_groups = defaultdict(list)

    for row in orders:
        key = (row["vendor_id"], row["order_date"])
        split_groups[key].append(row)

    split_issues = []

    for key, rows in split_groups.items():
        amounts = [float(row["amount_usd"]) for row in rows]
        total = sum(amounts)

        if (
            len(rows) > 1
            and all(amount <= APPROVAL_LIMIT_USD for amount in amounts)
            and total > APPROVAL_LIMIT_USD
        ):
            split_issues.append({
                "vendor_id": key[0],
                "order_date": key[1],
                "purchase_order_ids": [row["po_id"] for row in rows],
                "combined_amount_usd": total
            })

    answer_key["split_purchases"] = {
        "expected": EXPECTED["split_purchase_groups"],
        "actual": len(split_issues),
        "provisional_approval_limit_usd": APPROVAL_LIMIT_USD,
        "result": check_result(
            EXPECTED["split_purchase_groups"], len(split_issues)
        ),
        "records": split_issues
    }

    # 6. Payment and invoice relationships
    invoice_lookup = {row["invoice_id"]: row for row in invoices}

    invalid_refs = [
        row for row in payments
        if row["invoice_id"] not in invoice_lookup
    ]

    amount_mismatches = []
    vendor_mismatches = []

    for payment in payments:
        invoice = invoice_lookup.get(payment["invoice_id"])

        if invoice is None:
            continue

        if float(payment["amount_usd"]) != float(invoice["amount_usd"]):
            amount_mismatches.append(payment["payment_id"])

        if payment["vendor_id"] != invoice["vendor_id"]:
            vendor_mismatches.append(payment["payment_id"])

    invoice_payment_counts = defaultdict(int)

    for payment in payments:
        invoice_payment_counts[payment["invoice_id"]] += 1

    paid_more_than_once = [
        invoice_id for invoice_id, count in invoice_payment_counts.items()
        if count > 1
    ]

    paid_invoice_ids = set(invoice_payment_counts)
    unpaid = [
        row["invoice_id"] for row in invoices
        if row["invoice_id"] not in paid_invoice_ids
    ]

    relationship_results = {
        "invalid_invoice_references": len(invalid_refs),
        "amount_mismatches": len(amount_mismatches),
        "vendor_mismatches": len(vendor_mismatches),
        "invoices_paid_more_than_once": len(paid_more_than_once),
        "unpaid_invoices": len(unpaid)
    }

    answer_key["payment_invoice_relationships"] = {
        "expected": {
            key: EXPECTED[key] for key in relationship_results
        },
        "actual": relationship_results,
        "result": (
            "PASS"
            if all(
                EXPECTED[key] == value
                for key, value in relationship_results.items()
            )
            else "FAIL"
        ),
        "invalid_reference_payment_ids": [
            row["payment_id"] for row in invalid_refs
        ],
        "amount_mismatch_payment_ids": amount_mismatches,
        "vendor_mismatch_payment_ids": vendor_mismatches,
        "unpaid_invoice_ids": unpaid
    }

    # 7. Terminated employees with active access
    leavers = read_csv("hr_leavers.csv")
    access_records = read_csv("system_access.csv")

    leaver_ids = {row["employee_id"] for row in leavers}

    active_access = [
        row for row in access_records
        if row["employee_id"] in leaver_ids
        and row["access_status"] == "Active"
    ]

    active_leaver_ids = sorted({
        row["employee_id"] for row in active_access
    })

    access_result = (
        len(leavers) == EXPECTED["total_leavers"]
        and len(access_records) == EXPECTED["total_access_records"]
        and len(active_leaver_ids) == EXPECTED["active_leavers"]
        and len(active_access) == EXPECTED["active_leaver_access_records"]
        and active_leaver_ids == EXPECTED_ACTIVE_LEAVER_IDS
    )

    answer_key["terminated_employees_active_access"] = {
        "expected_leavers": EXPECTED["total_leavers"],
        "actual_leavers": len(leavers),
        "expected_access_records": EXPECTED["total_access_records"],
        "actual_access_records": len(access_records),
        "expected_active_leavers": EXPECTED["active_leavers"],
        "actual_active_leavers": len(active_leaver_ids),
        "expected_active_access_records": EXPECTED["active_leaver_access_records"],
        "actual_active_access_records": len(active_access),
        "expected_employee_ids": EXPECTED_ACTIVE_LEAVER_IDS,
        "actual_employee_ids": active_leaver_ids,
        "result": "PASS" if access_result else "FAIL"
    }

    # Save answer key as JSON
    output_file = BASE_DIR / "answer_key" / "kestrel_answer_key.json"

    with open(output_file, "w", encoding="utf-8") as file:
        json.dump(answer_key, file, indent=4, ensure_ascii=False)

    print("Answer Key created successfully!")
    print("Checks included:", len(answer_key))
    print("Saved to:", output_file)

    for name, details in answer_key.items():
        print(name, "| Result:", details["result"])


if __name__ == "__main__":
    build_answer_key()