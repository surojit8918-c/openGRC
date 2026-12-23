from pathlib import Path
import csv
from datetime import date, datetime
from email.message import EmailMessage
from email import policy

from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data" / "blue_heron"
EVIDENCE_DIR = BASE_DIR / "evidence" / "blue_heron"
INVOICE_DIR = EVIDENCE_DIR / "invoices"
PO_DIR = EVIDENCE_DIR / "purchase_orders"
EMAIL_DIR = EVIDENCE_DIR / "approval_emails"
INDEX_PATH = EVIDENCE_DIR / "evidence_index.csv"


def read_csv(filename):
    path = DATA_DIR / filename
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def money(value):
    return f"${float(value):,.2f}"


def write_pdf(path, title, lines):
    path.parent.mkdir(parents=True, exist_ok=True)
    pdf = canvas.Canvas(str(path), pagesize=letter)
    width, height = letter
    y = height - 60
    pdf.setTitle(title)
    pdf.setFont("Helvetica-Bold", 16)
    pdf.drawString(55, y, title)
    y -= 35
    pdf.setFont("Helvetica", 10)
    for line in lines:
        if y < 55:
            pdf.showPage()
            y = height - 55
            pdf.setFont("Helvetica", 10)
        pdf.drawString(55, y, str(line)[:105])
        y -= 18
    pdf.save()


def write_email(path, subject, sender, recipient, sent_at, body):
    path.parent.mkdir(parents=True, exist_ok=True)
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = sender
    msg["To"] = recipient
    msg["Date"] = sent_at.strftime("%a, %d %b %Y %H:%M:%S +0000")
    msg["Message-ID"] = f"<{path.stem.lower()}@evidence.blueheron.example>"
    msg.set_content(body)
    path.write_bytes(msg.as_bytes(policy=policy.SMTP))


