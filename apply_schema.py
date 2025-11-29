"""
Apply missing database schema columns (fixed)
"""
import mysql.connector

def apply_schema():
    try:
        conn = mysql.connector.connect(
            host='localhost',
            user='root',
            password='root123',
            database='airport_management_base'
        )
        cursor = conn.cursor()
        
        print("=" * 70)
        print("APPLYING MISSING SCHEMA COLUMNS")
        print("=" * 70)
        
        # Check which columns exist
        cursor.execute("SHOW COLUMNS FROM bookings")
        booking_cols = {col[0] for col in cursor.fetchall()}
        
        cursor.execute("SHOW COLUMNS FROM flights")
        flight_cols = {col[0] for col in cursor.fetchall()}
        
        cursor.execute("SHOW COLUMNS FROM passenger")
        passenger_cols = {col[0] for col in cursor.fetchall()}
        
        # Apply bookings columns
        print("\n📋 BOOKINGS table:")
        bookings_to_add = [
            ('num_seats', "ALTER TABLE bookings ADD COLUMN num_seats INT DEFAULT 1"),
            ('total_price', "ALTER TABLE bookings ADD COLUMN total_price DECIMAL(10,2)"),
            ('payment_method', "ALTER TABLE bookings ADD COLUMN payment_method VARCHAR(50)"),
            ('refund_amount', "ALTER TABLE bookings ADD COLUMN refund_amount DECIMAL(10,2)"),
            ('cancellation_date', "ALTER TABLE bookings ADD COLUMN cancellation_date TIMESTAMP NULL"),
        ]
        
        for col_name, stmt in bookings_to_add:
            if col_name not in booking_cols:
                try:
                    cursor.execute(stmt)
                    conn.commit()
                    print(f"   ✅ Added column: {col_name}")
                except Exception as e:
                    print(f"   ⚠️  {col_name}: {e}")
            else:
                print(f"   ✓ {col_name}: already exists")
        
        # Apply flights columns
        print("\n✈️  FLIGHTS table:")
        flights_to_add = [
            ('departure_gate', "ALTER TABLE flights ADD COLUMN departure_gate VARCHAR(20)"),
            ('arrival_gate', "ALTER TABLE flights ADD COLUMN arrival_gate VARCHAR(20)"),
            ('status', "ALTER TABLE flights ADD COLUMN status VARCHAR(50) DEFAULT 'Scheduled'"),
            ('current_location', "ALTER TABLE flights ADD COLUMN current_location VARCHAR(255)"),
        ]
        
        for col_name, stmt in flights_to_add:
            if col_name not in flight_cols:
                try:
                    cursor.execute(stmt)
                    conn.commit()
                    print(f"   ✅ Added column: {col_name}")
                except Exception as e:
                    print(f"   ⚠️  {col_name}: {e}")
            else:
                print(f"   ✓ {col_name}: already exists")
        
        # Apply passenger columns
        print("\n👤 PASSENGER table:")
        passenger_to_add = [
            ('card_number', "ALTER TABLE passenger ADD COLUMN card_number VARCHAR(255)"),
            ('card_holder_name', "ALTER TABLE passenger ADD COLUMN card_holder_name VARCHAR(100)"),
            ('card_expiry', "ALTER TABLE passenger ADD COLUMN card_expiry VARCHAR(10)"),
            ('upi_id', "ALTER TABLE passenger ADD COLUMN upi_id VARCHAR(100)"),
        ]
        
        for col_name, stmt in passenger_to_add:
            if col_name not in passenger_cols:
                try:
                    cursor.execute(stmt)
                    conn.commit()
                    print(f"   ✅ Added column: {col_name}")
                except Exception as e:
                    print(f"   ⚠️  {col_name}: {e}")
            else:
                print(f"   ✓ {col_name}: already exists")
        
        # Verify
        print("\n" + "=" * 70)
        print("VERIFYING SCHEMA")
        print("=" * 70)
        
        cursor.execute("DESC bookings")
        cols = cursor.fetchall()
        print(f"\n📋 BOOKINGS: {len(cols)} columns")
        required = ['num_seats', 'total_price', 'payment_method', 'refund_amount', 'cancellation_date']
        found = [col[0] for col in cols]
        for req in required:
            status = "✅" if req in found else "❌"
            print(f"   {status} {req}")
        
        cursor.execute("DESC flights")
        cols = cursor.fetchall()
        print(f"\n✈️  FLIGHTS: {len(cols)} columns")
        required = ['departure_gate', 'arrival_gate', 'status', 'current_location']
        found = [col[0] for col in cols]
        for req in required:
            status = "✅" if req in found else "❌"
            print(f"   {status} {req}")
        
        cursor.close()
        conn.close()
        
        print("\n" + "=" * 70)
        print("✅ SCHEMA UPDATE COMPLETE")
        print("=" * 70)
        return True
        
    except Exception as e:
        print(f"\n❌ ERROR: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == '__main__':
    apply_schema()
