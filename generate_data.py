from pathlib import Path
import csv
import random
from datetime import date, timedelta

BASE_DIR = Path(__file__).resolve().parent
KESTREL_DIR = BASE_DIR / "data" / "kestrel"

vendor_names = [
    "Fresh Valley Foods",
    "Green Basket Supplies",
    "Sunrise Wholesale",
    "Blue Ocean Traders",
    "Golden Harvest Ltd",
    "Prime Distribution",
    "Evergreen Supplies",
    "Silver Line Traders",
    "Metro Wholesale",
    "United Food Services"
]

cities = [
    "Pune", "Mumbai", "Delhi", "Bengaluru", "Hyderabad",
    "Chennai", "Nagpur", "Nashik", "Jaipur", "Ahmedabad"
]


def generate_vendors():
    KESTREL_DIR.mkdir(parents=True, exist_ok=True)

    file_path = KESTREL_DIR / "vendors.csv"

    with open(file_path, "w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)

        writer.writerow([
            "vendor_id",
            "vendor_name",
            "city",
            "country",
            "email"
        ])

        for vendor_id in range(1, 251):
            name = vendor_names[(vendor_id - 1) % len(vendor_names)]
            city = cities[(vendor_id - 1) % len(cities)]

            writer.writerow([
                vendor_id,
                f"{name} {vendor_id}",
                city,
                "India",
                f"vendor{vendor_id}@example.com"
            ])

    print("Vendors CSV created successfully!")
    print("Total vendors: 250")
    print(f"File location: {file_path}")



def generate_purchase_orders():
    KESTREL_DIR.mkdir(parents=True, exist_ok=True)

    file_path = KESTREL_DIR / "purchase_orders.csv"

    random.seed(42)

    split_groups = {
        1: [4500, 4500, 4500],
        2: [5200, 5200, 5200],
        3: [6000, 6000, 6000],
        4: [7000, 7000, 7000]
    }

    with open(file_path, "w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)

        writer.writerow([
            "po_id",
            "vendor_id",
            "order_date",
            "amount_usd",
            "split_group_id"
        ])

        po_id = 1
 
        split_dates = {
            1: "2026-03-10",
            2: "2026-03-20",
            3: "2026-04-05",
            4: "2026-04-15",
        }

        used_vendor_dates = {
            (group_id, split_dates[group_id])
            for group_id in split_groups
        }

        for group_id, amounts in split_groups.items():
            vendor_id = group_id
            for amount in amounts:
                writer.writerow([
                    po_id,
                    vendor_id,
                    split_dates[group_id],
                    amount,
                    group_id
                ])
                po_id += 1

        start_date = date(2026, 1, 1)

        while po_id <= 1800:
            vendor_id = random.randint(1, 250)
            order_date = start_date + timedelta(
                days=random.randint(0, 180)
            )

            while (vendor_id, order_date.isoformat()) in used_vendor_dates:
                vendor_id = random.randint(1, 250)
                order_date = start_date + timedelta(
                    days=random.randint(0, 180)
                )

            used_vendor_dates.add((vendor_id, order_date.isoformat()))

            amount = random.randint(500, 10000)

            writer.writerow([
                po_id,
                vendor_id,
                order_date.isoformat(),
                amount,
                ""
            ])

            po_id += 1

    print("Purchase Orders CSV created successfully!")
    print("Total purchase orders: 1800")
    print("Planted split-purchase groups: 4")
    print(f"File location: {file_path}")


def generate_invoices():
    KESTREL_DIR.mkdir(parents=True, exist_ok=True)

    file_path = KESTREL_DIR / "invoices.csv"
    employees_file = KESTREL_DIR / "employees.csv"
    purchase_orders_file = KESTREL_DIR / "purchase_orders.csv"

    with open(employees_file, "r", encoding="utf-8", newline="") as file:
        employees = list(csv.DictReader(file))

    with open(purchase_orders_file, "r", encoding="utf-8", newline="") as file:
        purchase_orders = list(csv.DictReader(file))

    employee_ids = [
        employee["employee_id"]
        for employee in employees
    ]

    random.seed(42)

    end_date = date(2026, 6, 30)

    with open(file_path, "w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)

        writer.writerow([
            "invoice_id",
            "po_id",
            "vendor_id",
            "invoice_date",
            "amount_usd",
            "entered_by",
            "approved_by"
        ])

        for invoice_id in range(1, 2401):

            # Select a valid Purchase Order.
            po = purchase_orders[(invoice_id - 1) % len(purchase_orders)]

            po_id = int(po["po_id"])
            vendor_id = int(po["vendor_id"])
            amount = int(po["amount_usd"])

            po_date = date.fromisoformat(po["order_date"])

            # Invoice date must be on or after PO date.
            available_days = (end_date - po_date).days

            invoice_date = po_date + timedelta(
                days=random.randint(0, available_days)
            )

            # Preserve 9 intentional same-person approval exceptions.
            if invoice_id <= 9:
                entered_by = "EMP001"
                approved_by = "EMP001"
            else:
                entered_by, approved_by = random.sample(employee_ids, 2)

            writer.writerow([
                invoice_id,
                po_id,
                vendor_id,
                invoice_date.isoformat(),
                amount,
                entered_by,
                approved_by
            ])

    print("Invoices CSV created successfully!")
    print("Total invoices: 2400")
    print("Invoice-to-PO references: valid")
    print("Invoice vendor and amount: matched to PO")
    print("Same-person entered and approved cases: 9")
    print(f"File location: {file_path}")



def generate_payments():
    KESTREL_DIR.mkdir(parents=True, exist_ok=True)

    file_path = KESTREL_DIR / "payments.csv"
    invoices_file = KESTREL_DIR / "invoices.csv"

    random.seed(42)

    # Read invoices so payments use the correct invoice details
    with open(invoices_file, "r", newline="", encoding="utf-8") as file:
        invoices = list(csv.DictReader(file))

    payments = []
    end_date = date(2026, 6, 30)

    # Generate one payment for each of 2,294 invoices
    for payment_id, invoice in enumerate(invoices[:2294], start=1):
        invoice_date = date.fromisoformat(invoice["invoice_date"])

        available_days = (end_date - invoice_date).days
        payment_date = invoice_date + timedelta(
            days=random.randint(0, available_days)
        )

        approval_days = (payment_date - invoice_date).days
        approval_date = invoice_date + timedelta(
            days=random.randint(0, approval_days)
        )

        payments.append([
            payment_id,
            int(invoice["invoice_id"]),
            int(invoice["vendor_id"]),
            payment_date,
            int(invoice["amount_usd"]),
            approval_date
        ])

    # 3 payments to unknown vendors
    for index in range(3):
        payments[index + 6][2] = 3201 + index

    # 7 payments made before approval
    eligible_indices = [
        index
        for index, payment in enumerate(payments[9:], start=9)
        if date.fromisoformat(
            invoices[index]["invoice_date"]
        ) < end_date
    ]

    planted_indices = random.sample(eligible_indices, 7)

    for index in planted_indices:
        invoice_date = date.fromisoformat(
            invoices[index]["invoice_date"]
        )

        payments[index][3] = invoice_date
        payments[index][5] = invoice_date + timedelta(days=random.randint(1, min(15, (end_date - invoice_date).days)))

    # 6 duplicate payments
    duplicate_source_indices = random.sample([i for i in range(9, len(payments)) if i not in planted_indices], 6)

    for index, source_index in enumerate(duplicate_source_indices):
      original = payments[source_index]

      payments.append([2295 + index,
            original[1],
            original[2],
            original[3],
            original[4],
            original[5]
        ])

    # Write payment records
    with open(file_path, "w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)

        writer.writerow([
            "payment_id",
            "invoice_id",
            "vendor_id",
            "payment_date",
            "amount_usd",
            "approval_date"
        ])

        for payment in payments:
            writer.writerow([
                payment[0],
                payment[1],
                payment[2],
                payment[3].isoformat(),
                payment[4],
                payment[5].isoformat()
            ])

    print("Payments CSV created successfully!")
    print("Total payments:", len(payments))
    print("Duplicate payment cases: 6")
    print("Unknown vendor cases: 3")
    print("Paid before approval cases: 7")
    print("Invoices paid:", 2294)
    print("Unpaid invoices:", len(invoices) - 2294)
    print(f"File location: {file_path}")


def generate_employees():
    KESTREL_DIR.mkdir(parents=True, exist_ok=True)
    file_path = KESTREL_DIR / "employees.csv"

    random.seed(42)

    departments = [
        "Finance", "HR", "IT", "Procurement",
        "Operations", "Sales", "Compliance"
    ]

    with open(file_path, "w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow([
            "employee_id", "employee_name", "department",
            "hire_date", "termination_date", "employment_status"
        ])

        for i in range(1, 421):
            hire_date = date(2020, 1, 1) + timedelta(
                days=random.randint(0, 2000)
            )

            if i <= 40:
                termination_date = date(2026, 3, 31)
                status = "Terminated"
            else:
                termination_date = ""
                status = "Active"

            writer.writerow([
                f"EMP{i:03d}",
                f"Employee {i:03d}",
                random.choice(departments),
                hire_date.isoformat(),
                termination_date.isoformat() if termination_date else "",
                status
            ])

    print("Employees CSV created successfully!")
    print("Total employees: 420")
    print("Terminated employees: 40")
    print(f"File location: {file_path}")

def generate_hr_leavers():
    employees_file = KESTREL_DIR / "employees.csv"
    file_path = KESTREL_DIR / "hr_leavers.csv"

    with open(employees_file, "r", newline="", encoding="utf-8") as file:
        employees = list(csv.DictReader(file))

    leavers = [
        employee for employee in employees
        if employee["employment_status"] == "Terminated"
    ]

    with open(file_path, "w", newline="", encoding="utf-8") as file:
        fieldnames = [
            "employee_id", "employee_name", "department",
            "hire_date", "termination_date"
        ]
        writer = csv.DictWriter(file, fieldnames=fieldnames)
        writer.writeheader()

        for employee in leavers:
            writer.writerow({
                key: employee[key] for key in fieldnames
            })

    print("HR Leavers CSV created successfully!")
    print("Total leavers:", len(leavers))
    print(f"File location: {file_path}")



def generate_access_records():
    employees_file = KESTREL_DIR / "employees.csv"
    file_path = KESTREL_DIR / "system_access.csv"

    with open(employees_file, "r", newline="", encoding="utf-8") as file:
        employees = list(csv.DictReader(file))

    systems = ["ERP", "Email", "CRM", "HR Portal"]

    with open(file_path, "w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)

        writer.writerow([
            "access_id", "employee_id", "system_name",
            "access_role", "access_status", "granted_date",
            "revoked_date"
        ])

        access_id = 1

        for employee in employees[:150]:
            employee_id = employee["employee_id"]
            employee_number = int(employee_id.replace("EMP", ""))
            hire_date = date.fromisoformat(employee["hire_date"])

            is_leaver = employee["employment_status"] == "Terminated"
            is_planted_active_leaver = is_leaver and employee_number <= 5

            for system_index, system in enumerate(systems):
                if is_leaver:
                    termination_date = date.fromisoformat(employee["termination_date"])
                    earliest_grant_date = hire_date + timedelta(days=30)
                    available_days = (termination_date - earliest_grant_date).days
                    granted_date = earliest_grant_date + timedelta(days=(employee_number * 7 + system_index * 11) % (available_days + 1))
                else:
                    granted_date = max(hire_date + timedelta(days=30), date(2026, 1, 1))
                    granted_date += timedelta(days=(employee_number * 7 + system_index * 11) % 50)

                if is_leaver and not is_planted_active_leaver:
                    status = "Revoked"
                    revoked_date = termination_date + timedelta(days=system_index + 1)
                else:
                    status = "Active"
                    revoked_date = ""

                role = "Admin" if employee_number % 10 == 0 and system == "ERP" else "User"

                writer.writerow([
                    f"ACC{access_id:04d}",
                    employee_id,
                    system,
                    role,
                    status,
                    granted_date.isoformat(),
                    revoked_date.isoformat() if revoked_date else ""
                ])

                access_id += 1

    print("System Access CSV created successfully!")
    print("Total access records:", access_id - 1)
    print("Expected records: 600")
    print("Leavers with active access: EMP001 to EMP005")



if __name__ == "__main__":
    generate_vendors()
    generate_purchase_orders()
    generate_employees()
    generate_invoices()
    generate_payments()
    generate_hr_leavers()
    generate_access_records()
   