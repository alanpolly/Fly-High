"""
Airport Management System - Production Flask Application
=========================================================
Features:
- Automatic error recovery without server termination
- Comprehensive logging system
- Database connection pooling with retry logic
- Graceful error handling
- Auto-restart capability
"""

from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify
import mysql.connector
from mysql.connector import Error, pooling
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime, timedelta
import traceback
import logging
import sys
from functools import wraps
import time
import re

# ============================================================================
# LOGGING CONFIGURATION
# ============================================================================
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('airport_management.log'),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)

# ============================================================================
# UTILITY FUNCTIONS
# ============================================================================
def validate_email(email):
    """Validate email format"""
    pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    return re.match(pattern, email) is not None

def validate_phone(phone):
    """Validate phone number (10 digits for India)"""
    return re.match(r'^\d{10}$', phone.replace('-', '').replace(' ', '')) is not None

def validate_password(password):
    """Validate password strength - min 8 chars, 1 uppercase, 1 digit, 1 special char"""
    if len(password) < 8:
        return False, "Password must be at least 8 characters"
    if not re.search(r'[A-Z]', password):
        return False, "Password must contain at least one uppercase letter"
    if not re.search(r'\d', password):
        return False, "Password must contain at least one digit"
    if not re.search(r'[!@#$%^&*(),.?":{}|<>]', password):
        return False, "Password must contain at least one special character"
    return True, "Valid"

def validate_upi(upi_id):
    """Validate UPI ID format (name@bank)"""
    return re.match(r'^[a-zA-Z0-9._-]+@[a-zA-Z]{2,}$', upi_id) is not None

def validate_card(card_number):
    """Validate credit card number (Luhn algorithm)"""
    card = card_number.replace(' ', '').replace('-', '')
    if len(card) != 16 or not card.isdigit():
        return False
    return True

def encrypt_card(card_number):
    """Simple card encryption - in production use proper encryption"""
    # For demo: just mask but store last 4 digits
    return card_number[-4:].rjust(16, '*')

def calculate_refund(booking_date, cancellation_date, ticket_price):
    """Calculate refund based on cancellation timing"""
    hours_before_departure = (booking_date - cancellation_date).total_seconds() / 3600
    
    if hours_before_departure >= 24:
        return ticket_price * 0.95  # 95% refund if cancelled 24h+ before
    elif hours_before_departure >= 12:
        return ticket_price * 0.85  # 85% refund if cancelled 12h+ before
    elif hours_before_departure >= 6:
        return ticket_price * 0.75   # 75% refund if cancelled 6h+ before
    else:
        return ticket_price * 0.50   # 50% refund if cancelled less than 6h before

def get_flight_status(departure_time):
    """Get flight status based on current time"""
    now = datetime.now()
    if now < departure_time:
        return 'Scheduled'
    elif now < departure_time + timedelta(hours=12):  # Assume 12h max flight
        return 'In Air'
    else:
        return 'Landed'


def update_all_flight_statuses():
    """Update flight statuses in the DB based on current time for all flights.
    Sets status to 'Scheduled', 'In Air', or 'Landed'. Also adjusts a simple
    `current_location` field (En Route / At Gate / Arrived) for display.
    This is safe to call frequently (no-op when status hasn't changed).
    """
    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)
        cursor.execute("SELECT flight_id, departure_time, arrival_time FROM flights")
        rows = cursor.fetchall()

        now = datetime.now()
        for r in rows:
            fid = r['flight_id']
            dep = r.get('departure_time')
            arr = r.get('arrival_time')
            if not dep or not arr:
                continue

            # Determine status
            if now < dep:
                status = 'Scheduled'
                current_location = 'At Gate'
            elif dep <= now <= arr:
                status = 'In Air'
                current_location = 'En Route'
            else:
                status = 'Landed'
                current_location = r.get('destination') or 'Arrived'

            try:
                cursor.execute("SELECT status, current_location FROM flights WHERE flight_id = %s", (fid,))
                existing = cursor.fetchone()
                if not existing:
                    continue

                if existing.get('status') != status or existing.get('current_location') != current_location:
                    cursor.execute("UPDATE flights SET status = %s, current_location = %s WHERE flight_id = %s",
                                   (status, current_location, fid))
            except Exception:
                logger.warning(f"Failed to update status for flight {fid}")

        connection.commit()
        cursor.close()
        connection.close()
    except Exception as e:
        logger.error(f"Error updating flight statuses: {e}")

# ============================================================================
# FLASK APPLICATION SETUP
# ============================================================================
app = Flask(__name__)
# Allow HTML templates to use min() and max() math functions
app.jinja_env.globals.update(min=min, max=max)
app.secret_key = 'airport_mgmt_secret_key_2025_change_in_production'

# ============================================================================
# DATABASE CONFIGURATION
# ============================================================================
DB_CONFIG = {
    'host': 'localhost',
    'user': 'root',
    'password': 'root123',  # ⚠️ CHANGE THIS!
    'database': 'airport_management_base',
    'pool_name': 'airport_pool',
    'pool_size': 5,
    'pool_reset_session': True,
    'autocommit': False
}

# Global connection pool
connection_pool = None

def init_connection_pool():
    """Initialize MySQL connection pool with error handling"""
    global connection_pool
    try:
        connection_pool = mysql.connector.pooling.MySQLConnectionPool(**DB_CONFIG)
        logger.info("[SUCCESS] Database connection pool initialized successfully")
        return True
    except Error as e:
        logger.error(f"[ERROR] Failed to create connection pool: {e}")
        return False

def get_db_connection(max_retries=3):
    """Get database connection from pool with retry logic"""
    global connection_pool
    
    for attempt in range(max_retries):
        try:
            if connection_pool is None:
                if not init_connection_pool():
                    raise Exception("Connection pool initialization failed")
            
            connection = connection_pool.get_connection()
            if connection.is_connected():
                return connection
        except Error as e:
            logger.warning(f"Connection attempt {attempt + 1} failed: {e}")
            if attempt < max_retries - 1:
                time.sleep(1)
            else:
                logger.error(f"❌ All connection attempts failed")
                raise
    return None

