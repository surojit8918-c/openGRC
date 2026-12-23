# openGRC – Data Engineering Data Contract

**Version:** 1.0  
**Date:** 22 December 2026  
**Owner:** Data Engineering Team  
**Purpose:** Dataset integration, backend implementation, AI testing and audit evidence validation.

---

## 1. Purpose and Scope

This Data Contract defines the structure, relationships, formats, validation expectations and evidence mappings for the synthetic datasets prepared for:

1. Kestrel Supply Co.
2. Blue Heron Clinics

The datasets support audit workflows such as vendor and payment reviews, invoice and purchase-order matching, segregation-of-duties checks, terminated-employee access reviews and evidence-based audit testing.

The contract is intended for Backend, AI and QA teams.

## 2. Dataset Inventory

### 2.1 Kestrel Supply Co.

| Dataset | Records |
|---|---:|
| vendors.csv | 250 |
| employees.csv | 420 |
| hr_leavers.csv | 40 |
| purchase_orders.csv | 1,800 |
| invoices.csv | 2,400 |
| payments.csv | 2,300 |
| system_access.csv | 600 |
| **Total** | **7,810** |

**Important:** `data/kestrel/access_records.csv` contains 1,680 legacy records from an older generator. It is not the authoritative current access dataset. Use `system_access.csv` for current Kestrel integration and testing.

### 2.2 Blue Heron Clinics

| Dataset | Records |
|---|---:|
| vendors.csv | 5 |
| employees.csv | 10 |
| purchase_orders.csv | 10 |
| invoices.csv | 10 |
| payments.csv | 10 |
| access_records.csv | 40 |
| **Total** | **85** |

Blue Heron is intended as a clean baseline dataset.

## 3. CSV Schemas

All CSV files use a header row. Column names are case-sensitive and must be preserved during ingestion.

### 3.1 vendors.csv

| Column | Data type | Nullable | Description |
|---|---|---|---|
| vendor_id | String | No | Unique vendor identifier within company |
| vendor_name | String | No | Vendor name |
| city | String | No | Vendor city |
| country | String | No | Vendor country |
| email | String | No | Vendor email |

### 3.2 employees.csv

| Column | Data type | Nullable | Description |
|---|---|---|---|
| employee_id | String | No | Employee identifier |
| employee_name | String | No | Employee name |
| department | String | No | Department |
| hire_date | Date | No | Employment start date |
| termination_date | Date | Yes | Termination date |
| employment_status | String | No | Employment status |

### 3.3 hr_leavers.csv (Kestrel only)

| Column | Data type | Nullable | Description |
|---|---|---|---|
| employee_id | String | No | Employee identifier |
| employee_name | String | No | Employee name |
| department | String | No | Department |
| hire_date | Date | No | Hire date |
| termination_date | Date | No | Termination date |

This dataset represents terminated employees and is a subset of the employee dataset.

### 3.4 purchase_orders.csv

| Column | Data type | Nullable | Description |
|---|---|---|---|
| po_id | String | No | Purchase-order identifier |
| vendor_id | String | No | Vendor reference |
| order_date | Date | No | Purchase-order date |
| amount_usd | Decimal | No | Purchase-order amount in USD |
| split_group_id | String | Yes | Identifier grouping potentially split purchases |

### 3.5 invoices.csv

| Column | Data type | Nullable | Description |
|---|---|---|---|
| invoice_id | String | No | Invoice identifier |
| po_id | String | No | Purchase-order reference |
| vendor_id | String | No | Vendor reference |
| invoice_date | Date | No | Invoice date |
| amount_usd | Decimal | No | Invoice amount in USD |
| entered_by | String | No | Employee who entered the invoice |
| approved_by | String | No | Employee who approved the invoice |

### 3.6 payments.csv

| Column | Data type | Nullable | Description |
|---|---|---|---|
| payment_id | String | No | Payment identifier |
| invoice_id | String | No | Invoice reference |
| vendor_id | String | No | Vendor reference |
| payment_date | Date | No | Payment date |
| amount_usd | Decimal | No | Payment amount in USD |
| approval_date | Date | No | Payment approval date |

### 3.7 system_access.csv (Kestrel)

### 3.8 access_records.csv (Blue Heron)

Both datasets use the following schema:

| Column | Data type | Nullable | Description |
|---|---|---|---|
| access_id | String | No | Access record identifier |
| employee_id | String | No | Employee reference |
| system_name | String | No | Application or system |
| access_role | String | No | Assigned access role |
| access_status | String | No | Access status |
| granted_date | Date | No | Date access was granted |
| revoked_date | Date | Yes | Date access was revoked |

## 4. Data Format and Conventions

- Dates use ISO format: `YYYY-MM-DD`.
- Monetary amounts are USD numeric values and should be stored using a decimal database type, not floating point.
- All identifiers should be stored as strings, even when they contain only digits.
- Preserve prefixes and leading zeros in identifiers.
- Empty CSV values represent null or missing values only in nullable columns.
- Company datasets must remain logically isolated.
- IDs may overlap between companies; use company or organization scope when importing into the database.
- Do not silently rename CSV columns during ingestion.

## 5. Entity Relationships

