from dao.service import IFinOpsService
from datetime import date

from exception.errors import (DuplicateRecordError, InvalidInputError,
                              InvalidStatusError, NotFoundError)
import calendar

THRESHOLDS = (80, 100)   # alert percentages

LOW_UTILISATION = 20   # below this %, a machine is idle
NEXT_STATUS = {"Open": ("Accepted", "Rejected"),
               "Accepted": ("Applied", "Rejected")}

def required(text):
    if not text or not text.strip():
        raise InvalidInputError("This value cannot be empty.")
    return text.strip()


class FinOpsService(IFinOpsService):
    def __init__(self, connection, log):
        self.db = connection
        self.log = log

    # ---------- small helpers ----------
    def _rows(self, sql, *values):
        cursor = self.db.cursor()
        cursor.execute(sql, values)
        return cursor.fetchall()

    def _insert(self, cursor, sql, values):
        cursor.execute(sql, values)
        if getattr(cursor, "lastrowid", None):      # SQLite (tests)
            return cursor.lastrowid
        cursor.execute("SELECT @@IDENTITY")         # SQL Server
        return int(cursor.fetchone()[0])

    def _save(self, sql, values):
        """Run one INSERT in its own transaction and return the new ID."""
        try:
            new_id = self._insert(self.db.cursor(), sql, values)
            self.db.commit()
            return new_id
        except Exception:
            self.db.rollback()
            raise

    def _must_exist(self, table, column, value):
        if not self._rows(f"SELECT 1 FROM {table} WHERE {column} = ?", value):
            raise NotFoundError(f"{table} with ID {value} was not found.")

    def _must_be_new(self, table, column, value):
        if self._rows(f"SELECT 1 FROM {table} WHERE {column} = ?", value):
            raise DuplicateRecordError(f"{value} already exists.")

    # ---------- FR1: register and tag ----------
    def add_account(self, account):
        name, provider = required(account.account_name), required(account.provider)
        self._must_be_new("CloudAccount", "AccountName", name)
        new_id = self._save(
            "INSERT INTO CloudAccount (AccountName, Provider) VALUES (?, ?)",
            (name, provider))
        self.log.write("ADD_ACCOUNT", new_id)
        return new_id

    def add_team(self, team):
        name, owner = required(team.team_name), required(team.owner_name)
        self._must_be_new("Team", "TeamName", name)
        new_id = self._save(
            "INSERT INTO Team (TeamName, OwnerName) VALUES (?, ?)", (name, owner))
        self.log.write("ADD_TEAM", new_id)
        return new_id

    def add_resource(self, resource):
        name, kind = required(resource.resource_name), required(resource.resource_type)
        self._must_exist("CloudAccount", "AccountID", resource.account_id)
        new_id = self._save(
            "INSERT INTO Resource (AccountID, ResourceName, ResourceType) "
            "VALUES (?, ?, ?)", (resource.account_id, name, kind))
        self.log.write("ADD_RESOURCE", new_id)
        return new_id

    def tag_resource(self, resource_id, key, value):
        key, value = required(key).lower(), required(value)
        self._must_exist("Resource", "ResourceID", resource_id)
        team_id = None
        if key == "team":
            found = self._rows("SELECT TeamID FROM Team WHERE TeamName = ?", value)
            if not found:
                raise NotFoundError(f"Team {value} was not found.")
            team_id = found[0][0]
            if self._rows(
                    "SELECT 1 FROM ResourceTag rt JOIN Tag t ON t.TagID = rt.TagID "
                    "WHERE rt.ResourceID = ? AND t.TagKey = 'team'", resource_id):
                raise DuplicateRecordError("This resource already has a team tag.")
        tag = self._rows(
            "SELECT TagID FROM Tag WHERE TagKey = ? AND TagValue = ?", key, value)
        if tag and self._rows(
                "SELECT 1 FROM ResourceTag WHERE ResourceID = ? AND TagID = ?",
                resource_id, tag[0][0]):
            raise DuplicateRecordError("This resource already has that tag.")

        # Transaction: the new tag and its link are saved together or not at all
        try:
            cursor = self.db.cursor()
            tag_id = tag[0][0] if tag else self._insert(
                cursor, "INSERT INTO Tag (TagKey, TagValue, TeamID) VALUES (?, ?, ?)",
                (key, value, team_id))
            cursor.execute(
                "INSERT INTO ResourceTag (ResourceID, TagID) VALUES (?, ?)",
                (resource_id, tag_id))
            self.db.commit()
        except Exception:
            self.db.rollback()
            raise
        self.log.write("TAG_RESOURCE", resource_id)

    # ---------- FR2: daily cost ----------
    def add_cost(self, record):
        if record.amount < 0:
            raise InvalidInputError("Cost cannot be negative.")
        if not 0 <= record.utilisation <= 100:
            raise InvalidInputError("Utilisation must be from 0 to 100.")
        self._must_exist("Resource", "ResourceID", record.resource_id)
        if self._rows(
                "SELECT 1 FROM CostRecord WHERE ResourceID = ? AND CostDate = ?",
                record.resource_id, record.cost_date):
            raise DuplicateRecordError(
                "Cost for this resource and day already exists.")  # BR1
        new_id = self._save(
            "INSERT INTO CostRecord (ResourceID, CostDate, Amount, AvgUtilisation) "
            "VALUES (?, ?, ?, ?)",
            (record.resource_id, record.cost_date, record.amount, record.utilisation))
        self.log.write("ADD_COST", new_id)
        return new_id

    # ---------- coming in the next steps ----------
    def set_budget(self, budget):
        if budget.amount <= 0:
            raise InvalidInputError("Budget must be more than zero.")
        self._must_exist("Team", "TeamID", budget.team_id)
        month = budget.month.replace(day=1)
        if self._rows("SELECT 1 FROM Budget WHERE TeamID = ? AND BudgetMonth = ?",
                      budget.team_id, month):
            raise DuplicateRecordError("This team already has a budget for that month.")
        new_id = self._save(
            "INSERT INTO Budget (TeamID, BudgetMonth, Amount) VALUES (?, ?, ?)",
            (budget.team_id, month, budget.amount))
        self.log.write("SET_BUDGET", new_id)
        return new_id

    def check_budget(self, team_id, as_of):
        found = self._rows(
            "SELECT b.BudgetID, b.Amount, t.TeamName FROM Budget b "
            "JOIN Team t ON t.TeamID = b.TeamID "
            "WHERE b.TeamID = ? AND b.BudgetMonth = ?",
            team_id, as_of.replace(day=1))
        if not found:
            raise NotFoundError("No budget for this team in this month.")
        budget_id, amount, name = found[0]
        spent = self.team_costs(as_of).get(name, 0.0)
        percent = spent * 100 / float(amount)
        days = calendar.monthrange(as_of.year, as_of.month)[1]
        forecast = spent / as_of.day * days

        new_alerts = []
        for limit in THRESHOLDS:
            already = self._rows(
                "SELECT 1 FROM Alert WHERE BudgetID = ? AND ThresholdPercent = ?",
                budget_id, limit)
            if percent >= limit and not already:          # BR3
                self._save(
                    "INSERT INTO Alert (BudgetID, ThresholdPercent) VALUES (?, ?)",
                    (budget_id, limit))
                self.log.write("RAISE_ALERT", budget_id)
                new_alerts.append(limit)
        return {"team": name, "spent": spent, "percent": round(percent, 2),
                "forecast": round(forecast, 2), "new_alerts": new_alerts}

    def create_recommendations(self, as_of):
        idle = self._rows(
            "SELECT ResourceID, SUM(Amount) FROM CostRecord "
            "WHERE CostDate BETWEEN ? AND ? "
            "GROUP BY ResourceID HAVING AVG(AvgUtilisation) < ?",
            as_of.replace(day=1), as_of, LOW_UTILISATION)
        created = []
        for resource_id, total in idle:
            if self._rows("SELECT 1 FROM Recommendation WHERE ResourceID = ? "
                          "AND Status IN ('Open', 'Accepted')", resource_id):
                continue
            new_id = self._save(
                "INSERT INTO Recommendation (ResourceID, Description, "
                "EstimatedSaving, Status, CreatedDate) VALUES (?, ?, ?, 'Open', ?)",
                (resource_id, "Low utilisation: resize or stop",
                 round(float(total) / 2, 2), date.today()))
            self.log.write("ADD_RECOMMENDATION", new_id)
            created.append(new_id)
        return created

    def recommendations(self):
        return self._rows(
            "SELECT RecommendationID, ResourceID, EstimatedSaving, Status "
            "FROM Recommendation ORDER BY RecommendationID")

    def change_status(self, recommendation_id, new_status):
        found = self._rows(
            "SELECT Status, EstimatedSaving FROM Recommendation "
            "WHERE RecommendationID = ?", recommendation_id)
        if not found:
            raise NotFoundError("Recommendation not found.")
        current, saving = found[0]
        if new_status not in NEXT_STATUS.get(current, ()):          # BR4
            raise InvalidStatusError(f"Cannot change {current} to {new_status}.")
        realised = saving if new_status == "Applied" else None
        try:
            self.db.cursor().execute(
                "UPDATE Recommendation SET Status = ?, RealisedSaving = ? "
                "WHERE RecommendationID = ?",
                (new_status, realised, recommendation_id))
            self.db.commit()
        except Exception:
            self.db.rollback()
            raise
        self.log.write("CHANGE_STATUS", recommendation_id)

    def team_costs(self, as_of):
        """FR3: month-to-date cost per team. BR2: no team tag means Unallocated."""
        rows = self._rows(
            "SELECT COALESCE(t.TeamName, 'Unallocated'), SUM(c.Amount) "
            "FROM CostRecord c "
            "LEFT JOIN (SELECT rt.ResourceID, g.TeamID FROM ResourceTag rt "
            "JOIN Tag g ON g.TagID = rt.TagID WHERE g.TeamID IS NOT NULL) x "
            "ON x.ResourceID = c.ResourceID "
            "LEFT JOIN Team t ON t.TeamID = x.TeamID "
            "WHERE c.CostDate BETWEEN ? AND ? "
            "GROUP BY COALESCE(t.TeamName, 'Unallocated')",
            as_of.replace(day=1), as_of)
        return {name: float(total) for name, total in rows}

    def top_resources(self, as_of):
        rows = self._rows(
            "SELECT r.ResourceName, SUM(c.Amount) AS Total FROM CostRecord c "
            "JOIN Resource r ON r.ResourceID = c.ResourceID "
            "WHERE c.CostDate BETWEEN ? AND ? "
            "GROUP BY r.ResourceID, r.ResourceName ORDER BY Total DESC",
            as_of.replace(day=1), as_of)
        return [(name, float(total)) for name, total in rows[:10]]

    def savings_report(self):
        row = self._rows(
            "SELECT COALESCE(SUM(EstimatedSaving), 0), "
            "COALESCE(SUM(RealisedSaving), 0) "
            "FROM Recommendation WHERE Status <> 'Rejected'")[0]
        return float(row[0]), float(row[1])