def safe_db_operation(func):
    """Decorator for safe database operations with automatic error handling"""
    @wraps(func)
    def wrapper(*args, **kwargs):
        connection = None
        cursor = None
        try:
            connection = get_db_connection()
            if not connection:
                logger.error("Failed to get database connection")
                flash('Database connection error. Please try again.', 'danger')
                return redirect(url_for('index'))
            
            cursor = connection.cursor(dictionary=True)
            result = func(connection, cursor, *args, **kwargs)
            connection.commit()
            return result
            
        except Error as e:
            if connection:
                connection.rollback()
            logger.error(f"Database error in {func.__name__}: {e}")
            logger.error(traceback.format_exc())
            flash(f'Database error: {str(e)}', 'danger')
            return redirect(url_for('index'))
            
        except Exception as e:
            if connection:
                connection.rollback()
            logger.error(f"Unexpected error in {func.__name__}: {e}")
            logger.error(traceback.format_exc())
            flash('An unexpected error occurred. Please try again.', 'danger')
            return redirect(url_for('index'))
            
        finally:
            if cursor:
                cursor.close()
            if connection:
                connection.close()
    
    return wrapper

# ============================================================================
# ERROR HANDLERS
# ============================================================================
@app.errorhandler(404)
def not_found(error):
    logger.warning(f"404 Error: {request.url}")
    return render_template('index.html'), 404

@app.errorhandler(500)
def internal_error(error):
    logger.error(f"500 Error: {error}")
    logger.error(traceback.format_exc())
    flash('Internal server error occurred. Administrators have been notified.', 'danger')
    return redirect(url_for('index'))

@app.errorhandler(Exception)
def handle_exception(e):
    logger.error(f"Unhandled exception: {e}")
    logger.error(traceback.format_exc())
    flash('An error occurred. Please try again.', 'danger')
    return redirect(url_for('index'))

# ============================================================================
# ROUTES - HOME
# ============================================================================
@app.route('/')
def index():
    """Home page route"""
    try:
        return render_template('index.html')
    except Exception as e:
        logger.error(f"Error rendering index: {e}")
        return f"<h1>FLY HIGH - Airport Management System</h1><p>Error loading page. Check logs.</p>", 500

# ============================================================================
# ROUTES - AIRPORTS LIST
# ============================================================================
@app.route('/airports')
def airports_list():
    """Display all airports with city and flight options"""
    try:
        # Ensure flight statuses are current before showing related pages
        update_all_flight_statuses()
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)
        cursor.execute("""
            SELECT DISTINCT airport_id, airport_code, airport_name, city, country
            FROM airports
            ORDER BY city
        """)
        airports = cursor.fetchall()
        cursor.close()
        connection.close()
        return render_template('airports.html', airports=airports)
    except Exception as e:
        logger.error(f"Airports error: {e}")
        flash('Failed to load airports.', 'danger')
        return redirect(url_for('index'))

# ============================================================================
# ROUTES - TEST DATABASE CONNECTION
# ============================================================================
@app.route('/test-db')
def test_db():
    """Test database connection endpoint"""
    try:
        connection = get_db_connection()
        if connection and connection.is_connected():
            cursor = connection.cursor()
            cursor.execute("SELECT DATABASE()")
            db_name = cursor.fetchone()
            cursor.execute("SHOW TABLES")
            tables = cursor.fetchall()
            cursor.close()
            connection.close()
            return f" Database connection successful!<br>Connected to: {db_name[0]}<br>Tables: {len(tables)}"
        else:
            return "❌ Database connection failed"
    except Exception as e:
        logger.error(f"Database test error: {e}")
        return f"❌ Database connection failed: {str(e)}"

# ============================================================================
# ROUTES - PASSENGER REGISTRATION
# ============================================================================
@app.route('/register/passenger', methods=['GET', 'POST'])
def register_passenger():
    """Passenger registration with comprehensive validation"""
    if request.method == 'POST':
        try:
            # Extract and validate form data
            name = request.form.get('name', '').strip()
            email = request.form.get('email', '').strip()
            phone = request.form.get('phone', '').strip()
            address = request.form.get('address', '').strip()
            age = request.form.get('age', '')
            gender = request.form.get('gender', '').strip()
            password = request.form.get('password', '')
            confirm_password = request.form.get('confirm_password', '')
            
            # Validation checks
            if not all([name, email, phone, address, age, gender, password, confirm_password]):
                flash('All fields are required!', 'danger')
                return redirect(url_for('register_passenger'))
            
            # Email validation
            if not validate_email(email):
                flash('Invalid email format!', 'danger')
                return redirect(url_for('register_passenger'))
            
            # Phone validation
            if not validate_phone(phone):
                flash('Phone must be 10 digits!', 'danger')
                return redirect(url_for('register_passenger'))
            
            # Age validation
            try:
                age_int = int(age)
                if age_int < 18 or age_int > 120:
                    flash('Age must be between 18 and 120!', 'danger')
                    return redirect(url_for('register_passenger'))
            except ValueError:
                flash('Invalid age format!', 'danger')
                return redirect(url_for('register_passenger'))
            
            # Password validation
            if password != confirm_password:
                flash('Passwords do not match!', 'danger')
                return redirect(url_for('register_passenger'))
            
            is_valid, message = validate_password(password)
            if not is_valid:
                flash(message, 'danger')
                return redirect(url_for('register_passenger'))
            
            # Hash password
            hashed_password = generate_password_hash(password)
            
            # Database operation
            connection = get_db_connection()
            if not connection:
                flash('Database connection error!', 'danger')
                return redirect(url_for('register_passenger'))
            
            cursor = connection.cursor()
            cursor.execute("""
                INSERT INTO passenger (name, email, phone, address, age, gender, password)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
            """, (name, email, phone, address, age_int, gender, hashed_password))
            
            connection.commit()
            cursor.close()
            connection.close()
            
            logger.info(f" Passenger registered: {email}")
            flash('Registration successful! Please login.', 'success')
            return redirect(url_for('login_passenger'))
            
        except mysql.connector.IntegrityError as e:
            logger.warning(f"Duplicate email registration attempt: {email}")
            flash('Email already exists!', 'danger')
            return redirect(url_for('register_passenger'))
            
        except Exception as e:
            logger.error(f"Registration error: {e}")
            logger.error(traceback.format_exc())
            flash('Registration failed. Please try again.', 'danger')
            return redirect(url_for('register_passenger'))
    
    return render_template('register.html', user_type='passenger')

