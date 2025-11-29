-- Apply missing columns to bookings table
-- These were defined in database.sql but not yet applied to the live database

ALTER TABLE bookings 
ADD COLUMN IF NOT EXISTS num_seats INT DEFAULT 1,
ADD COLUMN IF NOT EXISTS total_price DECIMAL(10,2),
ADD COLUMN IF NOT EXISTS payment_method VARCHAR(50),
ADD COLUMN IF NOT EXISTS refund_amount DECIMAL(10,2),
ADD COLUMN IF NOT EXISTS cancellation_date TIMESTAMP NULL;

-- Add missing columns to flights table
ALTER TABLE flights
ADD COLUMN IF NOT EXISTS departure_gate VARCHAR(20),
ADD COLUMN IF NOT EXISTS arrival_gate VARCHAR(20),
ADD COLUMN IF NOT EXISTS status VARCHAR(50) DEFAULT 'Scheduled',
ADD COLUMN IF NOT EXISTS current_location VARCHAR(255);

-- Add airline_id to employee table
ALTER TABLE employee
ADD COLUMN IF NOT EXISTS airline_id INT,
ADD FOREIGN KEY (airline_id) REFERENCES airline(airline_id) ON DELETE SET NULL ON UPDATE CASCADE;

-- Add payment fields to passenger table
ALTER TABLE passenger
ADD COLUMN IF NOT EXISTS card_number VARCHAR(255),
ADD COLUMN IF NOT EXISTS card_holder_name VARCHAR(100),
ADD COLUMN IF NOT EXISTS card_expiry VARCHAR(10),
ADD COLUMN IF NOT EXISTS upi_id VARCHAR(100);

-- Update bookings status enum if needed (add Completed if missing)
ALTER TABLE bookings
MODIFY COLUMN status ENUM('Confirmed', 'Cancelled', 'Completed') DEFAULT 'Confirmed';

SHOW TABLES;
DESC bookings;
DESC flights;
DESC employee;
DESC passenger;
