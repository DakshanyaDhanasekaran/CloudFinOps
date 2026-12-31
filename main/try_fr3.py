from datetime import date

from dao.service_impl import FinOpsService
from util.connections import sql_connection

connection = sql_connection()
service = FinOpsService(connection, None)
for team, cost in service.team_costs(date(2026, 12, 10)).items():
    print(team, cost)
connection.close()