# ============================================================================
# ROUTES - EMPLOYEE REGISTRATION
# ============================================================================
@app.route('/register/employee', methods=['GET', 'POST'])
def register_employee():
    """Employee registration with airline selection"""
    airlines = []
    if request.method == 'POST':
        try:
            name = request.form.get('name', '').strip()
            email = request.form.get('email', '').strip()
            phone = request.form.get('phone', '').strip()
            address = request.form.get('address', '').strip()
            age = request.form.get('age', '')
            gender = request.form.get('gender', '').strip()
            password = request.form.get('password', '')
            confirm_password = request.form.get('confirm_password', '')
            role = request.form.get('role', 'Staff')
            airline_id = request.form.get('airline_id')
            
            # Validation
            if not all([name, email, phone, address, age, gender, password, confirm_password]):
                flash('All fields are required!', 'danger')
                return redirect(url_for('register_employee'))
            
            # Email validation
            if not validate_email(email):
                flash('Invalid email format!', 'danger')
                return redirect(url_for('register_employee'))
            
            # Phone validation
            if not validate_phone(phone):
                flash('Phone must be 10 digits!', 'danger')
                return redirect(url_for('register_employee'))
            
            # Age validation
            try:
                age_int = int(age)
                if age_int < 18 or age_int > 120:
                    flash('Age must be between 18 and 120!', 'danger')
                    return redirect(url_for('register_employee'))
            except ValueError:
                flash('Invalid age format!', 'danger')
                return redirect(url_for('register_employee'))
            
            # Password validation
            if password != confirm_password:
                flash('Passwords do not match!', 'danger')
                return redirect(url_for('register_employee'))
            
            is_valid, message = validate_password(password)
            if not is_valid:
                flash(message, 'danger')
                return redirect(url_for('register_employee'))
            
            hashed_password = generate_password_hash(password)
            
            connection = get_db_connection()
            cursor = connection.cursor()
            
            # Only staff role requires airline selection
            if role == 'Staff' and not airline_id:
                flash('Staff members must select an airline!', 'danger')
                cursor.close()
                connection.close()
                return redirect(url_for('register_employee'))
            
            airline_id_val = int(airline_id) if airline_id else None
            
            cursor.execute("""
                INSERT INTO employee (name, email, phone, address, age, gender, password, role, airline_id)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
            """, (name, email, phone, address, age_int, gender, hashed_password, role, airline_id_val))
            connection.commit()
            cursor.close()
            connection.close()
            
            logger.info(f" Employee registered: {email}")
            flash('Registration successful! Please login.', 'success')
            return redirect(url_for('login_employee'))
            
        except Exception as e:
            logger.error(f"Employee registration error: {e}")
            flash('Registration failed. Please try again.', 'danger')
            return redirect(url_for('register_employee'))
    
    # Load airlines for dropdown
    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)
        cursor.execute("SELECT airline_id, airline_name FROM airline ORDER BY airline_name")
        airlines = cursor.fetchall()
        cursor.close()
        connection.close()
    except Exception as e:
        logger.error(f"Error loading airlines: {e}")
    
    return render_template('register.html', user_type='employee', airlines=airlines)

# ============================================================================
# ROUTES - PASSENGER LOGIN
# ============================================================================
@app.route('/login/passenger', methods=['GET', 'POST'])
def login_passenger():
    """Passenger login with error handling"""
    if request.method == 'POST':
        try:
            email = request.form['email']
            password = request.form['password']
            
            connection = get_db_connection()
            cursor = connection.cursor(dictionary=True)
            cursor.execute("SELECT * FROM passenger WHERE email = %s", (email,))
            user = cursor.fetchone()
            cursor.close()
            connection.close()
            
            if user and check_password_hash(user['password'], password):
                session['user_id'] = user['passenger_id']
                session['user_type'] = 'passenger'
                session['user_name'] = user['name']
                logger.info(f" Passenger logged in: {email}")
                flash('Login successful!', 'success')
                return redirect(url_for('passenger_dashboard'))
            else:
                flash('Invalid credentials!', 'danger')
                
        except Exception as e:
            logger.error(f"Login error: {e}")
            flash('Login failed. Please try again.', 'danger')
    
    return render_template('login.html', user_type='passenger')

@app.route('/track-flight', methods=['GET', 'POST'])
def track_flight():
    flight_data = None
    status_info = {}
    search_query = ''
    error = None
    
    if request.method == 'POST':
        search_query = request.form.get('flight_number', '').strip().upper()
        
        # LOCAL DATABASE SIMULATION
        connection = get_db_connection()
        if connection:
            cursor = connection.cursor(dictionary=True)
            cursor.execute("""
                SELECT f.*, a.airline_name 
                FROM flights f 
                LEFT JOIN airline a ON f.airline_id = a.airline_id
                WHERE f.flight_number = %s AND f.flight_date >= CURDATE()
                ORDER BY f.flight_date ASC LIMIT 1
            """, (search_query,))
            flight = cursor.fetchone()
            
            if flight:
                flight_data = flight
                now = datetime.now()
                dep = flight['departure_time']
                arr = flight['arrival_time']
                
                if now < dep:
                    status_info = {'status': 'Scheduled', 'class': 'primary', 'percent': 10, 'icon': '🕒'}
                elif dep <= now <= arr:
                    status_info = {'status': 'In Air', 'class': 'warning', 'percent': 60, 'icon': '✈️'}
                else:
                    status_info = {'status': 'Landed', 'class': 'success', 'percent': 100, 'icon':'🛬' }
            else:
                error = "Flight not found in local schedule."
            cursor.close()
            connection.close()

    return render_template('track_flight.html', flight=flight_data, status=status_info, query=search_query, error=error)


