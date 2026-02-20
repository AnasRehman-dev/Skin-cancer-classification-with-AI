import streamlit as st
import pandas as pd
import json
from datetime import datetime, timedelta
import sys
import os

# Add the current directory to path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from database.db_utils import (
    get_user_predictions, 
    get_user_appointments, 
    get_all_doctors,
    get_doctor_availability,
    save_general_appointment,
    get_assigned_doctor
)
from auth import require_login, profile_management
from doctor_visit import show_visit_history_tab

def patient_dashboard():
    """Display patient dashboard"""
    # Make sure the user is logged in
    user = require_login()
    
    st.title(f"Welcome, {user['full_name']}")
    st.markdown("---")
    
    # Patient tabs - added Book Appointment tab
    tab1, tab2, tab3, tab4, tab5 = st.tabs(["Profile", "Diagnosis History", "Appointments", "Visit History", "Book Appointment"])
    
    with tab1:
        profile_management()
    
    with tab2:
        show_prediction_history(user['id'])
    
    with tab3:
        show_appointments(user['id'])
        
    with tab4:
        show_visit_history_tab(user['id'])
        
    with tab5:
        book_general_appointment(user)

def show_prediction_history(user_id):
    """Show prediction history for a specific user"""
    st.header("Your Skin Cancer Diagnosis History")
    
    # Get prediction history
    predictions = get_user_predictions(user_id)
    
    if not predictions:
        st.info("You haven't had any skin cancer diagnoses yet.")
        return
    
    # Format the data for display
    formatted_data = []
    
    for pred in predictions:
        # Parse clinical features if available
        clinical_features = None
        if pred['clinical_features']:
            try:
                clinical_features = json.loads(pred['clinical_features'])
            except:
                clinical_features = pred['clinical_features']
        
        # Format confidence safely
        confidence_str = "N/A"
        if pred['confidence'] is not None:
            try:
                confidence_str = f"{float(pred['confidence']):.1f}%"
            except (ValueError, TypeError):
                confidence_str = "N/A"
        
        formatted_data.append({
            "Date": datetime.strptime(pred['created_at'], "%Y-%m-%d %H:%M:%S").strftime("%Y-%m-%d %H:%M"),
            "Type": pred['prediction_type'],
            "Result": pred['prediction_result'],
            "Confidence": confidence_str,
            "Recommendation": pred['recommendation']
        })
    
    # Convert to DataFrame
    df = pd.DataFrame(formatted_data)
    
    # Display as table
    st.dataframe(df, use_container_width=True)
    
    # Detailed view for the most recent prediction
    latest_prediction = predictions[0]
    
    # Format latest prediction confidence safely
    confidence_str = "N/A"
    if latest_prediction['confidence'] is not None:
        try:
            confidence_str = f"{float(latest_prediction['confidence']):.1f}%"
        except (ValueError, TypeError):
            confidence_str = "N/A"

    st.subheader("Latest Diagnosis Details")
    st.markdown(f"**Date**: {datetime.strptime(latest_prediction['created_at'], '%Y-%m-%d %H:%M:%S').strftime('%Y-%m-%d %H:%M')}")
    st.markdown(f"**Type**: {latest_prediction['prediction_type']}")
    st.markdown(f"**Result**: {latest_prediction['prediction_result']}")
    st.markdown(f"**Confidence**: {confidence_str}")
    st.markdown(f"**Recommendation**: {latest_prediction['recommendation']}")
    
    # Clinical features if available
    if latest_prediction['clinical_features']:
        st.subheader("Clinical Features Used")
        try:
            features = json.loads(latest_prediction['clinical_features'])
            for key, value in features.items():
                st.markdown(f"**{key.replace('_', ' ').title()}**: {value}")
        except:
            st.text(latest_prediction['clinical_features'])
    
    # Image if available
    if latest_prediction['image_path']:
        st.subheader("Uploaded Image")
        try:
            st.image(latest_prediction['image_path'], caption="Uploaded Image", width=300)
        except:
            st.warning("Image could not be displayed.")

