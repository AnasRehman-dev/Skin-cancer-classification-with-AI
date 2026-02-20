import streamlit as st
import pandas as pd
from datetime import datetime, date
import sys
import os
import json
import tempfile
from PIL import Image
import tensorflow as tf

# Add the current directory to path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from database.db_utils import (
    get_all_doctors, 
    save_doctor_visit, 
    save_prescribed_medicine, 
    save_medical_test, 
    get_user_doctor_visits,
    get_visit_details,
    get_all_patients,
    get_patient_by_id,
    update_user_profile,
    get_patients_by_doctor_id,
    save_prediction
)
from auth import require_login, is_doctor, logout
from predict import load_model as load_image_model
from predict import predict as predict_image
from prediction import predict as predict_metadata

# Define skin cancer classes for image classification
SKIN_CLASSES = {
    0: 'Melanocytic nevi',
    1: 'Melanoma',
    2: 'Benign keratosis-like lesions',
    3: 'Basal cell carcinoma',
    4: 'Actinic keratoses',
    5: 'Vascular lesions',
    6: 'Dermatofibroma'
}

def doctor_dashboard():
    """Main dashboard for doctors"""
    # Make sure the user is logged in and is a doctor
    user = require_login()
    
    if not is_doctor():
        st.error("Access denied. You must be a doctor to view this page.")
        st.stop()
    
    # Extract the name without "Dr." prefix if it already exists
    doctor_name = user['full_name']
    if doctor_name.startswith("Dr. "):
        doctor_name = doctor_name[4:]  # Remove "Dr. " prefix
    
    st.header(f"Welcome, Dr. {doctor_name}")
    st.markdown("---")
    
    # Move navigation to sidebar
    st.sidebar.title("Doctor Navigation")
    page = st.sidebar.radio(
        "Go to",
        ["Record Patient Visit", "Visit History", "Skin Cancer Diagnosis", "Doctor Profile"]
    )
    
    # Display the selected page
    if page == "Record Patient Visit":
        record_patient_visit(user)
    elif page == "Visit History":
        view_visit_history(user)
    elif page == "Skin Cancer Diagnosis":
        skin_cancer_diagnosis(user)
    elif page == "Doctor Profile":
        doctor_profile(user)

def doctor_profile(user):
    """Doctor profile management page"""
    st.header("🩺 Doctor Profile")
    
    # Display and edit profile information
    with st.form("doctor_profile_form"):
        full_name = st.text_input("Full Name", value=user.get('full_name', ''))
        email = st.text_input("Email Address", value=user.get('email', ''))
        phone = st.text_input("Phone Number", value=user.get('phone', '') if user.get('phone') else "")
        address = st.text_area("Address", value=user.get('address', '') if user.get('address') else "")
        
        submit = st.form_submit_button("Update Profile")
        
        if submit:
            # Update user profile in database
            result = update_user_profile(user['id'], full_name, email, phone, address)
            if result['success']:
                # Update session user data
                user['full_name'] = full_name
                user['email'] = email
                user['phone'] = phone
                user['address'] = address
                st.session_state.user = user
                
                st.success("Profile updated successfully!")
            else:
                st.error(result['error'])
    
    # Logout button outside the forms
    if st.button("Logout", type="primary"):
        logout()
        st.rerun()