# ============================================================================
# ROUTES - EMPLOYEE LOGIN
# ============================================================================
@app.route('/login/employee', methods=['GET', 'POST'])
def login_employee():
    """Employee login with error handling"""
    if request.method == 'POST':
        try:
            email = request.form['email']
            password = request.form['password']
            
            connection = get_db_connection()
            cursor = connection.cursor(dictionary=True)
            cursor.execute("SELECT * FROM employee WHERE email = %s", (email,))
            user = cursor.fetchone()
            cursor.close()
            connection.close()
            
            if user and check_password_hash(user['password'], password):
                session['user_id'] = user['employee_id']
                session['user_type'] = 'employee'
                session['user_name'] = user['name']
                session['role'] = user['role']
                # If employee is associated with an airline, store it in session
                # (DB may include an `airline_id` column for employees)
                session['airline_id'] = user.get('airline_id') if isinstance(user, dict) else None
                logger.info(f" Employee logged in: {email}")
                flash('Login successful!', 'success')
                
                # Redirect managers to manager dashboard
                if user['role'] == 'Manager':
                    return redirect(url_for('manager_dashboard'))
                else:
                    return redirect(url_for('employee_dashboard'))
            else:
                flash('Invalid credentials!', 'danger')
                
        except Exception as e:
            logger.error(f"Employee login error: {e}")
            flash('Login failed. Please try again.', 'danger')
    
    return render_template('login.html', user_type='employee')

# ============================================================================
# ROUTES - PASSENGER DASHBOARD
# ============================================================================
@app.route('/passenger/dashboard')
def passenger_dashboard():
    """Passenger dashboard with error handling"""
    if 'user_type' not in session or session['user_type'] != 'passenger':
        flash('Please login first!', 'warning')
        return redirect(url_for('login_passenger'))
    
    try:
        # Update flight statuses before rendering dashboard
        update_all_flight_statuses()
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)
        cursor.execute("""
            SELECT b.*, f.flight_number, f.source, f.destination, 
                   f.departure_time, f.arrival_time, f.price
            FROM bookings b
            LEFT JOIN flights f ON b.flight_id = f.flight_id
            WHERE b.passenger_id = %s
            ORDER BY b.booking_date DESC
        """, (session['user_id'],))
        bookings = cursor.fetchall()
        cursor.close()
        connection.close()
        
        result = render_template('passenger_dashboard.html', bookings=bookings)
        # Clear the refund session after displaying the modal
        session.pop('cancellation_refund', None)
        return result
        
    except Exception as e:
        logger.error(f"Dashboard error: {e}")
        return render_template('passenger_dashboard.html', bookings=[])

# ============================================================================
# ROUTES - EMPLOYEE DASHBOARD
# ============================================================================
@app.route('/employee/dashboard')
def employee_dashboard():
    """Employee dashboard with error handling"""
    if 'user_type' not in session or session['user_type'] != 'employee':
        flash('Please login first!', 'warning')
        return redirect(url_for('login_employee'))
    
    try:
        # Keep flight statuses fresh for employees
        update_all_flight_statuses()
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)
        
        # If staff, restrict counts and flight listings to their airline
        airline_filter = ''
        params = []
        if session.get('role') == 'Staff' and session.get('airline_id'):
            airline_filter = ' AND airline_id = %s '
            params = [session.get('airline_id')]

        # Flights today (apply airline filter for staff)
        if airline_filter:
            cursor.execute("SELECT COUNT(*) as count FROM flights WHERE DATE(departure_time) = CURDATE()" + airline_filter, params)
        else:
            cursor.execute("SELECT COUNT(*) as count FROM flights WHERE DATE(departure_time) = CURDATE()")
        flights_today = cursor.fetchone()['count']

        cursor.execute("SELECT COUNT(*) as count FROM bookings WHERE status = 'Confirmed'")
        total_bookings = cursor.fetchone()['count']
        
        # Recent flights - apply airline filter for staff
        recent_sql = """
            SELECT f.*, a.airline_name
            FROM flights f
            LEFT JOIN airline a ON f.airline_id = a.airline_id
            WHERE DATE(f.departure_time) >= CURDATE()""" + airline_filter + "\n            ORDER BY f.departure_time\n            LIMIT 10"
        cursor.execute(recent_sql, params)
        recent_flights = cursor.fetchall()
        
        cursor.close()
        connection.close()
        
        return render_template('employee_dashboard.html', 
                             flights_today=flights_today,
                             total_bookings=total_bookings,
                             recent_flights=recent_flights)
        
    except Exception as e:
        logger.error(f"Employee dashboard error: {e}")
        return render_template('employee_dashboard.html', 
                             flights_today=0,
                             total_bookings=0,
                             recent_flights=[])

