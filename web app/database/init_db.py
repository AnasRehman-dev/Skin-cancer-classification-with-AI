import sqlite3
import os
import hashlib
import datetime
import json

# Database configuration
DB_NAME = 'skin_cancer_app.db'
DB_DIR = 'database'
DB_PATH = os.path.join(DB_DIR, DB_NAME)

def initialize_database():
    """Initialize the database with all tables and sample data"""
    print("Starting database initialization...")
    
    # Create database directory if it doesn't exist
    os.makedirs(DB_DIR, exist_ok=True)
    
    # Connect to the database
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # Check if tables exist and drop them for a clean start
    tables_to_drop = [
        'doctor_schedules',
        'sessions', 
        'medical_tests', 
        'prescribed_medicines', 
        'doctor_visits', 
        'doctors',
        'appointments', 
        'prediction_history', 
        'users'
    ]
    
    for table in tables_to_drop:
        try:
            cursor.execute(f"DROP TABLE IF EXISTS {table}")
        except Exception as e:
            print(f"Error dropping table {table}: {e}")
    
    create_tables(cursor)
    create_sample_data(cursor)
    create_doctor_schedules(cursor)
    
    # Commit changes and close connection
    conn.commit()
    conn.close()
    print("Database initialization complete!")

def create_tables(cursor):
    """Create all database tables"""
    print("Creating database tables...")
    
    # Create users table
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        password_hash TEXT NOT NULL,
        email TEXT UNIQUE NOT NULL,
        full_name TEXT NOT NULL,
        phone TEXT,
        address TEXT,
        is_doctor BOOLEAN DEFAULT 0,
        assigned_doctor_id INTEGER,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (assigned_doctor_id) REFERENCES doctors (id)
    )
    ''')
    
    # Create prediction_history table
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS prediction_history (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        prediction_type TEXT NOT NULL,
        prediction_result TEXT NOT NULL,
        confidence REAL NOT NULL,
        clinical_features TEXT,
        image_path TEXT,
        recommendation TEXT NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES users (id)
    )
    ''')
    
    # Create doctors table
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS doctors (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        specialization TEXT NOT NULL,
        contact TEXT,
        qualification TEXT,
        experience INTEGER,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    ''')
    
    # Create appointments table
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS appointments (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        prediction_id INTEGER,
        appointment_date DATE NOT NULL,
        appointment_time TEXT NOT NULL,
        doctor TEXT NOT NULL,
        doctor_id INTEGER,
        notes TEXT,
        status TEXT DEFAULT 'scheduled',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        doctor_user_id INTEGER,
        FOREIGN KEY (user_id) REFERENCES users (id),
        FOREIGN KEY (prediction_id) REFERENCES prediction_history (id),
        FOREIGN KEY (doctor_user_id) REFERENCES users (id),
        FOREIGN KEY (doctor_id) REFERENCES doctors (id)
    )
    ''')
    
    # Create sessions table for persistence
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS sessions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        session_id TEXT UNIQUE NOT NULL,
        user_id INTEGER NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        expires_at TIMESTAMP NOT NULL,
        FOREIGN KEY (user_id) REFERENCES users (id)
    )
    ''')
    
    # Create doctor_visits table
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS doctor_visits (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        doctor_id INTEGER NOT NULL,
        visit_date DATE NOT NULL,
        visit_time TEXT,
        diagnosis TEXT,
        notes TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES users (id),
        FOREIGN KEY (doctor_id) REFERENCES doctors (id)
    )
    ''')
    
    # Create medicines table
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS prescribed_medicines (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        visit_id INTEGER NOT NULL,
        medicine_name TEXT NOT NULL,
        dosage TEXT,
        frequency TEXT,
        duration TEXT,
        instructions TEXT,
        FOREIGN KEY (visit_id) REFERENCES doctor_visits (id)
    )
    ''')
    
    # Create tests table
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS medical_tests (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        visit_id INTEGER NOT NULL,
        test_name TEXT NOT NULL,
        test_type TEXT NOT NULL,
        test_date DATE,
        test_result TEXT,
        result_date DATE,
        notes TEXT,
        FOREIGN KEY (visit_id) REFERENCES doctor_visits (id)
    )
    ''')
    
    # Create doctor_schedules table (from schema.sql)
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS doctor_schedules (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        doctor_id INTEGER NOT NULL,
        work_hours TEXT, 
        days_off TEXT, 
        lunch_break TEXT, 
        appointment_duration INTEGER DEFAULT 30,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (doctor_id) REFERENCES doctors(id)
    )
    ''')
    
    # Create indexes for fast lookup
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_doctor_schedules_doctor_id ON doctor_schedules(doctor_id)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_appointments_doctor_id ON appointments(doctor_id)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_appointments_date_time ON appointments(appointment_date, appointment_time)")
    
    print("Database tables created successfully")

def hash_password(password):
    """Hash a password using SHA-256"""
    return hashlib.sha256(password.encode()).hexdigest()

def create_sample_data(cursor):
    """Create sample users and doctors data"""
    print("Creating sample data...")
    
    # Create sample doctor users
    cursor.execute("SELECT COUNT(*) FROM users WHERE is_doctor = 1")
    doctor_count = cursor.fetchone()[0]
    
    if doctor_count == 0:
        doctors = [
            ('dr_ahmed', 'doctor123', 'dr.ahmed@hospital.com', 'Dr. Ahmed Khan', '+92 300 5551234', 'Hospital Address, Lahore'),
            ('dr_fatima', 'doctor123', 'dr.fatima@hospital.com', 'Dr. Fatima Ali', '+92 300 5554321', 'Hospital Address, Lahore'),
            ('dr_saeed', 'doctor123', 'dr.saeed@hospital.com', 'Dr. Saeed Malik', '+92 300 5557890', 'Hospital Address, Lahore'),
            ('dr_ayesha', 'doctor123', 'dr.ayesha@hospital.com', 'Dr. Ayesha Siddiqui', '+92 300 5559876', 'Hospital Address, Lahore')
        ]
        
        for doctor in doctors:
            doctor_password = hash_password(doctor[1])
            cursor.execute('''
            INSERT INTO users (username, password_hash, email, full_name, phone, address, is_doctor)
            VALUES (?, ?, ?, ?, ?, ?, 1)
            ''', (doctor[0], doctor_password, doctor[2], doctor[3], doctor[4], doctor[5]))
        print("Sample doctor users created")
    
    # Add sample doctors to doctors table
    cursor.execute("SELECT COUNT(*) FROM doctors")
    doctors_count = cursor.fetchone()[0]
    
    if doctors_count == 0:
        doctors = [
            ('Dr. Ahmed Khan', 'Dermatology', '+92 300 5551234'),
            ('Dr. Fatima Ali', 'Oncology', '+92 300 5554321'),
            ('Dr. Saeed Malik', 'General Medicine', '+92 300 5557890'),
            ('Dr. Ayesha Siddiqui', 'Dermatology', '+92 300 5559876')
        ]
        
        for doctor in doctors:
            cursor.execute('''
            INSERT INTO doctors (name, specialization, contact)
            VALUES (?, ?, ?)
            ''', doctor)
        print("Sample doctors created")
    
    # Get doctor IDs for assigning to patients
    cursor.execute('SELECT id, name FROM doctors')
    doctor_ids = {row[1]: row[0] for row in cursor.fetchall()}
    
    # Add a sample patient user if testing is needed
    cursor.execute("SELECT COUNT(*) FROM users WHERE username = 'test_user'")
    test_user_count = cursor.fetchone()[0]
    
    if test_user_count == 0:
        test_password = hash_password("password123")
        # Assign to Dr. Ahmed Khan
        assigned_doctor_id = doctor_ids.get('Dr. Ahmed Khan')
        cursor.execute('''
        INSERT INTO users (username, password_hash, email, full_name, phone, address, is_doctor, assigned_doctor_id)
        VALUES (?, ?, ?, ?, ?, ?, 0, ?)
        ''', ('test_user', test_password, 'test@example.com', 'Test User', '+92 300 1234567', 'Test Address, Lahore, Pakistan', assigned_doctor_id))
        print("Test user created")
    
    # Add additional sample patients
    cursor.execute("SELECT COUNT(*) FROM users WHERE username = 'patient1'")
    patient_count = cursor.fetchone()[0]
    
    if patient_count == 0:
        patients = [
            ('patient1', 'patient123', 'patient1@example.com', 'Ahmed Ali', '+92 300 1111111', 'Address 1, Lahore', doctor_ids.get('Dr. Ahmed Khan')),
            ('patient2', 'patient123', 'patient2@example.com', 'Fatima Khan', '+92 300 2222222', 'Address 2, Lahore', doctor_ids.get('Dr. Fatima Ali')),
            ('patient3', 'patient123', 'patient3@example.com', 'Mohammad Akram', '+92 300 3333333', 'Address 3, Lahore', doctor_ids.get('Dr. Saeed Malik'))
        ]
        
        for patient in patients:
            patient_password = hash_password(patient[1])
            cursor.execute('''
            INSERT INTO users (username, password_hash, email, full_name, phone, address, is_doctor, assigned_doctor_id)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ''', (patient[0], patient_password, patient[2], patient[3], patient[4], patient[5], 0, patient[6]))
        print("Sample patient users created")

def create_doctor_schedules(cursor):
    """Initialize doctor schedules with default values"""
    print("Creating doctor schedules...")
    
    try:
        # Get all doctors
        cursor.execute('SELECT id FROM doctors')
        doctors = cursor.fetchall()
        
        # Create default schedule for each doctor
        for doctor in doctors:
            doctor_id = doctor[0]
            
            # Check if schedule already exists
            cursor.execute('SELECT id FROM doctor_schedules WHERE doctor_id = ?', (doctor_id,))
            if cursor.fetchone():
                continue
                
            # Default work hours (9 AM to 5 PM, Monday to Friday)
            work_hours = {
                "monday": {"start": "09:00", "end": "17:00"},
                "tuesday": {"start": "09:00", "end": "17:00"},
                "wednesday": {"start": "09:00", "end": "17:00"},
                "thursday": {"start": "09:00", "end": "17:00"},
                "friday": {"start": "09:00", "end": "17:00"}
            }
            
            # Default days off (weekend)
            days_off = ["saturday", "sunday"]
            
            # Default lunch break
            lunch_break = {"start": "12:00", "end": "13:00"}
            
            # Insert default schedule
            cursor.execute('''
            INSERT INTO doctor_schedules 
            (doctor_id, work_hours, days_off, lunch_break, appointment_duration)
            VALUES (?, ?, ?, ?, ?)
            ''', (
                doctor_id, 
                json.dumps(work_hours),  # Convert dict to JSON string
                json.dumps(days_off), 
                json.dumps(lunch_break),
                30  # Default 30-minute appointments
            ))
        
        print("Doctor schedules initialized successfully")
    except Exception as e:
        print(f"Error initializing doctor schedules: {e}")

def update_existing_appointments(cursor):
    """Update existing appointments with doctor_id"""
    print("Updating existing appointments...")
    
    try:
        # Get all doctors
        cursor.execute('SELECT id, name FROM doctors')
        doctors = {row[1]: row[0] for row in cursor.fetchall()}
        
        # Get appointments without doctor_id
        cursor.execute('SELECT id, doctor FROM appointments WHERE doctor_id IS NULL')
        appointments = cursor.fetchall()
        
        # Update appointments with doctor_id
        for appointment in appointments:
            appointment_id, doctor_name = appointment
            
            # Find matching doctor
            doctor_id = doctors.get(doctor_name)
            if doctor_id:
                cursor.execute('UPDATE appointments SET doctor_id = ? WHERE id = ?', 
                             (doctor_id, appointment_id))
        
        print(f"Updated {len(appointments)} existing appointments with doctor_id")
    except Exception as e:
        print(f"Error updating existing appointments: {e}")

if __name__ == "__main__":
    initialize_database() 