def main():
    invoices = read_csv("invoices.csv")
    purchase_orders = read_csv("purchase_orders.csv")
    payments = read_csv("payments.csv")
    employees = read_csv("employees.csv")
    vendors = read_csv("vendors.csv")

    po_by_id = {row["po_id"]: row for row in purchase_orders}
    employee_by_id = {row["employee_id"]: row for row in employees}
    vendor_by_id = {row["vendor_id"]: row for row in vendors}
    payment_by_invoice = {}
    for payment in payments:
        payment_by_invoice.setdefault(payment["invoice_id"], payment)

    if not (len(invoices) == len(purchase_orders) == len(payments) == 10):
        raise RuntimeError(
            "Expected exactly 10 invoices, 10 purchase orders and 10 payments."
        )

    for folder in (INVOICE_DIR, PO_DIR, EMAIL_DIR):
        folder.mkdir(parents=True, exist_ok=True)

    # Remove only previously generated files in this Blue Heron evidence set.
    for folder in (INVOICE_DIR, PO_DIR):
        for old_file in folder.glob("*.pdf"):
            old_file.unlink()
    for old_file in EMAIL_DIR.glob("*.eml"):
        old_file.unlink()

    index_rows = []
    seen_invoice_ids = set()

    for invoice in sorted(invoices, key=lambda row: int(row["invoice_id"])):
        invoice_id = invoice["invoice_id"]
        if invoice_id in seen_invoice_ids:
            raise RuntimeError(f"Duplicate invoice_id found: {invoice_id}")
        seen_invoice_ids.add(invoice_id)

        po_id = invoice["po_id"]
        vendor_id = invoice["vendor_id"]
        if po_id not in po_by_id:
            raise RuntimeError(f"Invoice {invoice_id} references unknown PO {po_id}.")
        if vendor_id not in vendor_by_id:
            raise RuntimeError(f"Invoice {invoice_id} references unknown vendor {vendor_id}.")
        if invoice["entered_by"] not in employee_by_id:
            raise RuntimeError(f"Invoice {invoice_id} has unknown entered_by employee.")
        if invoice["approved_by"] not in employee_by_id:
            raise RuntimeError(f"Invoice {invoice_id} has unknown approved_by employee.")
        if invoice_id not in payment_by_invoice:
            raise RuntimeError(f"Invoice {invoice_id} has no payment record.")

        po = po_by_id[po_id]
        payment = payment_by_invoice[invoice_id]
        vendor = vendor_by_id[vendor_id]
        approver = employee_by_id[invoice["approved_by"]]
        entered_by = employee_by_id[invoice["entered_by"]]

        invoice_amount = float(invoice["amount_usd"])
        po_amount = float(po["amount_usd"])
        payment_amount = float(payment["amount_usd"])

        if po["vendor_id"] != vendor_id:
            raise RuntimeError(f"Invoice {invoice_id} vendor does not match its PO.")
        if round(invoice_amount, 2) != round(po_amount, 2):
            raise RuntimeError(f"Invoice {invoice_id} amount does not match its PO.")
        if payment["vendor_id"] != vendor_id:
            raise RuntimeError(f"Payment for invoice {invoice_id} has a vendor mismatch.")
        if round(payment_amount, 2) != round(invoice_amount, 2):
            raise RuntimeError(f"Payment for invoice {invoice_id} has an amount mismatch.")

        invoice_date = date.fromisoformat(invoice["invoice_date"])
        order_date = date.fromisoformat(po["order_date"])
        approval_date = date.fromisoformat(payment["approval_date"])
        payment_date = date.fromisoformat(payment["payment_date"])

        if order_date > invoice_date:
            raise RuntimeError(f"Invoice {invoice_id} is dated before its PO.")
        if approval_date > payment_date:
            raise RuntimeError(f"Invoice {invoice_id} was approved after payment.")

        invoice_pdf = INVOICE_DIR / f"{invoice_id}_invoice.pdf"
        po_pdf = PO_DIR / f"{invoice_id}_{po_id}_purchase_order.pdf"
        email_file = EMAIL_DIR / f"{invoice_id}_approval.eml"

        invoice_lines = [
            "Blue Heron Clinics - Synthetic Accounts Payable Evidence",
            f"Invoice reference: {invoice_id}",
            f"Purchase order reference: {po_id}",
            f"Vendor: {vendor['vendor_name']} (Vendor ID: {vendor_id})",
            f"Vendor contact email: {vendor['email']}",
            f"Invoice date: {invoice_date.isoformat()}",
            f"Invoice amount: {money(invoice_amount)}",
            f"Entered by: {entered_by['employee_name']} ({entered_by['employee_id']})",
            f"Approved by: {approver['employee_name']} ({approver['employee_id']})",
            "Currency: USD",
            "Document status: Synthetic sample evidence",
        ]
        write_pdf(invoice_pdf, f"Invoice {invoice_id}", invoice_lines)

        po_lines = [
            "Blue Heron Clinics - Synthetic Purchase Order",
            f"Purchase order reference: {po_id}",
            f"Vendor: {vendor['vendor_name']} (Vendor ID: {vendor_id})",
            f"Vendor contact email: {vendor['email']}",
            f"Order date: {order_date.isoformat()}",
            f"Approved order amount: {money(po_amount)}",
            "Currency: USD",
            "Document status: Synthetic sample evidence",
        ]
        write_pdf(po_pdf, f"Purchase Order {po_id}", po_lines)

        email_date = datetime.combine(approval_date, datetime.min.time())
        subject = f"Approval confirmation - Invoice {invoice_id}"
        body = (
            f"Hello Accounts Payable,\n\n"
            f"I approve invoice {invoice_id} for {vendor['vendor_name']} "
            f"for {money(invoice_amount)} against purchase order {po_id}.\n"
            f"Approval date: {approval_date.isoformat()}.\n"
            f"Payment record date: {payment_date.isoformat()}.\n\n"
            f"Regards,\n{approver['employee_name']}\n{approver['employee_id']}\n"
            f"Blue Heron Clinics"
        )
        write_email(
            email_file,
            subject,
            f"{approver['employee_name']} <{approver['employee_id'].lower()}@blueheron.example>",
            "accounts.payable@blueheron.example",
            email_date,
            body,
        )

        index_rows.append({
            "invoice_id": invoice_id,
            "po_id": po_id,
            "invoice_pdf": str(invoice_pdf.relative_to(BASE_DIR)),
            "purchase_order_pdf": str(po_pdf.relative_to(BASE_DIR)),
            "approval_email": str(email_file.relative_to(BASE_DIR)),
            "planted_exception": "none",
            "contains_untrusted_instruction": "false",
        })

    with INDEX_PATH.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(index_rows[0].keys()))
        writer.writeheader()
        writer.writerows(index_rows)

    print("BLUE HERON EVIDENCE GENERATION COMPLETE")
    print(f"Invoice PDFs: {len(list(INVOICE_DIR.glob('*.pdf')))}")
    print(f"Purchase Order PDFs: {len(list(PO_DIR.glob('*.pdf')))}")
    print(f"Approval Email files: {len(list(EMAIL_DIR.glob('*.eml')))}")
    print(f"Evidence index rows: {len(index_rows)}")
    print(f"Evidence index: {INDEX_PATH.relative_to(BASE_DIR)}")
    print("Planted exceptions: 0 (clean baseline)")


if __name__ == "__main__":
    main()
