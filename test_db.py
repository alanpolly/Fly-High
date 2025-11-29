import mysql.connector

try:
    conn = mysql.connector.connect(
        host='localhost',
        user='root',
        password='root123',
        database='airport_management_base'
    )
    cursor = conn.cursor(dictionary=True)
    
    # Check flights with seats
    cursor.execute("SELECT COUNT(*) as cnt FROM flights WHERE available_seats > 0")
    result = cursor.fetchone()
    print(f"Flights with available seats: {result['cnt']}")
    
    # Check all flights
    cursor.execute("SELECT flight_id, flight_number, source, destination, available_seats, price FROM flights LIMIT 5")
    flights = cursor.fetchall()
    print("\nSample flights:")
    for f in flights:
        print(f"  {f['flight_number']}: {f['source']} → {f['destination']}, Seats: {f['available_seats']}, Price: {f['price']}")
    
    # Check bookings
    cursor.execute("SELECT COUNT(*) as cnt FROM bookings")
    result = cursor.fetchone()
    print(f"\nTotal bookings: {result['cnt']}")
    
    cursor.close()
    conn.close()
    print("\n✅ Database connection successful!")
    
except Exception as e:
    print(f"❌ Error: {e}")
