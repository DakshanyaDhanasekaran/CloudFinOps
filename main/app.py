from datetime import date

from dao.service_impl import FinOpsService
from entity.models import Budget, CloudAccount, CostRecord, Resource, Team
from exception.errors import FinOpsError
from util.connections import sql_connection


class PrintLog:
    """Temporary: prints the activity until MongoDB is installed."""

    def write(self, operation, record_id):
        print("  log:", operation, record_id)


def ask_date(prompt):
    text = input(prompt + " (YYYY-MM-DD, Enter = today): ").strip()
    return date.fromisoformat(text) if text else date.today()


def add_account(s):
    account = CloudAccount(input("Name: "), input("Provider: "))
    print("Account ID:", s.add_account(account))


def add_team(s):
    print("Team ID:", s.add_team(Team(input("Team name: "), input("Owner: "))))


def add_resource(s):
    resource = Resource(int(input("Account ID: ")), input("Name: "), input("Type: "))
    print("Resource ID:", s.add_resource(resource))


def tag(s):
    s.tag_resource(int(input("Resource ID: ")), input("Tag key: "), input("Tag value: "))
    print("Tagged.")


def add_cost(s):
    record = CostRecord(int(input("Resource ID: ")), ask_date("Date"),
                        float(input("Cost: ")), float(input("Utilisation %: ")))
    print("Cost ID:", s.add_cost(record))


def set_budget(s):
    budget = Budget(int(input("Team ID: ")), ask_date("Any date in the month"),
                    float(input("Budget amount: ")))
    print("Budget ID:", s.set_budget(budget))


def check_budget(s):
    r = s.check_budget(int(input("Team ID: ")), ask_date("As of"))
    print(r["team"], "spent", r["spent"], "used %", r["percent"],
          "forecast", r["forecast"])
    for limit in r["new_alerts"]:
        print("ALERT: budget crossed", limit, "%")


def recommend(s):
    print("Created:", s.create_recommendations(ask_date("As of")))
    for rec_id, resource_id, saving, status in s.recommendations():
        print(rec_id, "resource", resource_id, "saving", saving, status)


def change_status(s):
    rec_id = int(input("Recommendation ID: "))
    status = input("New status (Accepted/Applied/Rejected): ").strip().title()
    s.change_status(rec_id, status)
    print("Updated.")


def reports(s):
    as_of = ask_date("As of")
    print("R1 cost per team:", s.team_costs(as_of))
    print("R2 top resources:", s.top_resources(as_of))
    print("R3 identified, realised:", s.savings_report())


MENU = [("Add cloud account", add_account), ("Add team", add_team),
        ("Add resource", add_resource), ("Tag resource", tag),
        ("Record daily cost", add_cost), ("Set budget", set_budget),
        ("Check budget", check_budget), ("Recommendations", recommend),
        ("Change recommendation status", change_status), ("Reports", reports)]


def run(service):
    while True:
        print("\n=== Cloud FinOps Cost Optimiser ===")
        for number, (label, _) in enumerate(MENU, 1):
            print(number, label)
        print("0 Exit")
        try:
            choice = input("Choose: ").strip()
            if choice == "0":
                break
            if not choice.isdigit() or not 1 <= int(choice) <= len(MENU):
                print("Please choose a number from the menu.")
                continue
            MENU[int(choice) - 1][1](service)
        except FinOpsError as error:
            print("Not done:", error)
        except ValueError:
            print("Not done: please type a valid number or date.")
        except (EOFError, KeyboardInterrupt):
            break
        except Exception as error:
            print("Database problem:", error)


connection = sql_connection()
run(FinOpsService(connection, PrintLog()))
connection.close()