def record_patient_visit(user):
    """Record a new patient visit"""
    doctor_user_id = user['id']
    
    st.header("🩺 Record Patient Visit")
    
    # Find doctor ID for the current user
    doctors = get_all_doctors()
    doctor_id = None
    for doc in doctors:
        if doc['name'] == user['full_name']:
            doctor_id = doc['id']
            break
    
    if not doctor_id:
        st.error("Your doctor profile is not found in the system. Please contact an administrator.")
        return
    
    # Get list of assigned patients
    patients = get_patients_by_doctor_id(doctor_id)
    
    if not patients:
        st.info("You don't have any assigned patients yet.")
        return
    
    # Create a dropdown to select patient
    patient_options = {f"{p['full_name']} ({p['username']})": p['id'] for p in patients}
    patient_names = list(patient_options.keys())
    
    # Form validation state
    if 'form_errors' not in st.session_state:
        st.session_state.form_errors = {}
    
    selected_patient_name = st.selectbox("Select Patient", patient_names)
    selected_patient_id = patient_options[selected_patient_name]
    
    # Get patient details
    patient = get_patient_by_id(selected_patient_id)
    
    if patient:
        # Display patient information
        st.subheader("Patient Information")
        col1, col2 = st.columns(2)
        
        with col1:
            st.markdown(f"**Name:** {patient['full_name']}")
            st.markdown(f"**Email:** {patient['email']}")
        
        with col2:
            if patient['phone']:
                st.markdown(f"**Phone:** {patient['phone']}")
            if patient['address']:
                st.markdown(f"**Address:** {patient['address']}")
        
        # Medicine Section - OUTSIDE FORM
        st.subheader("Add Prescribed Medicines")
        
        # Add more medicines option
        if 'medicine_count' not in st.session_state:
            st.session_state.medicine_count = 1
        
        # Store medicines in session state
        if 'medicines' not in st.session_state:
            st.session_state.medicines = []
            
        # Use columns for medicine fields
        med_cols = st.columns(5)
        
        with med_cols[0]:
            medicine_name = st.text_input("Medicine Name", key="med_name_outside")
        
        with med_cols[1]:
            dosage = st.text_input("Dosage (e.g. 250mg)", key="dosage_outside")
        
        with med_cols[2]:
            frequency = st.selectbox("Frequency", 
                                 ["Once daily", "Twice daily", "Three times daily", 
                                  "Four times daily", "As needed", "Other"],
                                 key="frequency_outside")
        
        with med_cols[3]:
            duration = st.text_input("Duration (e.g. 7 days)", key="duration_outside")
        
        with med_cols[4]:
            instructions = st.text_input("Instructions", key="instructions_outside")
        
        add_medicine = st.button("Add Medicine to List")
        
        if add_medicine:
            if not medicine_name:
                st.warning("Please enter a medicine name.")
            else:
                st.session_state.medicines.append({
                    'name': medicine_name,
                    'dosage': dosage,
                    'frequency': frequency,
                    'duration': duration,
                    'instructions': instructions
                })
                st.session_state.medicine_count += 1
                st.rerun()
        
        # Display added medicines
        if st.session_state.medicines:
            st.markdown("#### Added Medicines")
            for i, med in enumerate(st.session_state.medicines):
                st.markdown(f"**{i+1}. {med['name']}** - {med['dosage']} - {med['frequency']} - {med['duration']}")
            
            if st.button("Clear Medicine List"):
                st.session_state.medicines = []
                st.session_state.medicine_count = 1
                st.rerun()
        
        # Medical tests section - OUTSIDE FORM
        st.subheader("Add Medical Tests")
        
        # Add tests option
        if 'test_count' not in st.session_state:
            st.session_state.test_count = 1
        
        # Store tests in session state
        if 'tests' not in st.session_state:
            st.session_state.tests = []
            
        test_cols = st.columns(3)
        
        with test_cols[0]:
            test_name = st.text_input("Test Name", key="test_name_outside")
        
        with test_cols[1]:
            test_type = st.selectbox("Test Type", 
                                  ["Blood Test", "Imaging", "Biopsy", "Culture", "Urinalysis", "Other"],
                                  key="test_type_outside")
        
        with test_cols[2]:
            test_date = st.date_input("Test Date", key="test_date_outside")
        
        add_test = st.button("Add Test to List")
        
        if add_test:
            if not test_name:
                st.warning("Please enter a test name.")
            else:
                st.session_state.tests.append({
                    'name': test_name,
                    'type': test_type,
                    'date': test_date.strftime('%Y-%m-%d')
                })
                st.session_state.test_count += 1
                st.rerun()
        
        # Display added tests
        if st.session_state.tests:
            st.markdown("#### Added Tests")
            for i, test in enumerate(st.session_state.tests):
                st.markdown(f"**{i+1}. {test['name']}** - {test['type']} - {test['date']}")
            
            if st.button("Clear Test List"):
                st.session_state.tests = []
                st.session_state.test_count = 1
                st.rerun()
                
        # Visit form - KEEP THIS IN FORM
        st.subheader("Record Visit Details")
        
        with st.form("visit_form"):
            visit_date = st.date_input("Visit Date", value=date.today())
            visit_time = st.time_input("Visit Time")
            
            diagnosis = st.text_area("Diagnosis", 
                                   placeholder="Enter detailed diagnosis here...")
            
            notes = st.text_area("Additional Notes", 
                               placeholder="Enter any additional notes about the visit...")
            
            # Show summaries of medicines and tests that will be saved
            if st.session_state.medicines:
                st.markdown("#### Medicines to be saved:")
                for i, med in enumerate(st.session_state.medicines):
                    st.markdown(f"**{i+1}. {med['name']}** - {med['dosage']} - {med['frequency']} - {med['duration']}")
            
            if st.session_state.tests:
                st.markdown("#### Tests to be saved:")
                for i, test in enumerate(st.session_state.tests):
                    st.markdown(f"**{i+1}. {test['name']}** - {test['type']} - {test['date']}")
            
            submit = st.form_submit_button("Save Visit Record")
            
            if submit:
                # Validate inputs
                if not diagnosis:
                    st.error("Please enter a diagnosis")
                    return
                
                # Save visit record
                visit_result = save_doctor_visit(
                    user_id=selected_patient_id, 
                    doctor_id=doctor_id, 
                    visit_date=visit_date.strftime('%Y-%m-%d'),
                    diagnosis=diagnosis,
                    notes=notes,
                    visit_time=visit_time.strftime('%H:%M') if visit_time else None
                )
                
                if not visit_result['success']:
                    st.error(f"Error saving visit: {visit_result['error']}")
                    return
                
                visit_id = visit_result['visit_id']
                
                # Save medicines
                for med in st.session_state.medicines:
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
                    save_medical_test(
                        visit_id=visit_id,
                        test_name=test['name'],
                        test_type=test['type'],
                        test_date=test['date']
                    )
                
                # Clear session state
                st.session_state.medicines = []
                st.session_state.tests = []
                st.session_state.medicine_count = 1
                st.session_state.test_count = 1
                
                st.success(f"Visit record saved successfully for {patient['full_name']}!")
                st.rerun()
    else:
        st.error("Patient not found. Please select a valid patient.")

