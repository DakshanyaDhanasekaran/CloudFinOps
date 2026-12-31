"""Run with: python -m main.try_fr2"""
from datetime import date

from dao.service_impl import FinOpsService
from entity.models import CostRecord
from exception.errors import FinOpsError
from util.connections import sql_connection


class PrintLog:
    """Temporary: prints the activity until MongoDB is installed."""

    def write(self, operation, record_id):
        print("  log:", operation, record_id)


connection = sql_connection()
service = FinOpsService(connection, PrintLog())
try:
    # resource 1, 11 December, cost 250, used 40 percent
    cost_id = service.add_cost(CostRecord(1, date(2026, 12, 11), 250, 40))
    print("Cost saved:", cost_id)
except FinOpsError as error:
    print("Not done:", error)
connection.close()