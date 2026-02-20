import sqlite3
import hashlib
import json
import os
import uuid
from datetime import datetime, timedelta

# Import database path configuration from init_db
from database.init_db import DB_PATH

def get_db_connection():
    """Create a connection to the database"""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row  # This enables column access by name
    return conn

def hash_password(password):
    """Hash a password for storing"""
    return hashlib.sha256(password.encode()).hexdigest()

def verify_password(stored_password, provided_password):
    """Verify a stored password against a provided password"""
    return stored_password == hash_password(provided_password)

# User management functions
def create_user(username, password, email, full_name, phone=None, address=None, assigned_doctor_id=None):
    """Create a new user"""
    conn = get_db_connection()
    try:
        hashed_password = hash_password(password)
        cursor = conn.cursor()
        cursor.execute('''
        INSERT INTO users (username, password_hash, email, full_name, phone, address, assigned_doctor_id)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        ''', (username, hashed_password, email, full_name, phone, address, assigned_doctor_id))
        conn.commit()
        return {'success': True, 'user_id': cursor.lastrowid}
    except sqlite3.IntegrityError as e:
        return {'success': False, 'error': 'Username or email already exists'}
    except Exception as e:
        return {'success': False, 'error': str(e)}
    finally:
        conn.close()

def get_user_by_username(username):
    """Get user by username"""
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        cursor.execute('SELECT * FROM users WHERE username = ?', (username,))
        user = cursor.fetchone()
        if user:
            return dict(user)
        return None
    finally:
        conn.close()

def login_user(username, password):
    """Login a user by username and password"""
    user = get_user_by_username(username)
    if user and verify_password(user['password_hash'], password):
        return {'success': True, 'user': {k: user[k] for k in user.keys() if k != 'password_hash'}}
    return {'success': False, 'error': 'Invalid username or password'}

def update_user_profile(user_id, full_name=None, email=None, phone=None, address=None):
    """Update user profile information"""
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        updates = []
        params = []
        
        if full_name:
            updates.append("full_name = ?")
            params.append(full_name)
        if email:
            updates.append("email = ?")
            params.append(email)
        if phone:
            updates.append("phone = ?")
            params.append(phone)
        if address:
            updates.append("address = ?")
            params.append(address)
        
        if not updates:
            return {'success': False, 'error': 'No updates provided'}
        
        params.append(user_id)
        query = f"UPDATE users SET {', '.join(updates)} WHERE id = ?"
        cursor.execute(query, params)
        conn.commit()
        
        return {'success': True}
    except sqlite3.IntegrityError as e:
        return {'success': False, 'error': 'Email already exists'}
    except Exception as e:
        return {'success': False, 'error': str(e)}
    finally:
        conn.close()

# Prediction history functions
def save_prediction(user_id, prediction_type, prediction_result, confidence, recommendation, 
                  clinical_features=None, image_path=None):
    """Save a prediction to history"""
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        
        # Convert clinical_features dict to JSON string if provided
        if clinical_features and isinstance(clinical_features, dict):
            clinical_features = json.dumps(clinical_features)
            
        cursor.execute('''
        INSERT INTO prediction_history 
        (user_id, prediction_type, prediction_result, confidence, clinical_features, 
         image_path, recommendation)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        ''', (user_id, prediction_type, prediction_result, confidence, 
              clinical_features, image_path, recommendation))
        
        conn.commit()
        return {'success': True, 'prediction_id': cursor.lastrowid}
    except Exception as e:
        return {'success': False, 'error': str(e)}
    finally:
        conn.close()

def get_user_predictions(user_id):
    """Get prediction history for a user"""
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        cursor.execute('''
        SELECT * FROM prediction_history 
        WHERE user_id = ? 
        ORDER BY created_at DESC
        ''', (user_id,))
        predictions = cursor.fetchall()
        return [dict(prediction) for prediction in predictions]
    finally:
        conn.close()

def get_all_predictions(limit=100):
    """Get all predictions (admin function)"""
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        cursor.execute('''
        SELECT p.*, u.username, u.full_name, u.email 
        FROM prediction_history p
        JOIN users u ON p.user_id = u.id
        ORDER BY p.created_at DESC
        LIMIT ?
        ''', (limit,))
        predictions = cursor.fetchall()
        return [dict(prediction) for prediction in predictions]
    finally:
        conn.close()

