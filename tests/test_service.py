"""Tests use a temporary SQLite database, so no server is needed."""
import re
import sqlite3
import unittest
from datetime import date
from pathlib import Path

from dao.service_impl import FinOpsService
from entity.models import Budget, CostRecord, Resource, Team
from exception.errors import (DuplicateRecordError, InvalidInputError,
                              InvalidStatusError, NotFoundError)

sqlite3.register_adapter(date, date.isoformat)
SCRIPT = Path(__file__).resolve().parent.parent / "sql" / "CloudFinOpsDB.sql"
DAY = date(2026, 12, 12)


def test_database():
    """Build the tables from the SQL script, adjusted for SQLite."""
    script = SCRIPT.read_text(encoding="utf-8-sig")
    tables = re.findall(r"CREATE TABLE \w+ \(.*?\n\);", script, re.S)
    text = "\n".join(tables)
    text = text.replace("INT IDENTITY(1,1) PRIMARY KEY", "INTEGER PRIMARY KEY")
    text = text.replace("CAST(GETDATE() AS DATE)", "CURRENT_DATE")
    text = text.replace("GETDATE()", "CURRENT_TIMESTAMP")
    text = text.replace(" CHECK (DAY(BudgetMonth) = 1)", "")
    db = sqlite3.connect(":memory:")
    db.executescript(text)
    return db


class FakeLog:
    def __init__(self):
        self.entries = []

    def write(self, operation, record_id):
        self.entries.append(operation)


class ServiceTest(unittest.TestCase):
    def setUp(self):
        self.db = test_database()
        self.addCleanup(self.db.close)
        self.db.execute("INSERT INTO CloudAccount (AccountName, Provider) VALUES ('Prod','AWS')")
        self.log = FakeLog()
        self.s = FinOpsService(self.db, self.log)
        self.team = self.s.add_team(Team("Web", "Asha"))
        self.res = self.s.add_resource(Resource(1, "server-1", "VM"))

    def cost(self, amount=8000, use=50, day=DAY, resource=None):
        return self.s.add_cost(CostRecord(resource or self.res, day, amount, use))

    def budget_with(self, spent):
        self.s.tag_resource(self.res, "team", "Web")
        self.s.set_budget(Budget(self.team, DAY, 10000))
        self.cost(spent)
        return self.s.check_budget(self.team, DAY)

    def idle_recommendation(self):
        self.cost(1000, use=5)
        return self.s.create_recommendations(DAY)[0]

    def test_br1_first_cost_saved(self):
        self.assertEqual(self.cost(), 1)

    def test_br1_duplicate_day_rejected(self):
        self.cost()
        self.assertRaises(DuplicateRecordError, self.cost)

    def test_br2_tagged_goes_to_team(self):
        self.s.tag_resource(self.res, "team", "Web")
        self.cost(500)
        self.assertEqual(self.s.team_costs(DAY), {"Web": 500.0})

    def test_br2_untagged_is_unallocated(self):
        self.cost(500)
        self.assertEqual(self.s.team_costs(DAY), {"Unallocated": 500.0})

    def test_second_team_tag_rejected(self):
        self.s.add_team(Team("Data", "Ravi"))
        self.s.tag_resource(self.res, "team", "Web")
        self.assertRaises(DuplicateRecordError, self.s.tag_resource, self.res, "team", "Data")

    def test_br3_alert_once(self):
        self.assertEqual(self.budget_with(8500)["new_alerts"], [80])
        self.assertEqual(self.s.check_budget(self.team, DAY)["new_alerts"], [])

    def test_no_alert_below_threshold(self):
        result = self.budget_with(2500)
        self.assertEqual((result["percent"], result["new_alerts"]), (25.0, []))

    def test_forecast(self):
        self.assertEqual(self.budget_with(6000)["forecast"], 15500.0)

    def test_br4_accept_then_apply(self):
        rec = self.idle_recommendation()
        self.s.change_status(rec, "Accepted")
        self.s.change_status(rec, "Applied")
        self.assertEqual(self.s.savings_report(), (500.0, 500.0))

    def test_br4_apply_open_rejected(self):
        rec = self.idle_recommendation()
        self.assertRaises(InvalidStatusError, self.s.change_status, rec, "Applied")

    def test_reject_open(self):
        self.s.change_status(self.idle_recommendation(), "Rejected")
        self.assertEqual(self.s.savings_report(), (0.0, 0.0))

    def test_no_repeat_recommendation(self):
        self.idle_recommendation()
        self.assertEqual(self.s.create_recommendations(DAY), [])

    def test_top_resources_order(self):
        other = self.s.add_resource(Resource(1, "db-1", "Database"))
        self.cost(100)
        self.cost(900, resource=other)
        self.assertEqual(self.s.top_resources(DAY)[0], ("db-1", 900.0))

    def test_unknown_resource(self):
        self.assertRaises(NotFoundError, self.cost, resource=99)

    def test_empty_team_name(self):
        self.assertRaises(InvalidInputError, self.s.add_team, Team(" ", "A"))

    def test_negative_cost(self):
        self.assertRaises(InvalidInputError, self.cost, -1)

    def test_utilisation_above_100(self):
        self.assertRaises(InvalidInputError, self.cost, 10, 101)

    def test_rollback_keeps_no_half_tag(self):
        self.db.execute("DROP TABLE ResourceTag")
        self.db.execute("CREATE TABLE ResourceTag (ResourceID INT, TagID INT, CHECK (TagID < 0))")
        self.assertRaises(sqlite3.IntegrityError, self.s.tag_resource, self.res, "env", "test")
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM Tag").fetchone()[0], 0)

    def test_log_only_on_success(self):
        before = len(self.log.entries)
        self.assertRaises(InvalidInputError, self.cost, -1)
        self.assertEqual(len(self.log.entries), before)


if __name__ == "__main__":
    unittest.main()