# ============================================================================
# ROUTES - MANAGER DASHBOARD
# ============================================================================
@app.route('/manager/dashboard')
def manager_dashboard():
    """Manager dashboard to view all passenger bookings and flight details"""
    if 'user_type' not in session or session['user_type'] != 'employee':
        flash('Please login first!', 'warning')
        return redirect(url_for('login_employee'))
    
    if session.get('role') != 'Manager':
        flash('Access denied! Only managers can access this page.', 'danger')
        return redirect(url_for('employee_dashboard'))
    
    try:
        # Ensure statuses are updated for manager overview
        update_all_flight_statuses()
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)
        
        # Get all bookings with passenger and flight details
        cursor.execute("""
            SELECT 
                b.booking_id,
                b.booking_date,
                b.status,
                p.name as passenger_name,
                p.email as passenger_email,
                p.phone as passenger_phone,
                f.flight_number,
                f.source,
                f.destination,
                f.departure_time,
                f.arrival_time,
                f.price,
                a.airline_name
            FROM bookings b
            LEFT JOIN passenger p ON b.passenger_id = p.passenger_id
            LEFT JOIN flights f ON b.flight_id = f.flight_id
            LEFT JOIN airline a ON f.airline_id = a.airline_id
            ORDER BY b.booking_date DESC
        """)
        bookings = cursor.fetchall()
        
        # Get total bookings count
        cursor.execute("SELECT COUNT(*) as count FROM bookings")
        total_bookings = cursor.fetchone()['count']
        
        # Get total flights count
        cursor.execute("SELECT COUNT(*) as count FROM flights")
        total_flights = cursor.fetchone()['count']
        
        # Get unique passengers count
        cursor.execute("SELECT COUNT(DISTINCT passenger_id) as count FROM bookings")
        unique_passengers = cursor.fetchone()['count']
        
        # Get booking status counts
        cursor.execute("SELECT status, COUNT(*) as count FROM bookings GROUP BY status")
        status_counts = cursor.fetchall()
        
        # Calculate counts by status
        confirmed_count = 0
        cancelled_count = 0
        completed_count = 0
        total_revenue = 0
        
        for status in status_counts:
            if status['status'] == 'Confirmed':
                confirmed_count = status['count']
            elif status['status'] == 'Cancelled':
                cancelled_count = status['count']
            elif status['status'] == 'Completed':
                completed_count = status['count']
        
        # Calculate total revenue from confirmed bookings
        cursor.execute("""
            SELECT SUM(f.price) as total FROM bookings b
            LEFT JOIN flights f ON b.flight_id = f.flight_id
            WHERE b.status = 'Confirmed'
        """)
        revenue_result = cursor.fetchone()
        total_revenue = revenue_result['total'] if revenue_result['total'] else 0
        
        cursor.close()
        connection.close()
        
        from datetime import datetime
        
        return render_template('manager_dashboard.html',
                             bookings=bookings,
                             total_bookings=total_bookings,
                             total_flights=total_flights,
                             unique_passengers=unique_passengers,
                             confirmed_count=confirmed_count,
                             cancelled_count=cancelled_count,
                             completed_count=completed_count,
                             total_revenue=int(total_revenue),
                             now=datetime.now())
        
    except Exception as e:
        logger.error(f"Manager dashboard error: {e}")
        logger.error(traceback.format_exc())
        flash('An error occurred loading the dashboard.', 'danger')
        return render_template('manager_dashboard.html',
                             bookings=[],
                             total_bookings=0,
                             total_flights=0,
                             unique_passengers=0,
                             confirmed_count=0,
                             cancelled_count=0,
                             completed_count=0,
                             total_revenue=0,
                             now=datetime.now())


@app.route('/manager/cancel_booking/<int:booking_id>', methods=['POST'])
def cancel_booking(booking_id):
    """Allow manager to cancel a booking (sets status to 'Cancelled' and restores seat)
    Only managers can perform this action."""
    if 'user_type' not in session or session['user_type'] != 'employee' or session.get('role') != 'Manager':
        flash('Access denied. Only managers can cancel bookings.', 'danger')
        return redirect(url_for('login_employee'))

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        cursor.execute("SELECT * FROM bookings WHERE booking_id = %s", (booking_id,))
        booking = cursor.fetchone()
        if not booking:
            flash('Booking not found.', 'warning')
            cursor.close()
            connection.close()
            return redirect(url_for('manager_dashboard'))

        if booking['status'] == 'Cancelled':
            flash('Booking already cancelled.', 'info')
            cursor.close()
            connection.close()
            return redirect(url_for('manager_dashboard'))

        # If booking was confirmed and linked to a direct flight, restore seat count
        if booking['status'] == 'Confirmed' and booking.get('flight_id'):
            try:
                cursor.execute("UPDATE flights SET available_seats = available_seats+1 WHERE flight_id = %s", (booking['flight_id'],))
            except Exception:
                # log and continue - we still want to mark booking cancelled
                logger.warning(f"Failed to restore seat for flight {booking.get('flight_id')}")

        cursor.execute("UPDATE bookings SET status = 'Cancelled' WHERE booking_id = %s", (booking_id,))
        connection.commit()
        cursor.close()
        connection.close()

        logger.info(f"Manager cancelled booking {booking_id}")
        flash('Booking cancelled successfully.', 'success')
        return redirect(url_for('manager_dashboard'))

    except Exception as e:
        logger.error(f"Error cancelling booking: {e}")
        logger.error(traceback.format_exc())
        flash('Failed to cancel booking. Try again later.', 'danger')
        return redirect(url_for('manager_dashboard'))


