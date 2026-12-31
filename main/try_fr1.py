"""Run with: python -m main.try_fr1"""
from dao.service_impl import FinOpsService
from entity.models import Resource, Team
from exception.errors import FinOpsError
from util.connections import sql_connection


class PrintLog:
    """Temporary: prints the activity until MongoDB is installed."""

    def write(self, operation, record_id):
        print("  log:", operation, record_id)


connection = sql_connection()
service = FinOpsService(connection, PrintLog())
try:
    team_id = service.add_team(Team("Design", "Nila"))
    print("Team added:", team_id)
    resource_id = service.add_resource(Resource(1, "design-server", "VM"))
    print("Resource added:", resource_id)
    service.tag_resource(resource_id, "team", "Design")
    print("Resource tagged.")
except FinOpsError as error:
    print("Not done:", error)
connection.close()