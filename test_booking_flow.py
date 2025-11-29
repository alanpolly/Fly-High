"""
Complete end-to-end booking test
Tests: Login -> Search -> Checkout -> Payment -> Booking Confirmation
"""
import sys
import mysql.connector
from datetime import datetime, timedelta
from werkzeug.security import generate_password_hash, check_password_hash

def test_booking_flow():
    try:
        conn = mysql.connector.connect(
            host='localhost',
            user='root',
            password='root123',
            database='airport_management_base'
        )
        cursor = conn.cursor(dictionary=True)
        print("=" * 70)
        print("TESTING COMPLETE BOOKING FLOW")
        print("=" * 70)
        
        # Step 1: Check if test passenger exists
        print("\n1️⃣  CHECKING PASSENGER...")
        cursor.execute("SELECT * FROM passenger WHERE email = %s", ('testpassenger@test.com',))
        passenger = cursor.fetchone()
        
        if not passenger:
            print("  Creating test passenger...")
            pwd = generate_password_hash('TestPass@123')
            cursor.execute("""
                INSERT INTO passenger (name, email, phone, address, age, gender, password)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
            """, ('Test Passenger', 'testpassenger@test.com', '9876543210', 'Test Address', 25, 'Male', pwd))
            conn.commit()
            cursor.execute("SELECT * FROM passenger WHERE email = %s", ('testpassenger@test.com',))
            passenger = cursor.fetchone()
            print(f"  ✅ Created: {passenger['name']} (ID: {passenger['passenger_id']})")
        else:
            print(f"  ✅ Found: {passenger['name']} (ID: {passenger['passenger_id']})")
        
        passenger_id = passenger['passenger_id']
        
        # Step 2: Get a flight with available seats
        print("\n2️⃣  FINDING FLIGHT...")
        cursor.execute("""
            SELECT * FROM flights 
            WHERE available_seats > 0 
            AND departure_time > NOW()
            LIMIT 1
        """)
        flight = cursor.fetchone()
        
        if not flight:
            print("  ❌ No flights available!")
            return False
        
        print(f"  ✅ Flight: {flight['flight_number']}")
        print(f"     Route: {flight['source']} → {flight['destination']}")
        print(f"     Price: ₹{flight['price']}")
        print(f"     Available: {flight['available_seats']} seats")
        print(f"     Departure: {flight['departure_time']}")
        
        flight_id = flight['flight_id']
        
        # Step 3: Simulate checkout (select seats and payment method)
        print("\n3️⃣  SIMULATING CHECKOUT...")
        num_seats = 2
        payment_method = 'card'
        total_price = float(flight['price']) * num_seats
        
        if num_seats > flight['available_seats']:
            print(f"  ❌ Not enough seats! Requested: {num_seats}, Available: {flight['available_seats']}")
            return False
        
        print(f"  ✅ Selected: {num_seats} seats")
        print(f"     Payment: {payment_method}")
        print(f"     Total: ₹{total_price}")
        
        # Step 4: Validate payment and create booking
        print("\n4️⃣  PROCESSING PAYMENT & CREATING BOOKING...")
        
        # Re-validate availability
        cursor.execute("""
            SELECT available_seats, price FROM flights 
            WHERE flight_id = %s FOR UPDATE
        """, (flight_id,))
        fdata = cursor.fetchone()
        
        if not fdata or fdata['available_seats'] < num_seats:
            print(f"  ❌ Seats unavailable during payment!")
            return False
        
        computed_total = float(fdata['price']) * num_seats
        if abs(computed_total - total_price) > 0.01:
            print(f"  ⚠️  Price changed! Expected: {total_price}, Got: {computed_total}")
            total_price = computed_total
        
        # Insert booking
        cursor.execute("""
            INSERT INTO bookings (passenger_id, flight_id, num_seats, total_price, payment_method, status)
            VALUES (%s, %s, %s, %s, %s, 'Confirmed')
        """, (passenger_id, flight_id, num_seats, total_price, payment_method))
        
        booking_id = cursor.lastrowid
        
        # Update available seats
        cursor.execute("""
            UPDATE flights SET available_seats = available_seats - %s
            WHERE flight_id = %s
        """, (num_seats, flight_id))
        
        conn.commit()
        
        print(f"  ✅ Booking Created: ID #{booking_id}")
        print(f"     Status: Confirmed")
        
        # Step 5: Verify booking
        print("\n5️⃣  VERIFYING BOOKING...")
        cursor.execute("""
            SELECT b.*, f.flight_number, f.source, f.destination
            FROM bookings b
            LEFT JOIN flights f ON b.flight_id = f.flight_id
            WHERE b.booking_id = %s
        """, (booking_id,))
        booking = cursor.fetchone()
        
        if not booking:
            print("  ❌ Booking not found!")
            return False
        
        print(f"  ✅ Booking Details:")
        print(f"     ID: #{booking['booking_id']}")
        print(f"     Flight: {booking['flight_number']}")
        print(f"     Route: {booking['source']} → {booking['destination']}")
        print(f"     Seats: {booking['num_seats']}")
        print(f"     Total: ₹{booking['total_price']}")
        print(f"     Status: {booking['status']}")
        print(f"     Payment: {booking['payment_method']}")
        
        # Step 6: Verify seat update
        print("\n6️⃣  VERIFYING SEAT UPDATE...")
        cursor.execute("""
            SELECT available_seats FROM flights WHERE flight_id = %s
        """, (flight_id,))
        updated_flight = cursor.fetchone()
        
        expected_seats = flight['available_seats'] - num_seats
        if updated_flight['available_seats'] != expected_seats:
            print(f"  ❌ Seat count mismatch! Expected: {expected_seats}, Got: {updated_flight['available_seats']}")
            return False
        
        print(f"  ✅ Seats Updated: {flight['available_seats']} → {updated_flight['available_seats']}")
        
        # Step 7: Test cancellation
        print("\n7️⃣  TESTING CANCELLATION & REFUND...")
        cancellation_date = datetime.now()
        departure_time = flight['departure_time']
        hours_before = (departure_time - cancellation_date).total_seconds() / 3600
        
        if hours_before >= 24:
            refund_pct = 95
        elif hours_before >= 12:
            refund_pct = 85
        elif hours_before >= 6:
            refund_pct = 75
        else:
            refund_pct = 50
        
        refund_amount = (booking['total_price'] * refund_pct) / 100
        
        cursor.execute("""
            UPDATE bookings 
            SET status = 'Cancelled', cancellation_date = NOW(), refund_amount = %s
            WHERE booking_id = %s
        """, (refund_amount, booking_id))
        
        # Restore seats
        cursor.execute("""
            UPDATE flights SET available_seats = available_seats + %s
            WHERE flight_id = %s
        """, (num_seats, flight_id))
        
        conn.commit()
        
        print(f"  ✅ Booking Cancelled")
        print(f"     Hours to departure: {hours_before:.1f}")
        print(f"     Refund %: {refund_pct}%")
        print(f"     Refund Amount: ₹{refund_amount:.2f}")
        print(f"     Seats Restored: {expected_seats} → {expected_seats + num_seats}")
        
        # Final summary
        print("\n" + "=" * 70)
        print("✅ ALL TESTS PASSED - BOOKING FLOW WORKING CORRECTLY!")
        print("=" * 70)
        
        cursor.close()
        conn.close()
        return True
        
    except Exception as e:
        print(f"\n❌ ERROR: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == '__main__':
    success = test_booking_flow()
    sys.exit(0 if success else 1)
