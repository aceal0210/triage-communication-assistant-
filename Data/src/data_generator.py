import pandas as pd
import numpy as np
import json
from datetime import datetime, timedelta
import random

# Set random seed for reproducibility
np.random.seed(42)
random.seed(42)

# Load symptom bank
with open('symptom_bank.json', 'r') as f:
    config = json.load(f)

# Flatten symptom scores
symptom_scores = {}
all_symptoms_by_category = {}

for category, content in config['symptom_bank'].items():
    all_symptoms_by_category[category] = content['symptoms']
    symptom_scores.update(content['severity_scores'])

# Severity calculation function
def calculate_severity(symptom, red_flag, duration_days, chronic_conditions, has_primary_doctor):
    score = symptom_scores.get(symptom, 3)
    
    if red_flag:
        score += config['scoring_rules']['red_flag_bonus']
    
    if chronic_conditions:
        score += config['scoring_rules']['chronic_conditions_bonus']
    
    if duration_days > 7:
        if symptom in all_symptoms_by_category['red_flag']:
            score += config['scoring_rules']['duration_over_7_days']['red_flag_symptoms']
        else:
            score += config['scoring_rules']['duration_over_7_days']['common_symptoms']
    
    if not has_primary_doctor:
        score += config['scoring_rules']['no_primary_doctor_bonus']
    
    return round(min(max(score, 0), 10), 1)

# Action based on severity thresholds
def get_action(severity_score):
    if severity_score >= 8.0:
        return 'refer_ER'
    elif severity_score >= 6.0:
        return 'escalate_to_nurse'
    elif severity_score >= 4.0:
        return 'refer_virtual_care'
    elif severity_score >= 2.0:
        return 'refer_family_doc'
    else:
        return 'self_care_advice'

# Final outcome based on action (realistic Manitoba distribution)
def get_final_outcome(action):
    outcomes = {
        'refer_ER': np.random.choice(
            ['ER_visit', 'left_without_care', 'admitted'],
            p=[0.80, 0.10, 0.10]
        ),
        'escalate_to_nurse': np.random.choice(
            ['callback_pending', 'resolved', 'ER_visit'],
            p=[0.50, 0.40, 0.10]
        ),
        'refer_virtual_care': np.random.choice(
            ['resolved', 'callback_pending'],
            p=[0.70, 0.30]
        ),
        'refer_family_doc': np.random.choice(
            ['resolved', 'callback_pending'],
            p=[0.85, 0.15]
        ),
        'self_care_advice': np.random.choice(
            ['resolved', 'left_without_care'],
            p=[0.95, 0.05]
        )
    }
    return outcomes[action]

# Seasonal symptom weights (realistic for Manitoba/Canada)
def get_seasonal_symptom(month):
    # Winter months (Nov-Mar): more respiratory
    if month in [11, 12, 1, 2, 3]:
        categories_weights = {
            'common': 0.60,  # Lots of cough, fever, sore throat
            'red_flag': 0.10,
            'mental_health': 0.08,
            'chronic_related': 0.12,
            'other': 0.10
        }
    # Spring (Apr-Jun): allergies, rashes
    elif month in [4, 5, 6]:
        categories_weights = {
            'common': 0.45,
            'red_flag': 0.10,
            'mental_health': 0.10,
            'chronic_related': 0.15,
            'other': 0.20  # More allergic reactions, rashes
        }
    # Summer/Fall (Jul-Oct): balanced
    else:
        categories_weights = {
            'common': 0.50,
            'red_flag': 0.10,
            'mental_health': 0.12,  # Slightly higher mental health
            'chronic_related': 0.18,
            'other': 0.10
        }
    
    category = np.random.choice(
        list(categories_weights.keys()),
        p=list(categories_weights.values())
    )
    
    return random.choice(all_symptoms_by_category[category]), category

# Generate dataset
def generate_dataset(n_patients=10000):
    data = []
    
    # Date range: Jan 1, 2024 - Dec 31, 2025
    start_date = datetime(2024, 1, 1)
    end_date = datetime(2025, 12, 31)
    
    for i in range(n_patients):
        # Generate random timestamp
        random_days = random.randint(0, (end_date - start_date).days)
        random_hours = random.randint(0, 23)
        random_minutes = random.randint(0, 59)
        timestamp = start_date + timedelta(days=random_days, hours=random_hours, minutes=random_minutes)
        
        # Get seasonal symptom
        month = timestamp.month
        symptom, category = get_seasonal_symptom(month)
        
        # Red flag: True if symptom is in red_flag category
        red_flag = (category == 'red_flag')
        
        # Duration: realistic ranges
        if red_flag:
            # Red flags usually recent (hours to few days)
            duration_days = round(np.random.exponential(1.5), 1)
        elif category == 'chronic_related':
            # Chronic symptoms can be longer
            duration_days = round(np.random.uniform(1, 60), 1)
        else:
            # Common symptoms: 1-14 days mostly
            duration_days = round(np.random.gamma(2, 2), 1)
        
        duration_days = max(0.1, min(duration_days, 90))  # Cap at 90 days
        
        # Patient characteristics (Canadian/Manitoba realistic)
        chronic_conditions = np.random.random() < 0.30  # 30% have chronic conditions
        has_primary_doctor = np.random.random() < 0.65  # 65% have family doctor
        
        # Calculate severity
        severity_score = calculate_severity(
            symptom, red_flag, duration_days, 
            chronic_conditions, has_primary_doctor
        )
        
        # Get action based on severity
        action = get_action(severity_score)
        
        # Get final outcome
        final_outcome = get_final_outcome(action)
        
        # Create patient record
        patient = {
            'patient_id': f'pt_{i:05d}',
            'timestamp': timestamp,
            'symptom': symptom,
            'duration_symptom_days': duration_days,
            'severity_score': severity_score,
            'red_flag': red_flag,
            'chronic_conditions_present': chronic_conditions,
            'has_primary_doctor': has_primary_doctor,
            'action': action,
            'final_outcome': final_outcome
        }
        
        data.append(patient)
    
    return pd.DataFrame(data)

# Generate the dataset
print("Generating 10,000 patient records...")
df = generate_dataset(10000)

# Sort by timestamp
df = df.sort_values('timestamp').reset_index(drop=True)

# Save to CSV
output_file = 'manitoba_triage_dataset.csv'
df.to_csv(output_file, index=False)

print(f"\n✅ Dataset generated successfully!")
print(f"📁 Saved to: {output_file}")
print(f"\n📊 Dataset Summary:")
print(f"Total records: {len(df):,}")
print(f"Date range: {df['timestamp'].min()} to {df['timestamp'].max()}")
print(f"\n🩺 Symptom Distribution:")
print(df['symptom'].value_counts().head(10))
print(f"\n⚠️ Red Flags: {df['red_flag'].sum():,} ({df['red_flag'].mean()*100:.1f}%)")
print(f"🏥 Chronic Conditions: {df['chronic_conditions_present'].sum():,} ({df['chronic_conditions_present'].mean()*100:.1f}%)")
print(f"👨‍⚕️ Has Primary Doctor: {df['has_primary_doctor'].sum():,} ({df['has_primary_doctor'].mean()*100:.1f}%)")
print(f"\n📋 Action Distribution:")
print(df['action'].value_counts())
print(f"\n🎯 Final Outcome Distribution:")
print(df['final_outcome'].value_counts())
print(f"\n📈 Severity Score Stats:")
print(df['severity_score'].describe())