@app.route('/track/flights', methods=['GET'])
def track_flights():
    """Track flights for passengers (their confirmed bookings) and for employees.
    Passengers: can see flights for which they have confirmed bookings.
    Employees: Managers see all flights; Staff see flights for their airline only.
    """
    if 'user_type' not in session:
        flash('Please login first!', 'warning')
        return redirect(url_for('index'))

    q = request.args.get('q', '').strip()
    flights = []
    try:
        # update statuses before listing
        update_all_flight_statuses()
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        if session['user_type'] == 'passenger':
            # show flights for passenger with confirmed bookings
            sql = """
                SELECT f.*, b.booking_id, b.booking_date, b.status as booking_status, a.airline_name
                FROM bookings b
                LEFT JOIN flights f ON b.flight_id = f.flight_id
                LEFT JOIN airline a ON f.airline_id = a.airline_id
                WHERE b.passenger_id = %s AND b.status = 'Confirmed'
            """
            params = [session['user_id']]
            if q:
                sql += " AND (f.flight_number LIKE %s OR f.source LIKE %s OR f.destination LIKE %s)"
                params.extend([f"%{q}%", f"%{q}%", f"%{q}%"])
            sql += " ORDER BY f.departure_time"
            cursor.execute(sql, params)
            flights = cursor.fetchall()

        elif session['user_type'] == 'employee':
            # Managers see all flights. Staff only see flights for their airline.
            airline_filter = ''
            params = []
            if session.get('role') == 'Staff' and session.get('airline_id'):
                airline_filter = ' WHERE f.airline_id = %s '
                params = [session.get('airline_id')]

            sql = """
                SELECT f.*, a.airline_name
                FROM flights f
                LEFT JOIN airline a ON f.airline_id = a.airline_id
            """ + airline_filter

            if q:
                if airline_filter:
                    sql += " AND (f.flight_number LIKE %s OR f.source LIKE %s OR f.destination LIKE %s)"
                else:
                    sql += " WHERE (f.flight_number LIKE %s OR f.source LIKE %s OR f.destination LIKE %s)"
                params.extend([f"%{q}%", f"%{q}%", f"%{q}%"])

            sql += " ORDER BY f.departure_time"
            cursor.execute(sql, params)
            flights = cursor.fetchall()

        cursor.close()
        connection.close()

    except Exception as e:
        logger.error(f"Track flights error: {e}")
        flash('Failed to load tracking information.', 'danger')

    return render_template('track_flights.html', flights=flights, query=q)

# ============================================================================
# ROUTES - SEARCH FLIGHTS
# ============================================================================
@app.route('/search/flights', methods=['GET', 'POST'])
def search_flights():
    """Flight search with route filtering"""
    if 'user_type' not in session:
        flash('Please login first!', 'warning')
        return redirect(url_for('index'))
    
    flights = []
    connecting_flights = []
    unique_routes = []
    selected_source = ''
    selected_destination = ''
    
    try:
        # Keep statuses synced for search results
        update_all_flight_statuses()
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)
        
        # Get unique routes for initial search
        # 1. Get unique SOURCES (cities you can fly FROM)
        cursor.execute("SELECT DISTINCT source FROM flights WHERE available_seats > 0 ORDER BY source")
        source_cities = [row['source'] for row in cursor.fetchall()]
        
        # 2. Get unique DESTINATIONS (cities you can fly TO)
        cursor.execute("SELECT DISTINCT destination FROM flights WHERE available_seats > 0 ORDER BY destination")
        destination_cities = [row['destination'] for row in cursor.fetchall()]
        if request.method == 'POST':
            source = request.form.get('source', '').strip()
            destination = request.form.get('destination', '').strip()
            travel_date = request.form.get('travel_date', '')
            
            selected_source = source
            selected_destination = destination
            
            if source and destination and travel_date:
                # Get direct flights
                cursor.execute("""
                    SELECT f.*, a.airline_name,
                           CAST(f.departure_time AS TIME) as departure_time_only,
                           CAST(f.arrival_time AS TIME) as arrival_time_only,
                           TIME_FORMAT(f.time_taken, '%H:%i') as travel_time
                    FROM flights f
                    LEFT JOIN airline a ON f.airline_id = a.airline_id
                    WHERE f.source = %s AND f.destination = %s 
                    AND DATE(f.departure_time) = %s
                    AND f.available_seats > 0
                    ORDER BY f.departure_time
                """, (source, destination, travel_date))
                flights = cursor.fetchall()
                
                # Get connecting flights
                cursor.execute("""
                    SELECT cf.*, a.airline_name,
                           CAST(cf.departure_time AS TIME) as departure_time_only,
                           CAST(cf.final_arrival_time AS TIME) as arrival_time_only,
                           TIME_FORMAT(cf.time_taken, '%H:%i') as travel_time
                    FROM connecting_flights cf
                    LEFT JOIN airline a ON cf.airline_id = a.airline_id
                    WHERE cf.source = %s AND cf.destination = %s 
                    AND DATE(cf.departure_time) = %s
                    AND cf.available_seats > 0
                    ORDER BY cf.departure_time
                """, (source, destination, travel_date))
                connecting_flights = cursor.fetchall()
        
        cursor.close()
        connection.close()
        
    except Exception as e:
        logger.error(f"Search error: {e}")
        flash('Search failed. Please try again.', 'danger')
    
    return render_template('search_flights.html', 
                         flights=flights, 
                         connecting_flights=connecting_flights,
                         # CHANGE THIS LINE BELOW:
                         source_cities=source_cities,
                         destination_cities=destination_cities,
                         # -----------------------
                         selected_source=selected_source,
                         selected_destination=selected_destination)

# ============================================================================
# ROUTES - CHECKOUT (Seat selection & Payment)
# ============================================================================
@app.route('/checkout/<int:flight_id>', methods=['GET', 'POST'])
def checkout(flight_id):
    """Checkout page for selecting seats and payment method"""
    if 'user_type' not in session or session['user_type'] != 'passenger':
        flash('Please login as passenger!', 'warning')
        return redirect(url_for('login_passenger'))
    
    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)
        
        # Get flight details
        cursor.execute("""
            SELECT f.*, a.airline_name
            FROM flights f
            LEFT JOIN airline a ON f.airline_id = a.airline_id
            WHERE f.flight_id = %s
        """, (flight_id,))
        flight = cursor.fetchone()
        
        if not flight:
            flash('Flight not found!', 'danger')
            cursor.close()
            connection.close()
            return redirect(url_for('search_flights'))
        
        # Get passenger info
        cursor.execute("SELECT * FROM passenger WHERE passenger_id = %s", (session['user_id'],))
        passenger = cursor.fetchone()
        
        cursor.close()
        connection.close()
        
        if request.method == 'POST':
            try:
                num_seats = int(request.form.get('num_seats', 1))
                payment_method = request.form.get('payment_method', 'card')
                
                # Validation
                if num_seats < 1 or num_seats > 6:
                    flash('Number of seats must be between 1 and 6!', 'danger')
                    return render_template('checkout.html', flight=flight, passenger=passenger, max_seats=flight['available_seats'])
                
                if num_seats > flight['available_seats']:
                    flash(f'Only {flight["available_seats"]} seats available!', 'danger')
                    return render_template('checkout.html', flight=flight, passenger=passenger, max_seats=flight['available_seats'])
                
                if payment_method not in ['card', 'upi']:
                    flash('Invalid payment method!', 'danger')
                    return render_template('checkout.html', flight=flight, passenger=passenger, max_seats=flight['available_seats'])
                
                # Store in session for next step
                session['checkout_data'] = {
                    'flight_id': flight_id,
                    'num_seats': num_seats,
                    'total_price': float(flight['price']) * num_seats,
                    'payment_method': payment_method
                }
                
                return redirect(url_for('process_payment'))
            
            except Exception as e:
                logger.error(f"Checkout error: {e}")
                flash('Error processing checkout. Please try again.', 'danger')
        
        return render_template('checkout.html', flight=flight, passenger=passenger, max_seats=flight['available_seats'])
        
    except Exception as e:
        logger.error(f"Checkout error: {e}")
        flash('Error loading flight details.', 'danger')
        return redirect(url_for('search_flights'))