# Appointment functions
def save_appointment(user_id, prediction_id, appointment_date, appointment_time, doctor, notes=None):
    """Save an appointment from a prediction"""
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        
        # Extract doctor name from formatted string if needed
        # Format example: "Dr. Ahmad Rashid (Dermatologist)"
        doctor_name = doctor.split(" (")[0] if " (" in doctor else doctor
        
        # Find doctor_id from doctors table
        cursor.execute('SELECT id FROM doctors WHERE name = ?', (doctor_name,))
        doctor_record = cursor.fetchone()
        
        if not doctor_record:
            return {'success': False, 'error': 'Doctor not found'}
            
        doctor_id = doctor_record['id']
        
        # Check if the slot is available
        cursor.execute('''
        SELECT id FROM appointments 
        WHERE doctor_id = ? AND appointment_date = ? AND appointment_time = ?
        ''', (doctor_id, appointment_date, appointment_time))
        
        existing = cursor.fetchone()
        if existing:
            return {'success': False, 'error': 'This time slot is no longer available. Please select another time.'}
        
        # Try to find doctor's user_id
        cursor.execute('SELECT id FROM users WHERE is_doctor = 1 AND full_name = ?', (doctor_name,))
        doctor_user = cursor.fetchone()
        doctor_user_id = doctor_user['id'] if doctor_user else None
        
        # Insert the appointment
        cursor.execute('''
        INSERT INTO appointments 
        (user_id, prediction_id, doctor_id, appointment_date, appointment_time, doctor, notes, doctor_user_id)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ''', (user_id, prediction_id, doctor_id, appointment_date, appointment_time, doctor_name, notes, doctor_user_id))
        
        conn.commit()
        return {'success': True, 'appointment_id': cursor.lastrowid}
    except Exception as e:
        return {'success': False, 'error': str(e)}
    finally:
        conn.close()

def get_user_appointments(user_id):
    """Get appointments for a user"""
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        cursor.execute('''
        SELECT a.*,
               d.specialization as doctor_specialization,
               p.prediction_result, p.confidence
        FROM appointments a
        LEFT JOIN prediction_history p ON a.prediction_id = p.id
        LEFT JOIN doctors d ON d.name = a.doctor
        WHERE a.user_id = ? 
        ORDER BY a.appointment_date ASC, a.appointment_time ASC
        ''', (user_id,))
        appointments = cursor.fetchall()
        return [dict(appointment) for appointment in appointments]
    finally:
        conn.close()

def get_all_appointments():
    """Get all appointments (admin function)"""
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        cursor.execute('''
        SELECT a.*, u.username, u.full_name, u.email, u.phone,
               p.prediction_result, p.confidence,
               d.specialization as doctor_specialization
        FROM appointments a
        JOIN users u ON a.user_id = u.id
        LEFT JOIN prediction_history p ON a.prediction_id = p.id
        LEFT JOIN doctors d ON d.name = a.doctor
        ORDER BY a.appointment_date ASC, a.appointment_time ASC
        ''')
        appointments = cursor.fetchall()
        return [dict(appointment) for appointment in appointments]
    finally:
        conn.close()

def get_doctor_appointments(doctor_user_id):
    """Get appointments for a doctor user"""
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        
        # First, get the doctor ID from the user ID
        cursor.execute('''
        SELECT d.id FROM doctors d
        JOIN users u ON d.name = u.full_name
        WHERE u.id = ? AND u.is_doctor = 1
        ''', (doctor_user_id,))
        
        doctor = cursor.fetchone()
        if not doctor:
            return []
            
        doctor_id = doctor['id']
        
        # Get appointments only from patients assigned to this doctor
        cursor.execute('''
        SELECT a.*, u.username, u.full_name, u.email, u.phone,
               p.prediction_result, p.confidence
        FROM appointments a
        JOIN users u ON a.user_id = u.id
        LEFT JOIN prediction_history p ON a.prediction_id = p.id
        WHERE a.doctor_id = ? AND u.assigned_doctor_id = ?
        ORDER BY a.appointment_date ASC, a.appointment_time ASC
        ''', (doctor_id, doctor_id))
        
        appointments = cursor.fetchall()
        return [dict(appointment) for appointment in appointments]
    finally:
        conn.close()