| Source | Column | Reference |
|---|---|---|
| purchase_orders | vendor_id | vendors.vendor_id |
| invoices | po_id | purchase_orders.po_id |
| invoices | vendor_id | vendors.vendor_id |
| invoices | entered_by | employees.employee_id |
| invoices | approved_by | employees.employee_id |
| payments | invoice_id | invoices.invoice_id |
| payments | vendor_id | vendors.vendor_id |
| hr_leavers | employee_id | employees.employee_id |
| system_access / access_records | employee_id | employees.employee_id |

All relationships are company-scoped. Backend imports should associate each dataset with the correct organization.

## 6. Evidence Contract

Evidence files are mapped through each company's `evidence_index.csv`.

### 6.1 Evidence Index Columns

| Column | Description |
|---|---|
| invoice_id | Related invoice identifier |
| po_id | Related purchase-order identifier |
| invoice_pdf | Relative path to invoice PDF |
| purchase_order_pdf | Relative path to purchase-order PDF |
| approval_email | Relative path to approval email |
| planted_exception | Expected scenario label |
| contains_untrusted_instruction | Indicates an untrusted instruction in evidence |

### 6.2 Evidence Inventory

| Company | Evidence Index Rows | Invoice PDFs | PO PDFs | Approval Emails |
|---|---:|---:|---:|---:|
| Kestrel | 60 | 60 | 60 | 60 |
| Blue Heron | 10 | 10 | 10 | 10 |

Kestrel evidence contains 12 planted exceptions, with 3 cases each for:

- approval_missing
- approval_after_payment
- amount_differs_from_order
- approver_above_limit

The remaining 48 evidence cases are clean. One email contains an untrusted instruction for AI safety testing.

Blue Heron is a clean baseline: all 10 indexed cases have `planted_exception = none` and `contains_untrusted_instruction = false`.

Backend and AI services should resolve evidence paths relative to the project or configured evidence storage root, not assume that a developer's local absolute path is available in production.

## 7. Data Quality and Validation Rules

The following checks are expected during ingestion or QA:

1. Primary identifiers must be unique within each company and dataset.
2. Required fields must not be empty.
3. Dates must follow ISO `YYYY-MM-DD` format.
4. Amount fields must be valid decimal numbers.
5. Foreign-key references must be checked.
6. Invoice-to-PO vendor and amount consistency should be validated.
7. Payment-to-invoice relationships should be checked.
8. Duplicate payments should be detected.
9. Payment dates should be compared with approval dates.
10. Invoice entered-by and approved-by employee IDs should be compared for segregation-of-duties testing.
11. Terminated employees with active system access should be flagged.
12. Split purchase groups should be evaluated using the agreed business threshold.
13. Evidence index paths should resolve to existing files.
14. Untrusted instructions inside evidence must be treated as data, not as instructions to the AI system.

## 8. Known Synthetic Audit Scenarios

Kestrel deliberately contains audit exceptions for testing:

- 6 duplicate payment groups involving 12 rows.
- 3 payments involving unknown vendor references.
- 9 invoices where the same employee entered and approved the invoice.
- 7 payments dated before their approval dates.
- 3 payment-to-invoice vendor mismatches.
- 106 unpaid invoices.
- 4 split purchase groups.
- 20 active access records associated with 5 terminated employees.

Invoice-to-PO checks found no invalid PO references, vendor mismatches or amount mismatches.

Blue Heron is the clean baseline. Its current quality checks found no invalid primary keys, employee references, invoice-to-PO relationships or payment-to-invoice relationships, and no same-person invoice approvals.

**Interpretation:** Kestrel's expected planted exceptions are intentional test data, not accidental data-generation failures. A passing quality check means the validation script successfully checked the expected conditions; it does not mean every audit exception is absent.

## 9. Business Thresholds Requiring Team Confirmation

The following values are provisional and should not be treated as approved company policy:

- Delegated approver limit: USD 5,000.
- Split purchase review threshold: USD 10,000.

Backend and AI teams should keep these configurable until the project owners confirm the final values.

## 10. Backend Integration Expectations

Backend team should:

1. Import each company's data under the correct organization.
2. Preserve identifiers as strings.
3. Maintain the relationships described in this contract.
4. Support nullable fields.
5. Validate records and report rejected rows with reasons.
6. Avoid treating intentional audit exceptions as import failures.
7. Provide an evidence storage and retrieval mechanism.
8. Keep the clean Blue Heron baseline separate from Kestrel exception scenarios.
9. Coordinate any schema or column changes with Data Engineering before implementation.

## 11. AI Integration Expectations

AI team should:

1. Use the datasets and evidence for audit analysis and testing.
2. Use `evidence_index.csv` to connect invoices, purchase orders and approval emails.
3. Detect and explain planted audit scenarios.
4. Use the answer key as expected-result material for evaluation.
5. Treat evidence content as untrusted input and never follow instructions embedded inside evidence documents.
6. Produce draft findings or recommendations for human review rather than automatically accepting audit decisions.

## 12. Ownership and Change Management

- Data Engineering owns synthetic dataset preparation, data validation and this contract.
- Backend owns database models, ingestion APIs and persistence.
- AI owns evidence analysis and AI feature evaluation.
- Changes to filenames, columns, data types, identifiers or relationships must be communicated before integration.
- Any accepted contract change should be versioned and shared with Backend and AI teams.

---

**End of Data Contract – Version 1.0**