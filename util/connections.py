import configparser
from pathlib import Path

CONFIG = Path(__file__).resolve().parent.parent / "config.ini"


def read_property(section, key):
    parser = configparser.ConfigParser()
    if not parser.read(CONFIG):
        raise FileNotFoundError("config.ini is missing in the project folder.")
    return parser[section][key]


def sql_connection():
    import pyodbc
    return pyodbc.connect(
        f"DRIVER={{{read_property('sqlserver', 'driver')}}};"
        f"SERVER={read_property('sqlserver', 'server')};"
        f"DATABASE={read_property('sqlserver', 'database')};"
        "Trusted_Connection=yes;TrustServerCertificate=yes;")


def log_collection():
    from pymongo import MongoClient
    client = MongoClient(read_property("mongodb", "uri"), serverSelectionTimeoutMS=3000)
    client.admin.command("ping")
    return client[read_property("mongodb", "database")]["activity_log"]
    