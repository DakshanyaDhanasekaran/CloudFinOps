from datetime import date

from dao.service_impl import FinOpsService
from exception.errors import FinOpsError
from util.connections import sql_connection


class PrintLog:
    def write(self, operation, record_id):
        print("  log:", operation, record_id)


connection = sql_connection()
service = FinOpsService(connection, PrintLog())
created = service.create_recommendations(date(2026, 12, 10))
print("Created:", created)
if created:
    try:
        service.change_status(created[0], "Applied")
    except FinOpsError as error:
        print("Not done:", error)
    service.change_status(created[0], "Accepted")
    service.change_status(created[0], "Applied")
print("R3 (identified, realised):", service.savings_report())
print("R2:", service.top_resources(date(2026, 12, 10))[:3])
connection.close()
