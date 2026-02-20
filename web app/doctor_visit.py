import streamlit as st
import pandas as pd
from datetime import datetime
import sys
import os
from database.db_utils import (
    get_all_doctors, 
    save_doctor_visit, 
    save_prescribed_medicine, 
    save_medical_test, 
    get_user_doctor_visits,
    get_visit_details
)
from auth import require_login, is_doctor

# Test types list
TEST_TYPES = [
    "Blood Test",
    "Urine Test",
    "X-Ray",
    "MRI",
    "CT Scan",
    "Ultrasound",
    "Biopsy",
    "Skin Patch Test",
    "Dermatoscopy",
    "Serum Creatinine",
    "Liver Function Test",
    "Complete Blood Count",
    "Other"
]

def doctor_visit_page():
    """Main page for recording doctor visits"""
    # Make sure the user is logged in
    user = require_login()
    
    # Make sure the user is a doctor or redirect
    if not is_doctor():
        st.error("Access denied. This page is only accessible by doctors.")
        st.stop()
    
    st.title("🩺 Doctor Visit")
    st.markdown("Record details from your doctor appointment")
    
    # Get list of doctors
    doctors = get_all_doctors()
    
    if not doctors:
        st.error("No doctors found in the system. Please contact the administrator.")
        return
    
    doctor_names = [doctor['name'] for doctor in doctors]
    doctor_dict = {doctor['name']: doctor['id'] for doctor in doctors}
    
    # Visit information
    st.subheader("Visit Information")
    
    col1, col2 = st.columns(2)
    
    with col1:
        visit_date = st.date_input("Date of Visit", value=datetime.now().date())
    
    with col2:
        # 24-hour time selection
        hour = st.selectbox("Hour", list(range(0, 24)), index=9)  # Default to 9 AM
        minute = st.selectbox("Minute", [0, 15, 30, 45], index=0)  # 15-minute intervals
        visit_time = f"{hour:02d}:{minute:02d}"
        st.write(f"Selected time: {visit_time}")
    
    selected_doctor = st.selectbox("Doctor", doctor_names)
    
    diagnosis = st.text_area("Diagnosis", placeholder="Enter the diagnosis provided by the doctor")
    doctor_notes = st.text_area("Doctor's Notes", placeholder="Enter any notes or comments from the doctor")
    
    # Medicines section
    st.subheader("Prescribed Medicines")
    
    # Container for medicine forms
    medicine_container = st.container()
    
    # State for medicines
    if 'medicines' not in st.session_state:
        st.session_state.medicines = [{
            'name': '',
            'dosage': '',
            'frequency': '',
            'duration': '',
            'instructions': ''
        }]
    
    # Add medicine form
    def add_medicine():
        st.session_state.medicines.append({
            'name': '',
            'dosage': '',
            'frequency': '',
            'duration': '',
            'instructions': ''
        })
    
    # Remove medicine form
    def remove_medicine(idx):
        if len(st.session_state.medicines) > 1:
            st.session_state.medicines.pop(idx)
    
    # Update medicine data
    def update_medicine(idx, field, value):
        st.session_state.medicines[idx][field] = value
    
    # Display medicine forms
    with medicine_container:
        for i, med in enumerate(st.session_state.medicines):
            st.markdown(f"##### Medicine {i+1}")
            
            col1, col2 = st.columns(2)
            with col1:
                name = st.text_input(f"Medicine Name {i+1}", value=med['name'], key=f"med_name_{i}")
                update_medicine(i, 'name', name)
                
                dosage = st.text_input(f"Dosage {i+1}", value=med['dosage'], key=f"med_dosage_{i}", 
                                     placeholder="e.g., 500mg")
                update_medicine(i, 'dosage', dosage)
            
            with col2:
                frequency = st.text_input(f"Frequency {i+1}", value=med['frequency'], key=f"med_freq_{i}", 
                                        placeholder="e.g., Twice daily")
                update_medicine(i, 'frequency', frequency)
                
                duration = st.text_input(f"Duration {i+1}", value=med['duration'], key=f"med_duration_{i}", 
                                       placeholder="e.g., 7 days")
                update_medicine(i, 'duration', duration)
            
            instructions = st.text_area(f"Instructions {i+1}", value=med['instructions'], key=f"med_instr_{i}", 
                                      placeholder="e.g., Take after meals")
            update_medicine(i, 'instructions', instructions)
            
            if i > 0:
                st.button(f"Remove Medicine {i+1}", key=f"remove_med_{i}", on_click=remove_medicine, args=(i,))
            
            st.markdown("---")
    
    st.button("+ Add Another Medicine", on_click=add_medicine)
    
    # Medical tests section
    st.subheader("Medical Tests")
    
    # Container for test forms
    test_container = st.container()
    
    # State for tests
    if 'tests' not in st.session_state:
        st.session_state.tests = [{
            'name': '',
            'type': TEST_TYPES[0],
            'test_date': None,
            'result': '',
            'result_date': None,
            'notes': ''
        }]
    
    # Add test form
    def add_test():
        st.session_state.tests.append({
            'name': '',
            'type': TEST_TYPES[0],
            'test_date': None,
            'result': '',
            'result_date': None,
            'notes': ''
        })
    
    # Remove test form
    def remove_test(idx):
        if len(st.session_state.tests) > 1:
            st.session_state.tests.pop(idx)
    
    # Update test data
    def update_test(idx, field, value):
        st.session_state.tests[idx][field] = value
    
    # Display test forms
    with test_container:
        for i, test in enumerate(st.session_state.tests):
            st.markdown(f"##### Test {i+1}")
            
            col1, col2 = st.columns(2)
            with col1:
                name = st.text_input(f"Test Name {i+1}", value=test['name'], key=f"test_name_{i}")
                update_test(i, 'name', name)
                
                test_type = st.selectbox(f"Test Type {i+1}", TEST_TYPES, 
                                      index=TEST_TYPES.index(test['type']) if test['type'] in TEST_TYPES else 0, 
                                      key=f"test_type_{i}")
                update_test(i, 'type', test_type)
                
                test_date = st.date_input(f"Test Date {i+1}", value=test['test_date'] or datetime.now().date(), key=f"test_date_{i}")
                update_test(i, 'test_date', test_date)
            
            with col2:
                result = st.text_input(f"Result {i+1}", value=test['result'], key=f"test_result_{i}")
                update_test(i, 'result', result)
                
                result_date = st.date_input(f"Result Date {i+1}", value=test['result_date'] or datetime.now().date(), key=f"result_date_{i}")
                update_test(i, 'result_date', result_date)
            
            notes = st.text_area(f"Notes {i+1}", value=test['notes'], key=f"test_notes_{i}")
            update_test(i, 'notes', notes)
            
            if i > 0:
                st.button(f"Remove Test {i+1}", key=f"remove_test_{i}", on_click=remove_test, args=(i,))
            
            st.markdown("---")
    
    st.button("+ Add Another Test", on_click=add_test)
    
    # Submit button
    if st.button("Save Visit Information", type="primary"):
        if not selected_doctor:
            st.error("Please select a doctor.")
            return
        
        # Save visit
        doctor_id = doctor_dict[selected_doctor]
        visit_result = save_doctor_visit(
            user_id=user['id'],
            doctor_id=doctor_id,
            visit_date=visit_date.strftime("%Y-%m-%d"),
            visit_time=visit_time,
            diagnosis=diagnosis,
            notes=doctor_notes
        )
        
        if not visit_result['success']:
            st.error(f"Error saving visit: {visit_result['error']}")
            return
        
        visit_id = visit_result['visit_id']
        
        # Save medicines
        for med in st.session_state.medicines:
            if med['name'].strip():  # Only save if name is provided
                save_prescribed_medicine(
                    visit_id=visit_id,
                    medicine_name=med['name'],
                    dosage=med['dosage'],
                    frequency=med['frequency'],
                    duration=med['duration'],
                    instructions=med['instructions']
                )
        
        # Save tests
        for test in st.session_state.tests:
            if test['name'].strip():  # Only save if name is provided
                save_medical_test(
                    visit_id=visit_id,
                    test_name=test['name'],
                    test_type=test['type'],
                    test_date=test['test_date'].strftime("%Y-%m-%d") if test['test_date'] else None,
                    test_result=test['result'],
                    result_date=test['result_date'].strftime("%Y-%m-%d") if test['result_date'] else None,
                    notes=test['notes']
                )
        
        # Success message
        st.success("Visit information saved successfully!")
        
        # Reset form
        st.session_state.medicines = [{
            'name': '',
            'dosage': '',
            'frequency': '',
            'duration': '',
            'instructions': ''
        }]
        
        st.session_state.tests = [{
            'name': '',
            'type': TEST_TYPES[0],
            'test_date': None,
            'result': '',
            'result_date': None,
            'notes': ''
        }]
        
        # Rerun to clear form
        st.rerun()

