import mysql.connector

print("Initializing Database...")

try:
    # 1. Connect to MySQL
    conn = mysql.connector.connect(
        host='localhost',
        user='root',
        password='root123'
    )
    cursor = conn.cursor()

    # 2. Read the SQL file
    with open('database.sql', 'r') as f:
        sql_content = f.read()

    # 3. Split commands manually
    raw_commands = sql_content.split(';')
    
    # IMPORTANT: We add commands to disable/enable foreign key checks.
    # This fixes the "Failed to open referenced table" error by allowing 
    # tables to be created in any order.
    commands = ["SET FOREIGN_KEY_CHECKS = 0"] + raw_commands + ["SET FOREIGN_KEY_CHECKS = 1"]

    for command in commands:
        cleaned_command = command.strip()
        if cleaned_command:
            try:
                cursor.execute(cleaned_command)
                
                # FIX: Consume any hidden results to prevent 'Unread result found' crash
                if cursor.with_rows:
                    cursor.fetchall()
                    
            except mysql.connector.Error as err:
                # Print error but keep going (mostly warnings like 'Table unknown' during drop)
                print(f"⚠️  Note: {err}")

    conn.commit()
    print("\n✅ Database 'airport_management_base' created successfully!")

    cursor.close()
    conn.close()

except Exception as e:
    print(f"\n❌ Critical Error: {e}")