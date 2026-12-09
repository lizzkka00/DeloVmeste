import sqlite3

connection = sqlite3.connect("instance/delovmeste.db")
cursor = connection.cursor()

tables = ["users", "projects", "tasks", "comments"]

for table in tables:
    print("\n" + "=" * 50)
    print(f"ТАБЛИЦА: {table}")
    print("=" * 50)

    cursor.execute(f"SELECT * FROM {table}")
    columns = [description[0] for description in cursor.description]

    print(" | ".join(columns))

    rows = cursor.fetchall()

    for row in rows:
        print(" | ".join(str(value) for value in row))

    print(f"\nВсего записей: {len(rows)}")

connection.close()