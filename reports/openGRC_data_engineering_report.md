openGRC – Data Engineering Project Report

1. Project Overview

The Data Engineering workstream creates synthetic company datasets for the openGRC audit application.

The datasets support audit testing, data quality validation, backend integration, and organization isolation testing.

All company and transaction data generated for this project is fictional.

2. Organizations

   Kestrel Supply Co.
- Primary fictional organization.
- Main audit dataset.
- Audit period: January–June 2026.
- Currency: USD.

   Blue Heron Clinics
- Secondary fictional organization.
- Used for organization isolation testing.
- Stored separately from Kestrel data.

3. Dataset Summary

| Dataset | Kestrel | Blue Heron |
|---|---:|---:|
| Vendors | 250 | 5 |
| Purchase Orders | 1,800 | 10 |
| Invoices | 2,400 | 10 |
| Payments | 2,300 | 10 |
| Employees | 420 | 10 |
| Access Records | 1,680 | 40 |
| Total | 8,850 | 85 |

4. Kestrel Data Quality Checks

Six Python-based checks were implemented.

| Check | Expected Result | Actual Result |
|---|---:|---:|
| Duplicate Payments | 6 groups | 6 groups |
| Payments to Unknown Vendors | 3 | 3 |
| Same Person Entered and Approved | 9 | 9 |
| Payment Before Approval | 7 | 7 |
| Split Purchases | 4 groups | 4 groups |
| Terminated Employees with Active Access | 40 | 40 |

All six checks executed successfully and matched the planted issue counts.

5. Answer Key

File:
answer_key/kestrel_answer_key.json

The Answer Key contains:
- Expected and actual issue counts.
- Duplicate payment groups.
- Problematic payment IDs.
- Problematic invoice IDs.
- Split purchase group details.
- Active access records belonging to terminated employees.

All six expected counts matched the generated data

 6. Organization Data Separation

The datasets are stored in separate folders:

- data/kestrel/
- data/blue_heron/

Record counts were checked independently for both organizations.

This confirms dataset-level separation. Application-level organization isolation must still be validated during backend integration.

 7. Technology Used

- Python
- CSV files
- JSON
- Windows Command Prompt
- Notepad
- pathlib
- csv
- datetime
- collections
- json

 8. Project Files

- generate_data.py
- generate_blue_heron.py
- quality_checks/run_checks.py
- answer_key/kestrel_answer_key.py
- answer_key/kestrel_answer_key.json

9. Pending Items

1. Confirm the official purchase approval threshold with the project team.
2. Align CSV schemas and organization identifiers with the backend team.
3. Integrate datasets with the application's PostgreSQL database.
4. Validate application-level organization isolation.
5. Coordinate data consumption with frontend and AI workstreams.

10. Conclusion

The synthetic data generation and six data quality checks have been implemented successfully.

The Kestrel and Blue Heron datasets have been generated and their record counts verified.

The Kestrel Answer Key has also been generated, with all six expected issue counts matching the actual results.

The Data Engineering workstream is ready for schema alignment and integration planning with the other project teams.
