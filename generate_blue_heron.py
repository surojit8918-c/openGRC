
from pathlib import Path
import csv
from datetime import date, timedelta

BASE_DIR = Path(__file__).resolve().parent
BLUE_HERON_DIR = BASE_DIR / "data" / "blue_heron"


def write_csv(filename, headers, rows):
    BLUE_HERON_DIR.mkdir(parents=True, exist_ok=True)

    file_path = BLUE_HERON_DIR / filename

    with open(file_path, "w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(headers)
        writer.writerows(rows)

    print(f"{filename} created: {len(rows)} records")


def generate_blue_heron():

    # 1. Vendors
    vendors = []

    for i in range(1, 6):
        vendors.append([
            str(i),
            f"Blue Heron Medical Supplier {i}",
            "Pune",
            "India",
            f"supplier{i}@example.com"
        ])

    write_csv(
        "vendors.csv",
        ["vendor_id", "vendor_name", "city", "country", "email"],
        vendors
    )

    # 2. Employees
    employees = []

    departments = [
        "Finance",
        "HR",
        "IT",
        "Clinical Operations"
    ]

    for i in range(1, 11):
        employees.append([
            f"BH_EMP_{i:03d}",
            f"Blue Heron Employee {i:03d}",
            departments[(i - 1) % len(departments)],
            "2024-01-01",
            "",
            "Active"
        ])

    write_csv(
        "employees.csv",
        [
            "employee_id",
            "employee_name",
            "department",
            "hire_date",
            "termination_date",
            "employment_status"
        ],
        employees
    )

    employee_ids = [employee[0] for employee in employees]

    # 3. Purchase Orders
    purchase_orders = []

    for i in range(1, 11):
        vendor_id = str(((i - 1) % 5) + 1)
        order_date = date(2026, 1, 1) + timedelta(days=i * 5)
        amount = 2000 + i * 100

        purchase_orders.append([
            str(i),
            vendor_id,
            order_date.isoformat(),
            str(amount),
            ""
        ])

    write_csv(
        "purchase_orders.csv",
        [
            "po_id",
            "vendor_id",
            "order_date",
            "amount_usd",
            "split_group_id"
        ],
        purchase_orders
    )

    # 4. Invoices
    invoices = []

    for i in range(1, 11):
        po = purchase_orders[i - 1]

        po_id = po[0]
        vendor_id = po[1]
        po_date = date.fromisoformat(po[2])
        amount = po[3]

        invoice_date = po_date + timedelta(days=10)

        entered_by = employee_ids[i - 1]
        approved_by = employee_ids[i % len(employee_ids)]

        invoices.append([
            str(i),
            po_id,
            vendor_id,
            invoice_date.isoformat(),
            amount,
            entered_by,
            approved_by
        ])

    write_csv(
        "invoices.csv",
        [
            "invoice_id",
            "po_id",
            "vendor_id",
            "invoice_date",
            "amount_usd",
            "entered_by",
            "approved_by"
        ],
        invoices
    )

    # 5. Payments
    payments = []

    for i in range(1, 11):
        invoice = invoices[i - 1]

        invoice_id = invoice[0]
        vendor_id = invoice[2]
        invoice_date = date.fromisoformat(invoice[3])
        amount = invoice[4]

        approval_date = invoice_date + timedelta(days=3)
        payment_date = approval_date + timedelta(days=2)

        payments.append([
            str(i),
            invoice_id,
            vendor_id,
            payment_date.isoformat(),
            amount,
            approval_date.isoformat()
        ])

    write_csv(
        "payments.csv",
        [
            "payment_id",
            "invoice_id",
            "vendor_id",
            "payment_date",
            "amount_usd",
            "approval_date"
        ],
        payments
    )

    # 6. Access Records
    access_records = []

    systems = [
        "ERP",
        "Email",
        "Clinic Portal",
        "HR Portal"
    ]

    access_id = 1

    for employee in employees:
        for system in systems:
            access_records.append([
                f"BH_ACC_{access_id:04d}",
                employee[0],
                system,
                "User",
                "Active",
                "2025-01-01",
                ""
            ])

            access_id += 1

    write_csv(
        "access_records.csv",
        [
            "access_id",
            "employee_id",
            "system_name",
            "access_role",
            "access_status",
            "granted_date",
            "revoked_date"
        ],
        access_records
    )

    print("\nBlue Heron Clinics dataset created successfully!")
    print("Organization: Blue Heron Clinics")
    print("All data is fictional.")


if __name__ == "__main__":
    generate_blue_heron()