# Session management functions
def create_session(user_id, expires_days=30):
    """Create a new session for a user"""
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        
        # Generate a unique session ID
        session_id = str(uuid.uuid4())
        
        # Calculate expiration date
        expires_at = (datetime.now() + timedelta(days=expires_days)).strftime('%Y-%m-%d %H:%M:%S')
        
        # Insert the new session
        cursor.execute('''
        INSERT INTO sessions (session_id, user_id, expires_at)
        VALUES (?, ?, ?)
        ''', (session_id, user_id, expires_at))
        
        conn.commit()
        return {'success': True, 'session_id': session_id}
    except Exception as e:
        return {'success': False, 'error': str(e)}
    finally:
        conn.close()

def get_session(session_id):
    """Get a session by its ID and check if it's valid"""
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        
        # Get the session
        cursor.execute('''
        SELECT s.*, u.* FROM sessions s
        JOIN users u ON s.user_id = u.id
        WHERE s.session_id = ? AND s.expires_at > datetime('now')
        ''', (session_id,))
        
        result = cursor.fetchone()
        
        if result:
            # Return user data
            user_data = {}
            for key in result.keys():
                if key not in ('password_hash', 'session_id', 'expires_at'):
                    user_data[key] = result[key]
            
            return {'success': True, 'user': user_data}
        else:
            # Delete expired session
            cursor.execute('DELETE FROM sessions WHERE session_id = ?', (session_id,))
            conn.commit()
            return {'success': False, 'error': 'Session expired or not found'}
    except Exception as e:
        return {'success': False, 'error': str(e)}
    finally:
        conn.close()

def delete_session(session_id):
    """Delete a session"""
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        cursor.execute('DELETE FROM sessions WHERE session_id = ?', (session_id,))
        conn.commit()
        return {'success': True}
    except Exception as e:
        return {'success': False, 'error': str(e)}
    finally:
        conn.close()

def cleanup_expired_sessions():
    """Clean up expired sessions"""
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        cursor.execute('DELETE FROM sessions WHERE expires_at <= datetime("now")')
        conn.commit()
        return {'success': True, 'deleted_count': cursor.rowcount}
    except Exception as e:
        return {'success': False, 'error': str(e)}
    finally:
        conn.close()

# Doctor visit functions
def get_all_doctors():
    """Get all doctors from the database"""
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        cursor.execute('SELECT * FROM doctors ORDER BY name')
        doctors = cursor.fetchall()
        return [dict(doctor) for doctor in doctors]
    finally:
        conn.close()

def get_all_patients():
    """Get all regular users (patients) from the database"""
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        cursor.execute('SELECT id, username, email, full_name, phone, address FROM users WHERE is_doctor = 0 ORDER BY full_name')
        patients = cursor.fetchall()
        return [dict(patient) for patient in patients]
    finally:
        conn.close()

def get_patient_by_id(user_id):
    """Get a specific patient by ID"""
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        cursor.execute('SELECT id, username, email, full_name, phone, address FROM users WHERE id = ? AND is_doctor = 0', (user_id,))
        patient = cursor.fetchone()
        return dict(patient) if patient else None
    finally:
        conn.close()

def save_doctor_visit(user_id, doctor_id, visit_date, diagnosis=None, notes=None, visit_time=None):
    """Save a doctor visit record"""
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        cursor.execute('''
        INSERT INTO doctor_visits 
        (user_id, doctor_id, visit_date, visit_time, diagnosis, notes)
        VALUES (?, ?, ?, ?, ?, ?)
        ''', (user_id, doctor_id, visit_date, visit_time, diagnosis, notes))
        
        conn.commit()
        return {'success': True, 'visit_id': cursor.lastrowid}
    except Exception as e:
        return {'success': False, 'error': str(e)}
    finally:
        conn.close()