def view_visit_history(user):
    """View patients' visit history"""
    st.header("🩺 Patient Visit History")
    
    # Find doctor ID for the current user
    doctors = get_all_doctors()
    doctor_id = None
    for doc in doctors:
        if doc['name'] == user['full_name']:
            doctor_id = doc['id']
            break
    
    if not doctor_id:
        st.error("Your doctor profile is not found in the system. Please contact an administrator.")
        return
    
    # Get patients assigned to this doctor
    patients = get_patients_by_doctor_id(doctor_id)
    
    if not patients:
        st.info("You don't have any assigned patients yet.")
        return
    
    # Create a dropdown to select patient
    patient_options = {f"{p['full_name']} ({p['username']})": p['id'] for p in patients}
    patient_names = list(patient_options.keys())
    patient_names.insert(0, "All Patients")
    
    selected_patient_name = st.selectbox("Select Patient", patient_names)
    
    # Get visit history based on selection
    if selected_patient_name == "All Patients":
        # Get all visits by this doctor for assigned patients
        visits = []
        for patient in patients:
            patient_visits = get_user_doctor_visits(patient['id'])
            filtered_visits = [v for v in patient_visits if v['doctor_id'] == doctor_id]
            visits.extend(filtered_visits)
    else:
        # Get visits for selected patient
        selected_patient_id = patient_options[selected_patient_name]
        visits = get_user_doctor_visits(selected_patient_id)
        visits = [v for v in visits if v['doctor_id'] == doctor_id]
    
    if not visits:
        st.info("No visit history found.")
        return
    
    # Format the data for display
    formatted_visits = []
    
    for visit in visits:
        # Get patient name
        patient = next((p for p in patients if p['id'] == visit['user_id']), None)
        if not patient:
            continue  # Skip if patient not found
            
        formatted_visits.append({
            "Patient": patient['full_name'],
            "Date": visit['visit_date'],
            "Time": visit['visit_time'] if visit['visit_time'] else "N/A",
            "Diagnosis": visit['diagnosis'][:50] + "..." if len(visit['diagnosis']) > 50 else visit['diagnosis'],
            "visit_id": visit['id']  # Hidden field for showing details
        })
    
    if not formatted_visits:
        st.info("No visit history found for selected patient(s).")
        return
    
    # Convert to DataFrame
    df = pd.DataFrame(formatted_visits)
    
    # Hide the visit_id column
    visible_df = df.drop(columns=['visit_id'])
    
    # Display as table
    st.dataframe(visible_df, use_container_width=True)
    
    # Visit details view
    st.subheader("Visit Details")
    
    # Select visit to view details
    visit_id_to_show = st.selectbox(
        "Select a visit to view details",
        options=df['visit_id'].tolist(),
        format_func=lambda x: f"{df[df['visit_id']==x]['Patient'].iloc[0]} - {df[df['visit_id']==x]['Date'].iloc[0]}"
    )
    
    # Show details for selected visit
    visit_details = get_visit_details(visit_id_to_show)
    
    if visit_details:
        col1, col2 = st.columns(2)
        
        with col1:
            st.markdown(f"**Patient:** {visit_details['patient_name']}")
            st.markdown(f"**Date:** {visit_details['visit_date']}")
            if visit_details['visit_time']:
                st.markdown(f"**Time:** {visit_details['visit_time']}")
        
        with col2:
            st.markdown(f"**Doctor:** {visit_details['doctor_name']}")
            # Only show specialization if it exists
            if 'doctor_specialization' in visit_details and visit_details['doctor_specialization']:
                st.markdown(f"**Specialization:** {visit_details['doctor_specialization']}")
        
        st.markdown("### Diagnosis")
        st.markdown(visit_details['diagnosis'])
        
        if visit_details['notes']:
            st.markdown("### Notes")
            st.markdown(visit_details['notes'])
        
        # Display prescribed medicines
        if visit_details['medicines']:
            st.markdown("### Prescribed Medicines")
            med_data = []
            for med in visit_details['medicines']:
                med_data.append({
                    "Medicine": med['medicine_name'],
                    "Dosage": med['dosage'] or "N/A",
                    "Frequency": med['frequency'] or "N/A",
                    "Duration": med['duration'] or "N/A",
                    "Instructions": med['instructions'] or "N/A"
                })
            
            st.dataframe(pd.DataFrame(med_data), use_container_width=True)
        
        # Display medical tests
        if visit_details['tests']:
            st.markdown("### Medical Tests")
            test_data = []
            for test in visit_details['tests']:
                test_data.append({
                    "Test": test['test_name'],
                    "Type": test['test_type'],
                    "Date": test['test_date'] or "N/A",
                    "Result": test['test_result'] or "Pending",
                    "Result Date": test['result_date'] or "N/A"
                })
            
            st.dataframe(pd.DataFrame(test_data), use_container_width=True)

