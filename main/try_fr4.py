from datetime import date

from dao.service_impl import FinOpsService
from util.connections import sql_connection


class PrintLog:
    def write(self, operation, record_id):
        print("  log:", operation, record_id)


connection = sql_connection()
service = FinOpsService(connection, PrintLog())
print(service.check_budget(1, date(2026, 12, 10)))
connection.close()