def save_prescribed_medicine(visit_id, medicine_name, dosage=None, frequency=None, duration=None, instructions=None):
    """Save a prescribed medicine for a visit"""
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        cursor.execute('''
        INSERT INTO prescribed_medicines 
        (visit_id, medicine_name, dosage, frequency, duration, instructions)
        VALUES (?, ?, ?, ?, ?, ?)
        ''', (visit_id, medicine_name, dosage, frequency, duration, instructions))
        
        conn.commit()
        return {'success': True, 'medicine_id': cursor.lastrowid}
    except Exception as e:
        return {'success': False, 'error': str(e)}
    finally:
        conn.close()

def save_medical_test(visit_id, test_name, test_type, test_date=None, test_result=None, result_date=None, notes=None):
    """Save a medical test for a visit"""
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        
        # If test_name is empty, use the test_type as the name
        if not test_name or test_name.strip() == "":
            test_name = test_type
            
        cursor.execute('''
        INSERT INTO medical_tests 
        (visit_id, test_name, test_type, test_date, test_result, result_date, notes)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        ''', (visit_id, test_name, test_type, test_date, test_result, result_date, notes))
        
        conn.commit()
        return {'success': True, 'test_id': cursor.lastrowid}
    except Exception as e:
        return {'success': False, 'error': str(e)}
    finally:
        conn.close()

def get_user_doctor_visits(user_id):
    """Get all doctor visits for a user"""
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        cursor.execute('''
        SELECT v.*, d.name as doctor_name, d.specialization
        FROM doctor_visits v
        JOIN doctors d ON v.doctor_id = d.id
        WHERE v.user_id = ? 
        ORDER BY v.visit_date DESC
        ''', (user_id,))
        visits = cursor.fetchall()
        return [dict(visit) for visit in visits]
    finally:
        conn.close()

def get_doctor_visits_by_doctor(doctor_id):
    """Get all visits for a specific doctor"""
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        cursor.execute('''
        SELECT v.*, u.full_name as patient_name, u.username as patient_username, d.name as doctor_name, d.specialization
        FROM doctor_visits v
        JOIN users u ON v.user_id = u.id
        JOIN doctors d ON v.doctor_id = d.id
        WHERE v.doctor_id = ? 
        ORDER BY v.visit_date DESC
        ''', (doctor_id,))
        visits = cursor.fetchall()
        return [dict(visit) for visit in visits]
    finally:
        conn.close()

def get_visit_prescribed_medicines(visit_id):
    """Get all prescribed medicines for a visit"""
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        cursor.execute('''
        SELECT * FROM prescribed_medicines
        WHERE visit_id = ?
        ''', (visit_id,))
        medicines = cursor.fetchall()
        return [dict(medicine) for medicine in medicines]
    finally:
        conn.close()

def get_visit_medical_tests(visit_id):
    """Get all medical tests for a visit"""
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        cursor.execute('''
        SELECT * FROM medical_tests
        WHERE visit_id = ?
        ''', (visit_id,))
        tests = cursor.fetchall()
        return [dict(test) for test in tests]
    finally:
        conn.close()

def get_visit_details(visit_id):
    """Get complete details for a doctor visit including medicines and tests"""
    conn = get_db_connection()
    try:
        # Get visit details
        cursor = conn.cursor()
        cursor.execute('''
        SELECT v.*, d.name as doctor_name, d.specialization, u.full_name as patient_name
        FROM doctor_visits v
        JOIN doctors d ON v.doctor_id = d.id
        JOIN users u ON v.user_id = u.id
        WHERE v.id = ?
        ''', (visit_id,))
        visit = cursor.fetchone()
        
        if not visit:
            return None
            
        # Get prescribed medicines
        cursor.execute('''
        SELECT * FROM prescribed_medicines
        WHERE visit_id = ?
        ''', (visit_id,))
        medicines = cursor.fetchall()
        
        # Get medical tests
        cursor.execute('''
        SELECT * FROM medical_tests
        WHERE visit_id = ?
        ''', (visit_id,))
        tests = cursor.fetchall()
        
        # Combine all data
        visit_data = dict(visit)
        visit_data['medicines'] = [dict(med) for med in medicines]
        visit_data['tests'] = [dict(test) for test in tests]
        
        return visit_data
    finally:
        conn.close()