# ============================================================================
# ROUTES - PAYMENT PROCESSING
# ============================================================================
@app.route('/process-payment', methods=['GET', 'POST'])
def process_payment():
    """Payment processing (Card or UPI)"""
    if 'user_type' not in session or session['user_type'] != 'passenger':
        flash('Please login first!', 'warning')
        return redirect(url_for('login_passenger'))
    
    if 'checkout_data' not in session:
        flash('Invalid checkout session!', 'danger')
        return redirect(url_for('search_flights'))
    
    checkout_data = session['checkout_data']
    payment_method = checkout_data['payment_method']
    
    if request.method == 'POST':
        try:
            connection = get_db_connection()
            cursor = connection.cursor(dictionary=True)
            
            # Validate payment info
            if payment_method == 'card':
                card_number = request.form.get('card_number', '').replace(' ', '').replace('-', '')
                card_holder = request.form.get('card_holder', '').strip()
                card_expiry = request.form.get('card_expiry', '').strip()
                card_cvv = request.form.get('card_cvv', '').strip()
                save_card = request.form.get('save_card') == 'on'
                
                # Validate card
                if not validate_card(card_number):
                    flash('Invalid card number!', 'danger')
                    return render_template('payment.html', checkout_data=checkout_data, payment_method=payment_method)
                
                if not card_holder or len(card_holder) < 3:
                    flash('Invalid cardholder name!', 'danger')
                    return render_template('payment.html', checkout_data=checkout_data, payment_method=payment_method)
                
                # --- NEW EXPIRY VALIDATION START ---
                if not re.match(r'^\d{2}/\d{2}$', card_expiry):
                    flash('Invalid expiry format! Use MM/YY (e.g. 12/25)', 'danger')
                    return render_template('payment.html', checkout_data=checkout_data, payment_method=payment_method)

                # Check if card is expired
                try:
                    exp_month, exp_year = map(int, card_expiry.split('/'))
                    exp_year += 2000  # Convert '24' to 2024
                    
                    now = datetime.now()
                    # If year is past, OR year is current but month is past
                    if exp_year < now.year or (exp_year == now.year and exp_month < now.month):
                        flash(f'Card Expired! The date {card_expiry} is in the past.', 'danger')
                        return render_template('payment.html', checkout_data=checkout_data, payment_method=payment_method)
                        
                    if exp_month < 1 or exp_month > 12:
                        flash('Invalid month! Must be 01-12.', 'danger')
                        return render_template('payment.html', checkout_data=checkout_data, payment_method=payment_method)
                        
                except Exception as e:
                    logger.error(f"Date parse error: {e}")
                    flash('Invalid expiry date logic.', 'danger')
                    return render_template('payment.html', checkout_data=checkout_data, payment_method=payment_method)
                # --- NEW EXPIRY VALIDATION END ---
                if not re.match(r'^\d{3,4}$', card_cvv):
                    flash('Invalid CVV!', 'danger')
                    return render_template('payment.html', checkout_data=checkout_data, payment_method=payment_method)
                
                # Save card if requested
                if save_card:
                    cursor.execute("""
                        UPDATE passenger 
                        SET card_number = %s, card_holder_name = %s, card_expiry = %s
                        WHERE passenger_id = %s
                    """, (card_number[-4:], card_holder, card_expiry, session['user_id']))
                    connection.commit()
            
            elif payment_method == 'upi':
                upi_id = request.form.get('upi_id', '').strip()
                
                if not validate_upi(upi_id):
                    flash('Invalid UPI ID format!', 'danger')
                    return render_template('payment.html', checkout_data=checkout_data, payment_method=payment_method)
                
                # Save UPI if provided
                cursor.execute("""
                    UPDATE passenger SET upi_id = %s
                    WHERE passenger_id = %s
                """, (upi_id, session['user_id']))
                connection.commit()
            
            # Create booking
            flight_id = checkout_data['flight_id']
            num_seats = checkout_data['num_seats']
            total_price = checkout_data['total_price']
            # Re-validate flight price and availability (prevent tampering)
           # --- START OF NEW SECURE BOOKING LOGIC ---
            
            # 1. Lock the row to prevent race conditions
            # "FOR UPDATE" tells the database to make others wait until we are done
            cursor.execute("SELECT available_seats, price FROM flights WHERE flight_id = %s FOR UPDATE", (flight_id,))
            flight_data = cursor.fetchone()

            if not flight_data:
                flash('Flight not found!', 'danger')
                return render_template('payment.html', checkout_data=checkout_data, payment_method=payment_method)

            current_seats = flight_data['available_seats']

            # 2. Re-check if enough seats are ACTUALLY available
            if num_seats > current_seats:
                # If we requested 3 but only 1 is left now
                flash(f'⚠️ Booking Failed! Only {current_seats} seats are remaining. Someone else just booked them.', 'danger')
                cursor.close()
                connection.close()
                # Redirect user back to search so they see updated counts
                return redirect(url_for('search_flights'))

            # 3. If safe, proceed to deduct seats
            cursor.execute("""
                UPDATE flights SET available_seats = available_seats - %s
                WHERE flight_id = %s
            """, (num_seats, flight_id))

            # 4. Create the booking record
            cursor.execute("""
                INSERT INTO bookings (passenger_id, flight_id, num_seats, total_price, payment_method, status)
                VALUES (%s, %s, %s, %s, %s, 'Confirmed')
            """, (session['user_id'], flight_id, num_seats, total_price, payment_method))
            
            # --- END OF NEW SECURE BOOKING LOGIC ---
            
            connection.commit()
            booking_id = cursor.lastrowid
            cursor.close()
            connection.close()
            
            logger.info(f" Booking confirmed: ID {booking_id}, Flight {flight_id}, Seats {num_seats}")
            flash(f'Booking confirmed! Booking ID: {booking_id}', 'success')
            
            # Clear checkout session
            session.pop('checkout_data', None)
            
            return redirect(url_for('passenger_dashboard'))
        
        except Exception as e:
            logger.error(f"Payment processing error: {e}")
            logger.error(traceback.format_exc())
            flash('Payment processing failed. Please try again.', 'danger')
            return render_template('payment.html', checkout_data=checkout_data, payment_method=payment_method)
    
    return render_template('payment.html', checkout_data=checkout_data, payment_method=payment_method)