def show_appointments(user_id):
    """Show appointments for a specific user"""
    st.header("Your Appointments")
    
    # Get appointments
    appointments = get_user_appointments(user_id)
    
    if not appointments:
        st.info("You don't have any appointments scheduled.")
        return
    
    # Format the data for display
    formatted_data = []
    
    for appt in appointments:
        # Format confidence safely
        confidence_str = "N/A"
        if appt.get('confidence') is not None:
            try:
                confidence_str = f"{float(appt['confidence']):.1f}%"
            except (ValueError, TypeError):
                confidence_str = "N/A"
        
        # Format doctor with specialization
        doctor_display = appt['doctor']
        if appt.get('doctor_specialization'):
            doctor_display = f"{appt['doctor']} ({appt['doctor_specialization']})"
        
        # For general appointments, prediction_result might be None
        diagnosis = appt.get('prediction_result', 'General Appointment')
        if diagnosis is None:
            diagnosis = 'General Appointment'
        
        formatted_data.append({
            "Date": appt['appointment_date'],
            "Time": appt['appointment_time'],
            "Doctor": doctor_display,
            "Status": appt['status'].capitalize(),
            "Diagnosis": diagnosis,
            "Confidence": confidence_str,
            "Notes": appt['notes'] if appt['notes'] else ""
        })
    
    # Convert to DataFrame
    df = pd.DataFrame(formatted_data)
    
    # Create date filter
    today = datetime.now().strftime("%Y-%m-%d")
    date_filter = st.selectbox(
        "Filter by date",
        ["All", "Upcoming", "Today", "Past"]
    )
    
    filtered_df = df.copy()
    if date_filter == "Upcoming":
        filtered_df = df[df["Date"] >= today]
    elif date_filter == "Today":
        filtered_df = df[df["Date"] == today]
    elif date_filter == "Past":
        filtered_df = df[df["Date"] < today]
    
    # Display as table
    st.dataframe(filtered_df, use_container_width=True)
    
    # Upcoming appointment reminder
    upcoming = df[df["Date"] >= today]
    if not upcoming.empty:
        next_appt = upcoming.iloc[0]
        st.success(f"""
        **Your Next Appointment**:
        - Date: {next_appt['Date']}
        - Time: {next_appt['Time']}
        - Doctor: {next_appt['Doctor']}
        
        Please arrive 15 minutes early with your ID.
        """)

def book_general_appointment(user):
    """Allow patients to book general appointments with their assigned doctor"""
    st.header("Book a General Appointment")
    st.markdown("Use this form to schedule an appointment with your doctor.")
    
    # Get the assigned doctor
    assigned_doctor = get_assigned_doctor(user['id'])
    
    if not assigned_doctor:
        st.error("You don't have an assigned doctor. Please contact the administrator.")
        return
    
    # Create doctor selection with details
    st.subheader("Your Doctor")
    
    # Show doctor details
    st.markdown("#### Doctor Details")
    col1, col2 = st.columns(2)
    with col1:
        st.markdown(f"**Name:** {assigned_doctor['name']}")
        st.markdown(f"**Specialization:** {assigned_doctor['specialization']}")
    with col2:
        if 'qualification' in assigned_doctor and assigned_doctor['qualification']:
            st.markdown(f"**Qualification:** {assigned_doctor['qualification']}")
        if 'experience' in assigned_doctor and assigned_doctor['experience']:
            st.markdown(f"**Experience:** {assigned_doctor['experience']} years")
    
    # Date selection
    st.subheader("Select Date and Time")
    today = datetime.now().date()
    
    # Allow booking up to 30 days in advance
    appointment_date = st.date_input(
        "Select a date",
        value=today + timedelta(days=1),
        min_value=today,
        max_value=today + timedelta(days=30)
    )
    
    # Get available time slots for the doctor and date
    available_slots = get_doctor_availability(assigned_doctor['id'], appointment_date.strftime('%Y-%m-%d'))
    
    if not available_slots:
        st.warning("No available slots for the selected date. Please choose another date.")
    else:
        selected_time = st.selectbox("Select an available time slot", available_slots)
        
        # Appointment reason and notes
        st.subheader("Appointment Details")
        
        appointment_reason = st.selectbox(
            "Reason for appointment",
            ["General Checkup", "Follow-up Visit", "Consultation", "Emergency", "Other"]
        )
        
        if appointment_reason == "Other":
            appointment_reason = st.text_input("Please specify reason")
        
        notes = st.text_area("Additional Notes (Optional)", 
                           placeholder="Please provide any additional information that might be helpful for the doctor.")
        
        # Confirm and book appointment
        if st.button("Confirm Appointment", type="primary"):
            # Combine reason and notes
            combined_notes = f"Reason: {appointment_reason}\n{notes}" if notes else f"Reason: {appointment_reason}"
            
            # Save the appointment
            result = save_general_appointment(
                user_id=user['id'],
                doctor_id=assigned_doctor['id'],
                appointment_date=appointment_date.strftime('%Y-%m-%d'),
                appointment_time=selected_time,
                notes=combined_notes
            )
            
            if result['success']:
                st.success(f"""
                Appointment Booked Successfully!
                
                - **Doctor**: {assigned_doctor['name']} ({assigned_doctor['specialization']})
                - **Date**: {appointment_date.strftime('%B %d, %Y')}
                - **Time**: {selected_time}
                
                Please arrive 15 minutes before your scheduled appointment time.
                """)
            else:
                st.error(f"Error booking appointment: {result['error']}")

if __name__ == "__main__":
    patient_dashboard() 