def show_visit_history_tab(user_id):
    """Show visit history tab in patient dashboard"""
    st.header("Doctor Visit History")
    
    # Get all visits
    visits = get_user_doctor_visits(user_id)
    
    if not visits:
        st.info("You don't have any doctor visits recorded yet.")
        return
    
    # Format data for display
    formatted_data = []
    
    for visit in visits:
        formatted_data.append({
            "Date": visit['visit_date'],
            "Time": visit.get('visit_time', 'Not recorded'),
            "Doctor": visit['doctor_name'],
            "Specialization": visit['specialization'],
            "Diagnosis": visit['diagnosis'] or "Not specified",
            "visit_id": visit['id']  # Hidden column for reference
        })
    
    # Convert to DataFrame
    df = pd.DataFrame(formatted_data)
    
    # Display as table (excluding the hidden column)
    display_df = df.drop(columns=['visit_id'])
    st.dataframe(display_df, use_container_width=True)
    
    # Visit details expander
    st.subheader("Visit Details")
    selected_visit_idx = st.selectbox(
        "Select a visit to view details",
        range(len(formatted_data)),
        format_func=lambda i: f"{formatted_data[i]['Date']} - {formatted_data[i]['Time']} - {formatted_data[i]['Doctor']}"
    )
    
    if selected_visit_idx is not None:
        selected_visit_id = formatted_data[selected_visit_idx]['visit_id']
        visit_details = get_visit_details(selected_visit_id)
        
        if visit_details:
            # Visit header with key information
            st.markdown(f"### Visit on {visit_details['visit_date']} at {visit_details.get('visit_time', 'Not recorded')} with {visit_details['doctor_name']}")
            
            # Create two columns for diagnosis and notes
            col1, col2 = st.columns(2)
            
            with col1:
                st.info("**Diagnosis**")
                st.write(visit_details['diagnosis'] if visit_details['diagnosis'] else "No diagnosis recorded")
            
            with col2:
                st.info("**Doctor's Notes**")
                st.write(visit_details['notes'] if visit_details['notes'] else "No notes recorded")
            
            # Prescribed medicines in a table
            st.markdown("### Prescribed Medicines")
            if visit_details['medicines']:
                # Create a dataframe for medicines
                medicines_data = []
                
                for med in visit_details['medicines']:
                    medicines_data.append({
                        "Medicine Name": med['medicine_name'],
                        "Dosage": med['dosage'] or "-",
                        "Frequency": med['frequency'] or "-",
                        "Duration": med['duration'] or "-",
                        "Instructions": med['instructions'] or "-"
                    })
                
                # Display medicines as a table
                medicines_df = pd.DataFrame(medicines_data)
                st.dataframe(medicines_df, use_container_width=True)
            else:
                st.info("No medicines prescribed")
            
            # Medical tests in a table
            st.markdown("### Medical Tests")
            if visit_details['tests']:
                # Create a dataframe for tests
                tests_data = []
                
                for test in visit_details['tests']:
                    tests_data.append({
                        "Test Name": test['test_name'],
                        "Type": test.get('test_type', 'Not specified'),
                        "Test Date": test['test_date'] or "-",
                        "Result Date": test['result_date'] or "-",
                        "Result": test['test_result'] or "-",
                        "Notes": test['notes'] or "-"
                    })
                
                # Display tests as a table
                tests_df = pd.DataFrame(tests_data)
                st.dataframe(tests_df, use_container_width=True)
            else:
                st.info("No tests recorded")

if __name__ == "__main__":
    doctor_visit_page() 