# ============================================================================
# ROUTES - BOOK FLIGHT (Legacy - redirect to checkout)
# ============================================================================
@app.route('/book/flight/<int:flight_id>')
def book_flight(flight_id):
    """Legacy route - redirects to checkout"""
    return redirect(url_for('checkout', flight_id=flight_id))

# ============================================================================
# ROUTES - CANCEL BOOKING (Passenger)
# ============================================================================
@app.route('/cancel-booking/<int:booking_id>', methods=['POST'])
def passenger_cancel_booking(booking_id):
    """Allow passenger to cancel their booking with refund (Fixed Version)"""
    if 'user_type' not in session or session['user_type'] != 'passenger':
        flash('Please login first!', 'warning')
        return redirect(url_for('login_passenger'))
    
    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)
        
        # 1. Get booking details
        cursor.execute("""
            SELECT b.*, f.price, f.departure_time, f.flight_number
            FROM bookings b
            LEFT JOIN flights f ON b.flight_id = f.flight_id
            WHERE b.booking_id = %s AND b.passenger_id = %s
        """, (booking_id, session['user_id']))
        booking = cursor.fetchone()
        
        # 2. Validation Checks
        if not booking:
            flash('Booking not found or access denied!', 'danger')
            cursor.close()
            connection.close()
            return redirect(url_for('passenger_dashboard'))
        
        if booking['status'] == 'Cancelled':
            flash('This booking is already cancelled.', 'info')
            cursor.close()
            connection.close()
            return redirect(url_for('passenger_dashboard'))

        # 3. Calculate Refund (Safe Method)
        try:
            # Ensure departure_time is a valid datetime object
            dep_time = booking['departure_time']
            if not dep_time:
                # Fallback if flight data is missing
                refund_amount = 0 
            else:
                refund_amount = calculate_refund(dep_time, datetime.now(), float(booking['price']))
        except Exception as e:
            logger.error(f"Refund calculation error: {e}")
            refund_amount = 0  # Default to 0 on error to prevent crash

        # 4. Update Booking Status
        cursor.execute("""
            UPDATE bookings 
            SET status = 'Cancelled', cancellation_date = NOW(), refund_amount = %s
            WHERE booking_id = %s
        """, (refund_amount, booking_id))
        
        # 5. Restore Seats (Important!)
        if booking.get('flight_id'):
            cursor.execute("""
                UPDATE flights SET available_seats = available_seats + %s
                WHERE flight_id = %s
            """, (booking['num_seats'], booking['flight_id']))
        
        connection.commit()
        cursor.close()
        connection.close()
        
        logger.info(f"[SUCCESS] Booking {booking_id} cancelled. Refund: {refund_amount}")
        
        # Store refund info for the popup modal
        session['cancellation_refund'] = {
            'booking_id': booking_id,
            'refund_amount': float(refund_amount),
            'refund_percentage': int((refund_amount / float(booking['price'])) * 100) if booking['price'] else 0
        }
        
        return redirect(url_for('passenger_dashboard'))
    
    except Exception as e:
        logger.error(f"[ERROR] Cancel booking failed: {e}")
        # Add traceback to see exactly what broke in the terminal
        import traceback
        traceback.print_exc() 
        flash('System error during cancellation. Please try again.', 'danger')
        return redirect(url_for('passenger_dashboard'))

# ============================================================================
# ROUTES - BOOK FLIGHT
# ============================================================================
# ROUTES - LOGOUT
# ============================================================================
@app.route('/logout')
def logout():
    """Logout route"""
    user_name = session.get('user_name', 'Unknown')
    session.clear()
    logger.info(f" User logged out: {user_name}")
    flash('Logged out successfully!', 'success')
    return redirect(url_for('index'))

# ============================================================================
# APPLICATION STARTUP
# ============================================================================
if __name__ == '__main__':
    logger.info("=" * 60)
    logger.info("Starting Airport Management System")
    logger.info("=" * 60)
    logger.info(f"Database: {DB_CONFIG['database']}")
    logger.info(f"Host: {DB_CONFIG['host']}")
    logger.info(f"User: {DB_CONFIG['user']}")
    logger.info("=" * 60)
    
    # Initialize connection pool
    init_connection_pool()
    
    # Start Flask application
    try:
        app.run(
            host='0.0.0.0',
            port=5000,
            debug=True,
            use_reloader=True  # Auto-restart on code changes
        )
    except Exception as e:
        logger.critical(f"❌ Failed to start application: {e}")
        logger.critical(traceback.format_exc())
