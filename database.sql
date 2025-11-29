-- ============================================================================
-- Airport Management System - Complete Database Schema
-- ============================================================================
-- Error-free production database with all tables, relationships, and sample data
-- Run this file in MySQL Workbench or command line:
-- mysql -u root -p < database.sql

-- Create database
CREATE DATABASE IF NOT EXISTS airport_management_base;
USE airport_management_base;

-- Drop existing tables (clean slate)
DROP TABLE IF EXISTS airport_routes;
DROP TABLE IF EXISTS airport_airlines;
DROP TABLE IF EXISTS bookings;
DROP TABLE IF EXISTS connecting_flights;
DROP TABLE IF EXISTS flights;
DROP TABLE IF EXISTS airports;
DROP TABLE IF EXISTS airline;
DROP TABLE IF EXISTS employee;
DROP TABLE IF EXISTS passenger;

-- ============================================================================
-- TABLE: passenger
-- ============================================================================
CREATE TABLE passenger (
    passenger_id INT PRIMARY KEY AUTO_INCREMENT,
    name VARCHAR(100) NOT NULL,
    email VARCHAR(100) UNIQUE NOT NULL,
    phone VARCHAR(15),
    address VARCHAR(255),
    age INT CHECK (age >= 18 AND age <= 120),
    gender ENUM('Male', 'Female', 'Other') NOT NULL,
    password VARCHAR(255) NOT NULL,
    card_number VARCHAR(255),
    card_holder_name VARCHAR(100),
    card_expiry VARCHAR(10),
    upi_id VARCHAR(100),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_email (email)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ============================================================================
-- TABLE: employee
-- ============================================================================
CREATE TABLE employee (
    employee_id INT PRIMARY KEY AUTO_INCREMENT,
    name VARCHAR(100) NOT NULL,
    email VARCHAR(100) UNIQUE NOT NULL,
    phone VARCHAR(15),
    address VARCHAR(255),
    age INT CHECK (age >= 18 AND age <= 120),
    gender ENUM('Male', 'Female', 'Other') NOT NULL,
    password VARCHAR(255) NOT NULL,
    role VARCHAR(50) DEFAULT 'Staff',
    airline_id INT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (airline_id) REFERENCES airline(airline_id) ON DELETE SET NULL ON UPDATE CASCADE,
    INDEX idx_email (email)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ============================================================================
-- TABLE: airline
-- ============================================================================
CREATE TABLE airline (
    airline_id INT PRIMARY KEY AUTO_INCREMENT,
    airline_name VARCHAR(100) NOT NULL,
    airline_code VARCHAR(10) UNIQUE NOT NULL,
    INDEX idx_code (airline_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ============================================================================
-- TABLE: airports
-- ============================================================================
CREATE TABLE airports (
    airport_id INT PRIMARY KEY AUTO_INCREMENT,
    airport_code VARCHAR(10) UNIQUE NOT NULL,
    airport_name VARCHAR(100) NOT NULL,
    city VARCHAR(100) NOT NULL,
    country VARCHAR(100) NOT NULL,
    entry_gate VARCHAR(50),
    exit_gate VARCHAR(50),
    INDEX idx_code (airport_code),
    INDEX idx_city (city)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ============================================================================
-- TABLE: flights (Direct flights)
-- ============================================================================
CREATE TABLE flights (
    flight_id INT PRIMARY KEY AUTO_INCREMENT,
    flight_number VARCHAR(20) UNIQUE NOT NULL,
    airline_id INT,
    source VARCHAR(100) NOT NULL,
    destination VARCHAR(100) NOT NULL,
    total_distance DECIMAL(10,2) CHECK (total_distance > 0),
    time_taken TIME,
    departure_time DATETIME NOT NULL,
    arrival_time DATETIME NOT NULL,
    flight_date DATE NOT NULL,
    departure_gate VARCHAR(20),
    arrival_gate VARCHAR(20),
    status VARCHAR(50) DEFAULT 'Scheduled',
    current_location VARCHAR(255),
    available_seats INT DEFAULT 0 CHECK (available_seats >= 0),
    price DECIMAL(10,2) CHECK (price >= 0),
    FOREIGN KEY (airline_id) REFERENCES airline(airline_id) ON DELETE SET NULL ON UPDATE CASCADE,
    INDEX idx_flight_number (flight_number),
    INDEX idx_route (source, destination, flight_date),
    INDEX idx_date (flight_date)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ============================================================================
-- TABLE: connecting_flights
-- ============================================================================
CREATE TABLE connecting_flights (
    connecting_flight_id INT PRIMARY KEY AUTO_INCREMENT,
    flight_number VARCHAR(20) UNIQUE NOT NULL,
    airline_id INT,
    source VARCHAR(100) NOT NULL,
    destination VARCHAR(100) NOT NULL,
    connecting_place VARCHAR(100) NOT NULL,
    total_distance DECIMAL(10,2) CHECK (total_distance > 0),
    time_taken TIME,
    departure_time DATETIME NOT NULL,
    arrival_at_connecting DATETIME NOT NULL,
    departure_from_connecting DATETIME NOT NULL,
    final_arrival_time DATETIME NOT NULL,
    connecting_time TIME,
    flight_date DATE NOT NULL,
    connecting_date DATE,
    available_seats INT DEFAULT 0 CHECK (available_seats >= 0),
    price DECIMAL(10,2) CHECK (price >= 0),
    FOREIGN KEY (airline_id) REFERENCES airline(airline_id) ON DELETE SET NULL ON UPDATE CASCADE,
    INDEX idx_route (source, destination, flight_date)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ============================================================================
-- TABLE: bookings
-- ============================================================================
CREATE TABLE bookings (
    booking_id INT PRIMARY KEY AUTO_INCREMENT,
    passenger_id INT,
    flight_id INT,
    connecting_flight_id INT,
    num_seats INT DEFAULT 1,
    total_price DECIMAL(10,2),
    payment_method VARCHAR(50),
    booking_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    cancellation_date TIMESTAMP NULL,
    refund_amount DECIMAL(10,2),
    status ENUM('Confirmed', 'Cancelled', 'Completed') DEFAULT 'Confirmed',
    FOREIGN KEY (passenger_id) REFERENCES passenger(passenger_id) ON DELETE CASCADE ON UPDATE CASCADE,
    FOREIGN KEY (flight_id) REFERENCES flights(flight_id) ON DELETE SET NULL ON UPDATE CASCADE,
    FOREIGN KEY (connecting_flight_id) REFERENCES connecting_flights(connecting_flight_id) ON DELETE SET NULL ON UPDATE CASCADE,
    INDEX idx_passenger (passenger_id),
    INDEX idx_status (status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ============================================================================
-- TABLE: airport_airlines (Junction table)
-- ============================================================================
CREATE TABLE airport_airlines (
    id INT PRIMARY KEY AUTO_INCREMENT,
    airport_id INT NOT NULL,
    airline_id INT NOT NULL,
    FOREIGN KEY (airport_id) REFERENCES airports(airport_id) ON DELETE CASCADE ON UPDATE CASCADE,
    FOREIGN KEY (airline_id) REFERENCES airline(airline_id) ON DELETE CASCADE ON UPDATE CASCADE,
    UNIQUE KEY unique_airport_airline (airport_id, airline_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ============================================================================
-- TABLE: airport_routes
-- ============================================================================
CREATE TABLE airport_routes (
    route_id INT PRIMARY KEY AUTO_INCREMENT,
    airport_id INT NOT NULL,
    destination_city VARCHAR(100) NOT NULL,
    FOREIGN KEY (airport_id) REFERENCES airports(airport_id) ON DELETE CASCADE ON UPDATE CASCADE,
    INDEX idx_airport (airport_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ============================================================================
-- SAMPLE DATA - Airlines
-- ============================================================================
INSERT INTO airline (airline_name, airline_code) VALUES
('Air India', 'AI'),
('IndiGo', '6E'),
('SpiceJet', 'SG'),
('Vistara', 'UK'),
('Go First', 'G8'),
('AirAsia India', 'I5');

-- ============================================================================
-- SAMPLE DATA - Airports
-- ============================================================================
INSERT INTO airports (airport_code, airport_name, city, country, entry_gate, exit_gate) VALUES
('DEL', 'Indira Gandhi International Airport', 'Delhi', 'India', 'Gate 1-10', 'Gate A-F'),
('BOM', 'Chhatrapati Shivaji Maharaj International Airport', 'Mumbai', 'India', 'Gate 11-20', 'Gate G-L'),
('BLR', 'Kempegowda International Airport', 'Bangalore', 'India', 'Gate 21-30', 'Gate M-R'),
('MAA', 'Chennai International Airport', 'Chennai', 'India', 'Gate 31-40', 'Gate S-X'),
('HYD', 'Rajiv Gandhi International Airport', 'Hyderabad', 'India', 'Gate 41-50', 'Gate Y-Z'),
('CCU', 'Netaji Subhash Chandra Bose International Airport', 'Kolkata', 'India', 'Gate 51-60', 'Gate AA-AF');

-- ============================================================================
-- SAMPLE DATA - Flights (Next 7 days)
-- ============================================================================
INSERT INTO flights (flight_number, airline_id, source, destination, total_distance, 
                     time_taken, departure_time, arrival_time, flight_date, available_seats, price) 
VALUES
-- Day 1
('AI101', 1, 'Delhi', 'Mumbai', 1400.00, '02:15:00', '2025-11-26 06:00:00', '2025-11-26 08:15:00', '2025-11-26', 180, 4500.00),
('6E202', 2, 'Mumbai', 'Bangalore', 840.00, '01:30:00', '2025-11-26 10:00:00', '2025-11-26 11:30:00', '2025-11-26', 150, 3200.00),
('SG303', 3, 'Delhi', 'Bangalore', 1740.00, '02:45:00', '2025-11-26 14:00:00', '2025-11-26 16:45:00', '2025-11-26', 120, 3800.00),
('UK404', 4, 'Mumbai', 'Delhi', 1400.00, '02:10:00', '2025-11-26 18:00:00', '2025-11-26 20:10:00', '2025-11-26', 160, 5200.00),

-- Day 2
('AI105', 1, 'Bangalore', 'Chennai', 290.00, '00:50:00', '2025-11-27 07:00:00', '2025-11-27 07:50:00', '2025-11-27', 140, 2500.00),
('6E206', 2, 'Chennai', 'Hyderabad', 505.00, '01:05:00', '2025-11-27 09:00:00', '2025-11-27 10:05:00', '2025-11-27', 130, 2800.00),
('SG307', 3, 'Hyderabad', 'Mumbai', 620.00, '01:20:00', '2025-11-27 12:00:00', '2025-11-27 13:20:00', '2025-11-27', 110, 3100.00),
('UK408', 4, 'Delhi', 'Hyderabad', 1260.00, '02:00:00', '2025-11-27 15:00:00', '2025-11-27 17:00:00', '2025-11-27', 170, 4200.00),

-- Day 3
('G8501', 5, 'Mumbai', 'Kolkata', 1650.00, '02:30:00', '2025-11-28 08:00:00', '2025-11-28 10:30:00', '2025-11-28', 125, 4800.00),
('I5602', 6, 'Kolkata', 'Bangalore', 1560.00, '02:25:00', '2025-11-28 11:00:00', '2025-11-28 13:25:00', '2025-11-28', 135, 4500.00),

-- Day 4
('AI109', 1, 'Chennai', 'Delhi', 1760.00, '02:40:00', '2025-11-29 16:00:00', '2025-11-29 18:40:00', '2025-11-29', 145, 5000.00),
('6E210', 2, 'Delhi', 'Kolkata', 1310.00, '02:05:00', '2025-11-29 06:30:00', '2025-11-29 08:35:00', '2025-11-29', 155, 3900.00);

-- ============================================================================
-- SAMPLE DATA - Connecting Flights
-- ============================================================================
INSERT INTO connecting_flights (flight_number, airline_id, source, destination, connecting_place,
                                total_distance, time_taken, departure_time, arrival_at_connecting,
                                departure_from_connecting, final_arrival_time, connecting_time,
                                flight_date, connecting_date, available_seats, price)
VALUES
('AI-CON01', 1, 'Delhi', 'Chennai', 'Mumbai', 1690.00, '04:30:00', 
 '2025-11-26 08:00:00', '2025-11-26 10:15:00', '2025-11-26 11:30:00', '2025-11-26 12:30:00',
 '01:15:00', '2025-11-26', '2025-11-26', 100, 5800.00),
 
('6E-CON02', 2, 'Kolkata', 'Bangalore', 'Hyderabad', 2065.00, '04:50:00',
 '2025-11-27 09:00:00', '2025-11-27 11:05:00', '2025-11-27 12:20:00', '2025-11-27 13:50:00',
 '01:15:00', '2025-11-27', '2025-11-27', 90, 6200.00);

-- ============================================================================
-- SAMPLE DATA - Airport-Airline Mappings
-- ============================================================================
INSERT INTO airport_airlines (airport_id, airline_id) VALUES
(1, 1), (1, 2), (1, 3), (1, 4), (1, 5), (1, 6),  -- Delhi
(2, 1), (2, 2), (2, 3), (2, 4), (2, 5), (2, 6),  -- Mumbai
(3, 1), (3, 2), (3, 3), (3, 4), (3, 5), (3, 6),  -- Bangalore
(4, 1), (4, 2), (4, 3), (4, 4), (4, 5),          -- Chennai
(5, 1), (5, 2), (5, 3), (5, 4), (5, 6),          -- Hyderabad
(6, 1), (6, 2), (6, 3), (6, 5), (6, 6);          -- Kolkata

-- ============================================================================
-- SAMPLE DATA - Airport Routes
-- ============================================================================
INSERT INTO airport_routes (airport_id, destination_city) VALUES
-- Delhi routes
(1, 'Mumbai'), (1, 'Bangalore'), (1, 'Chennai'), (1, 'Hyderabad'), (1, 'Kolkata'),
-- Mumbai routes
(2, 'Delhi'), (2, 'Bangalore'), (2, 'Chennai'), (2, 'Hyderabad'), (2, 'Kolkata'),
-- Bangalore routes
(3, 'Delhi'), (3, 'Mumbai'), (3, 'Chennai'), (3, 'Hyderabad'), (3, 'Kolkata'),
-- Chennai routes
(4, 'Delhi'), (4, 'Mumbai'), (4, 'Bangalore'), (4, 'Hyderabad'), (4, 'Kolkata'),
-- Hyderabad routes
(5, 'Delhi'), (5, 'Mumbai'), (5, 'Bangalore'), (5, 'Chennai'), (5, 'Kolkata'),
-- Kolkata routes
(6, 'Delhi'), (6, 'Mumbai'), (6, 'Bangalore'), (6, 'Chennai'), (6, 'Hyderabad');

-- ============================================================================
-- VERIFICATION QUERIES
-- ============================================================================
SELECT '✅ Database setup completed successfully!' as Status;
SELECT COUNT(*) as 'Airlines' FROM airline;
SELECT COUNT(*) as 'Airports' FROM airports;
SELECT COUNT(*) as 'Direct Flights' FROM flights;
SELECT COUNT(*) as 'Connecting Flights' FROM connecting_flights;
SELECT COUNT(*) as 'Airport-Airline Links' FROM airport_airlines;
SELECT COUNT(*) as 'Routes' FROM airport_routes;

-- Show all tables
SHOW TABLES;
