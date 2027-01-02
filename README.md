# Cloud FinOps Cost Optimiser

Console application (Python and SQL Server) that records cloud costs, shares them among teams, raises budget alerts and tracks savings.

## Setup
1. Install Python, SQL Server, SSMS and ODBC Driver 17.
2. Run `sql/CloudFinOpsDB.sql` in SSMS. Warning: it rebuilds FinOpsDB.
3. Create `config.ini` in the project folder:

       [sqlserver]
       driver = ODBC Driver 17 for SQL Server
       server = YOUR_SERVER_NAME
       database = FinOpsDB

4. Run:

       pip install pyodbc
       python -m main.app

## Tests
    python -m unittest discover -s tests -t . -v

The tests use a temporary SQLite database.

## Business rules
- BR1: one cost record per resource per day
- BR2: costs without a team tag are Unallocated
- BR3: each budget threshold alerts once per month
- BR4: a recommendation must be accepted before it is applied

## Demo (date 2026-12-10, after running the SQL script)
- A1: tag resource 25 with team = Security, then open Reports. Its cost moves from Unallocated to Security.
- A2: check budget for team 1. The 80% alert appears. Check again: no new alert.

## Assumptions
- A resource has only one team tag.
- Estimated saving is half of an idle resource's month-to-date cost.

## Pending
- MongoDB activity log (the menu currently prints activity on screen).

## Screenshots
![Schema verification](docs/schema_verification.png)
![Unit tests](docs/unit_tests.png)

## AI use
This project was built with help from an AI assistant.