def skin_cancer_diagnosis(user):
    """Skin cancer diagnosis page for doctors"""
    st.header("🩺 Skin Cancer Diagnosis")
    
    # Diagnosis method selection
    diagnosis_method = st.radio(
        "Select Diagnosis Method",
        ["Image Analysis", "Clinical Features"]
    )
    
    if diagnosis_method == "Image Analysis":
        st.subheader("Image Analysis")
        
        # File uploader for image
        uploaded_file = st.file_uploader("Upload an image of the skin lesion", type=['jpg', 'jpeg', 'png'])
        
        if uploaded_file is not None:
            # Display the uploaded image
            image = Image.open(uploaded_file)
            st.image(image, caption="Uploaded Image", use_column_width=True)
            
            # Save the uploaded file temporarily
            with tempfile.NamedTemporaryFile(delete=False, suffix='.jpg') as tmp_file:
                image.save(tmp_file.name)
                tmp_path = tmp_file.name
            
            # Load model and make prediction
            model = load_image_model('skin_cancer_model.keras')
            if model:
                # Preprocess and predict
                processed_image = preprocess_image(tmp_path)
                if processed_image is not None:
                    result = predict_image(model, processed_image)
                    if result:
                        # Display results
                        st.success("Analysis Complete!")
                        st.markdown(f"""
                        ### Diagnosis Results
                        - **Predicted Condition**: {result['class_name']}
                        - **Confidence**: {result['confidence']:.1f}%
                        """)
                        
                        # Display probabilities
                        st.markdown("### Detailed Probabilities")
                        sorted_probs = sorted(result['all_probabilities'].items(), key=lambda x: x[1], reverse=True)
                        
                        # Create data for bar chart
                        chart_data = pd.DataFrame(
                            [{"Class": k, "Probability (%)": v} for k, v in sorted_probs]
                        )
                        
                        # Display bar chart
                        st.bar_chart(chart_data.set_index("Class"))
                    else:
                        st.error("Error during prediction. Please try another image.")
                else:
                    st.error("Error preprocessing image. Please try another image.")
            else:
                st.error("Error loading model. Please ensure the model file is available.")
            
            # Clean up temporary file
            os.unlink(tmp_path)
    
    else:  # Clinical Features
        st.subheader("Clinical Features Analysis")
        
        # Initialize session state for form values if not exists
        if 'age' not in st.session_state:
            st.session_state.age = 50
        if 'gender' not in st.session_state:
            st.session_state.gender = "Male"
        if 'fitzpatrick' not in st.session_state:
            st.session_state.fitzpatrick = 3
        if 'location' not in st.session_state:
            st.session_state.location = "ARM"
        if 'diameter_1' not in st.session_state:
            st.session_state.diameter_1 = 5.0
        if 'diameter_2' not in st.session_state:
            st.session_state.diameter_2 = 5.0
        if 'itching' not in st.session_state:
            st.session_state.itching = "No"
        if 'growing' not in st.session_state:
            st.session_state.growing = "No"
        if 'pain' not in st.session_state:
            st.session_state.pain = "No"
        if 'bleeding' not in st.session_state:
            st.session_state.bleeding = "No"
        if 'elevation' not in st.session_state:
            st.session_state.elevation = "No"
        if 'smoking' not in st.session_state:
            st.session_state.smoking = "Never"
        if 'cancer_history' not in st.session_state:
            st.session_state.cancer_history = "No"
        if 'skin_cancer_history' not in st.session_state:
            st.session_state.skin_cancer_history = "No"
        if 'pesticide_exposure' not in st.session_state:
            st.session_state.pesticide_exposure = "No"
        if 'piped_water' not in st.session_state:
            st.session_state.piped_water = "Yes"
        if 'sewage_system' not in st.session_state:
            st.session_state.sewage_system = "Yes"
        
        # Demographic Information
        st.markdown("### Demographic Information")
        col1, col2 = st.columns(2)
        
        with col1:
            st.session_state.age = st.number_input("Age", min_value=0, max_value=120, value=st.session_state.age)
            st.session_state.gender = st.selectbox("Gender", ["Male", "Female"], index=0 if st.session_state.gender == "Male" else 1)
        
        with col2:
            st.session_state.fitzpatrick = st.selectbox("Fitzpatrick Skin Type", range(1, 7), index=st.session_state.fitzpatrick-1)
            st.info("""
            Fitzpatrick Skin Type Classification (scale 1-6):
            - Type 1: Very fair skin, always burns, never tans
            - Type 2: Fair skin, burns easily, tans minimally
            - Type 3: Medium skin, sometimes burns, tans gradually
            - Type 4: Olive skin, burns minimally, tans easily
            - Type 5: Brown skin, rarely burns, tans darkly
            - Type 6: Dark brown/black skin, never burns, always tans
            """)
        
        # Medical History Section
        st.markdown("### Medical History")
        col1, col2 = st.columns(2)
        
        with col1:
            st.session_state.smoking = st.radio("Smoking Status", ["Never", "Former", "Current"], index=["Never", "Former", "Current"].index(st.session_state.smoking))
            st.session_state.cancer_history = st.radio("Family History of Cancer", ["Yes", "No"], index=0 if st.session_state.cancer_history == "Yes" else 1)
        
        with col2:
            st.session_state.skin_cancer_history = st.radio("Personal History of Skin Cancer", ["Yes", "No"], index=0 if st.session_state.skin_cancer_history == "Yes" else 1)
        
        # Lesion Information Section
        st.markdown("### Lesion Information")
        col1, col2 = st.columns(2)
        
        with col1:
            locations = ["ARM", "NECK", "FACE", "HAND", "FOREARM", "CHEST", "OTHER"]
            st.session_state.location = st.selectbox("Location", locations, index=locations.index(st.session_state.location))
            st.session_state.diameter_1 = st.number_input("Diameter 1 (mm)", min_value=0.0, max_value=100.0, value=float(st.session_state.diameter_1))
        
        with col2:
            st.session_state.diameter_2 = st.number_input("Diameter 2 (mm)", min_value=0.0, max_value=100.0, value=float(st.session_state.diameter_2))
        
        # Symptoms Section
        st.markdown("### Symptoms")
        col1, col2 = st.columns(2)
        
        with col1:
            st.session_state.itching = st.radio("Itching", ["Yes", "No"], index=0 if st.session_state.itching == "Yes" else 1)
            st.session_state.growing = st.radio("Growing", ["Yes", "No"], index=0 if st.session_state.growing == "Yes" else 1)
            st.session_state.pain = st.radio("Pain", ["Yes", "No"], index=0 if st.session_state.pain == "Yes" else 1)
        
        with col2:
            st.session_state.bleeding = st.radio("Bleeding", ["Yes", "No"], index=0 if st.session_state.bleeding == "Yes" else 1)
            st.session_state.elevation = st.radio("Elevation", ["Yes", "No"], index=0 if st.session_state.elevation == "Yes" else 1)
        
        # Environmental Factors
        st.markdown("### Environmental Factors")
        col1, col2 = st.columns(2)
        
        with col1:
            st.session_state.pesticide_exposure = st.radio("Pesticide Exposure", ["Yes", "No"], index=0 if st.session_state.pesticide_exposure == "Yes" else 1)
        
        with col2:
            st.session_state.piped_water = st.radio("Access to Piped Water", ["Yes", "No"], index=0 if st.session_state.piped_water == "Yes" else 1)
            st.session_state.sewage_system = st.radio("Access to Sewage System", ["Yes", "No"], index=0 if st.session_state.sewage_system == "Yes" else 1)
        
        # Submit button
        submit_button = st.button("Analyze Clinical Features")
        
        if submit_button:
            with st.spinner("Analyzing data..."):
                try:
                    # Prepare input data
                    input_data = {
                        'age': st.session_state.age,
                        'gender': st.session_state.gender,
                        'fitzpatrick': st.session_state.fitzpatrick,
                        'location': st.session_state.location,
                        'diameter_1': st.session_state.diameter_1,
                        'diameter_2': st.session_state.diameter_2,
                        'itching': st.session_state.itching == "Yes",
                        'growing': st.session_state.growing == "Yes",
                        'pain': st.session_state.pain == "Yes",
                        'bleeding': st.session_state.bleeding == "Yes",
                        'elevation': st.session_state.elevation == "Yes",
                        'smoking': st.session_state.smoking.lower(),
                        'cancer_history': st.session_state.cancer_history == "Yes",
                        'skin_cancer_history': st.session_state.skin_cancer_history == "Yes",
                        'pesticide_exposure': st.session_state.pesticide_exposure == "Yes",
                        'piped_water': st.session_state.piped_water == "Yes",
                        'sewage_system': st.session_state.sewage_system == "Yes"
                    }
                    
                    # Make prediction
                    result = predict_metadata(input_data)
                    
                    if "error" in result:
                        st.error(f"Error making prediction: {result['error']}")
                    else:
                        st.success("Analysis Complete!")
                        st.markdown(f"""
                        ### Diagnosis Results
                        - **Predicted Condition**: {result['prediction']}
                        - **Confidence**: {result['confidence']:.1f}%
                        """)
                        
                        # Display probabilities
                        if result['probabilities']:
                            st.markdown("### Detailed Probabilities")
                            sorted_probs = sorted(result['probabilities'].items(), key=lambda x: x[1], reverse=True)
                            
                            # Create data for bar chart
                            chart_data = pd.DataFrame(
                                [{"Class": k, "Probability (%)": v} for k, v in sorted_probs]
                            )
                            
                            # Display bar chart
                            st.bar_chart(chart_data.set_index("Class"))
                
                except Exception as e:
                    st.error(f"Error during analysis: {str(e)}")

if __name__ == "__main__":
    doctor_dashboard() 