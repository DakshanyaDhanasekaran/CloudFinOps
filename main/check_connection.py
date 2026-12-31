from util.connections import sql_connection

connection = sql_connection()
cursor = connection.cursor()
cursor.execute("SELECT COUNT(*) FROM CostRecord")
print("SQL Server connected. Cost records:", cursor.fetchone()[0])
connection.close()