# Doctor availability and general appointments
def get_doctor_availability(doctor_id, date):
    """Get available time slots for a doctor on a specific date"""
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        
        # Default available time slots (9 AM to 5 PM, hourly)
        all_slots = ["09:00 AM", "10:00 AM", "11:00 AM", "12:00 PM", 
                     "01:00 PM", "02:00 PM", "03:00 PM", "04:00 PM"]
        
        # Get doctor's schedule limitations (if any)
        cursor.execute('''
        SELECT work_hours, days_off FROM doctor_schedules 
        WHERE doctor_id = ?
        ''', (doctor_id,))
        
        schedule = cursor.fetchone()
        available_slots = all_slots.copy()
        
        if schedule:
            # Apply schedule limitations
            work_hours = json.loads(schedule['work_hours']) if schedule['work_hours'] else None
            days_off = json.loads(schedule['days_off']) if schedule['days_off'] else []
            
            # Check if the date is a day off
            day_of_week = datetime.strptime(date, '%Y-%m-%d').strftime('%A').lower()
            if day_of_week in days_off:
                return []  # No slots available on days off
                
            # Adjust available slots based on work hours
            if work_hours and day_of_week in work_hours:
                start_time = work_hours[day_of_week].get('start')
                end_time = work_hours[day_of_week].get('end')
                
                if start_time and end_time:
                    # Filter slots based on work hours
                    available_slots = [slot for slot in all_slots if 
                                      slot_in_range(slot, start_time, end_time)]
        
        # Get existing appointments for the doctor on that date
        cursor.execute('''
        SELECT appointment_time FROM appointments 
        WHERE doctor_id = ? AND appointment_date = ?
        ''', (doctor_id, date))
        
        booked_slots = [row['appointment_time'] for row in cursor.fetchall()]
        
        # Remove booked slots from available slots
        for slot in booked_slots:
            if slot in available_slots:
                available_slots.remove(slot)
        
        return available_slots
    
    except Exception as e:
        print(f"Error getting doctor availability: {e}")
        return []
    finally:
        conn.close()

def slot_in_range(slot, start_time, end_time):
    """Check if a time slot is within the given range"""
    # Convert slot (e.g. "09:00 AM") to 24-hour format
    slot_hour = int(slot.split(':')[0])
    if "PM" in slot and slot_hour < 12:
        slot_hour += 12
    elif "AM" in slot and slot_hour == 12:
        slot_hour = 0
        
    # Extract hours from start/end times (assuming they're in 24-hour format)
    start_hour = int(start_time.split(':')[0])
    end_hour = int(end_time.split(':')[0])
    
    return start_hour <= slot_hour < end_hour

def save_general_appointment(user_id, doctor_id, appointment_date, appointment_time, notes=None):
    """Save a general appointment (not linked to a prediction)"""
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        
        # Check if the slot is still available (prevent double booking)
        cursor.execute('''
        SELECT id FROM appointments 
        WHERE doctor_id = ? AND appointment_date = ? AND appointment_time = ?
        ''', (doctor_id, appointment_date, appointment_time))
        
        existing = cursor.fetchone()
        if existing:
            return {'success': False, 'error': 'This time slot is no longer available. Please select another time.'}
        
        # Get doctor information
        cursor.execute('SELECT name FROM doctors WHERE id = ?', (doctor_id,))
        doctor_record = cursor.fetchone()
        
        if not doctor_record:
            return {'success': False, 'error': 'Doctor not found'}
            
        doctor_name = doctor_record['name']
        
        # Try to find doctor's user_id
        cursor.execute('SELECT id FROM users WHERE is_doctor = 1 AND full_name = ?', (doctor_name,))
        doctor_user = cursor.fetchone()
        doctor_user_id = doctor_user['id'] if doctor_user else None
        
        # Insert the appointment - note the column list doesn't include prediction_id
        cursor.execute('''
        INSERT INTO appointments 
        (user_id, doctor_id, doctor, appointment_date, appointment_time, notes, doctor_user_id, status)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ''', (user_id, doctor_id, doctor_name, appointment_date, appointment_time, notes, doctor_user_id, 'scheduled'))
        
        conn.commit()
        return {'success': True, 'appointment_id': cursor.lastrowid}
    
    except Exception as e:
        return {'success': False, 'error': str(e)}
    finally:
        conn.close()

# Doctor schedule management functions
def get_doctor_schedule(doctor_id):
    """Get a doctor's schedule"""
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        cursor.execute('''
        SELECT * FROM doctor_schedules WHERE doctor_id = ?
        ''', (doctor_id,))
        schedule = cursor.fetchone()
        return dict(schedule) if schedule else None
    except Exception as e:
        print(f"Error getting doctor schedule: {e}")
        return None
    finally:
        conn.close()

def update_doctor_schedule(doctor_id, work_hours, days_off, appointment_duration=30):
    """Update a doctor's schedule"""
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        
        # Check if schedule exists
        cursor.execute('SELECT id FROM doctor_schedules WHERE doctor_id = ?', (doctor_id,))
        schedule = cursor.fetchone()
        
        if schedule:
            # Update existing schedule
            cursor.execute('''
            UPDATE doctor_schedules 
            SET work_hours = ?, days_off = ?, appointment_duration = ?, updated_at = CURRENT_TIMESTAMP
            WHERE doctor_id = ?
            ''', (work_hours, days_off, appointment_duration, doctor_id))
        else:
            # Create new schedule
            cursor.execute('''
            INSERT INTO doctor_schedules 
            (doctor_id, work_hours, days_off, appointment_duration)
            VALUES (?, ?, ?, ?)
            ''', (doctor_id, work_hours, days_off, appointment_duration))
        
        conn.commit()
        return {'success': True}
    except Exception as e:
        return {'success': False, 'error': str(e)}
    finally:
        conn.close()

def create_doctor_user(username, password, email, full_name, phone=None, address=None, 
                   specialization=None, qualifications=None, experience=None):
    """Create a new doctor user and add entry to doctors table"""
    conn = get_db_connection()
    try:
        # Start a transaction
        conn.execute("BEGIN TRANSACTION")
        
        # Create user with is_doctor=1
        hashed_password = hash_password(password)
        cursor = conn.cursor()
        cursor.execute('''
        INSERT INTO users (username, password_hash, email, full_name, phone, address, is_doctor)
        VALUES (?, ?, ?, ?, ?, ?, 1)
        ''', (username, hashed_password, email, full_name, phone, address))
        
        user_id = cursor.lastrowid
        
        # Add to doctors table
        cursor.execute('''
        INSERT INTO doctors (name, specialization, contact, qualification, experience)
        VALUES (?, ?, ?, ?, ?)
        ''', (full_name, specialization, phone, qualifications, experience))
        
        doctor_id = cursor.lastrowid
        
        # Commit the transaction
        conn.commit()
        return {'success': True, 'user_id': user_id, 'doctor_id': doctor_id}
    except sqlite3.IntegrityError as e:
        conn.rollback()
        return {'success': False, 'error': 'Username or email already exists'}
    except Exception as e:
        conn.rollback()
        return {'success': False, 'error': str(e)}
    finally:
        conn.close()

def get_patients_by_doctor_id(doctor_id):
    """Get all patients assigned to a specific doctor"""
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        cursor.execute('''
        SELECT * FROM users 
        WHERE is_doctor = 0 AND assigned_doctor_id = ?
        ''', (doctor_id,))
        patients = cursor.fetchall()
        return [dict(patient) for patient in patients]
    finally:
        conn.close()

def get_assigned_doctor(user_id):
    """Get the assigned doctor for a patient"""
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        cursor.execute('''
        SELECT d.* FROM doctors d
        JOIN users u ON d.id = u.assigned_doctor_id
        WHERE u.id = ?
        ''', (user_id,))
        doctor = cursor.fetchone()
        return dict(doctor) if doctor else None
    finally:
        conn.close()

def update_patient_doctor(user_id, doctor_id):
    """Update the assigned doctor for a patient"""
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        cursor.execute('''
        UPDATE users SET assigned_doctor_id = ?
        WHERE id = ? AND is_doctor = 0
        ''', (doctor_id, user_id))
        conn.commit()
        return {'success': True}
    except Exception as e:
        return {'success': False, 'error': str(e)}
    finally:
        conn.close() 