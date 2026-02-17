import json

class SeverityCalculator:
    def __init__(self, symptom_bank_path='symptom_bank.json'):
        """Load symptom bank from JSON file"""
        with open(symptom_bank_path, 'r') as f:
            self.config = json.load(f)
        
        # Flatten all severity scores into one dict for easy lookup
        self.severity_scores = {}
        for category in self.config['symptom_bank'].values():
            if 'severity_scores' in category:
                self.severity_scores.update(category['severity_scores'])
        
        self.rules = self.config['scoring_rules']
        self.thresholds = self.config['triage_thresholds']
    
    def calculate_severity(self, symptom, red_flag, duration_days, 
                          chronic_conditions, has_primary_doctor):
        """
        Calculate severity score based on patient data
        """
        # Get base score from symptom
        score = self.severity_scores.get(symptom, 3)  # Default 3 if not found
        
        # Apply red flag bonus
        if red_flag:
            score += self.rules['red_flag_bonus']
        
        # Apply chronic conditions bonus
        if chronic_conditions:
            score += self.rules['chronic_conditions_bonus']
        
        # Apply duration bonus
        if duration_days > 7:
            if self.is_red_flag_symptom(symptom):
                score += self.rules['duration_over_7_days']['red_flag_symptoms']
            else:
                score += self.rules['duration_over_7_days']['common_symptoms']
        
        # Apply no primary doctor bonus
        if not has_primary_doctor:
            score += self.rules['no_primary_doctor_bonus']
        
        # Clamp to valid range
        score = max(self.rules['min_score'], min(score, self.rules['max_score']))
        
        return round(score, 1)
    
    def is_red_flag_symptom(self, symptom):
        """Check if symptom is in red_flag category"""
        return symptom in self.config['symptom_bank']['red_flag']['symptoms']
    
    def get_triage_action(self, severity_score):
        """Get recommended action based on severity score"""
        for level, criteria in self.thresholds.items():
            min_score = criteria['min_score']
            max_score = criteria.get('max_score', float('inf'))
            
            if min_score <= severity_score <= max_score:
                return {
                    'level': level,
                    'action': criteria['action'],
                    'description': criteria['description']
                }
        
        return None
    
    def get_all_symptoms(self):
        """Get list of all available symptoms"""
        all_symptoms = []
        for category in self.config['symptom_bank'].values():
            if 'symptoms' in category:
                all_symptoms.extend(category['symptoms'])
        return all_symptoms


# # Usage example
# if __name__ == "__main__":
#     calc = SeverityCalculator()
    
#     # Test case 1: Emergency
#     score = calc.calculate_severity(
#         symptom="chest pain",
#         red_flag=True,
#         duration_days=0.5,
#         chronic_conditions=True,
#         has_primary_doctor=False
#     )
#     action = calc.get_triage_action(score)
#     print(f"Severity: {score} → {action['action']} ({action['description']})")
#     # Output: Severity: 11.5 → refer_ER (Immediate emergency care required)
    
#     # Test case 2: Self-care
#     score = calc.calculate_severity(
#         symptom="runny nose",
#         red_flag=False,
#         duration_days=2,
#         chronic_conditions=False,
#         has_primary_doctor=True
#     )
#     action = calc.get_triage_action(score)
#     print(f"Severity: {score} → {action['action']} ({action['description']})")
#     # Output: Severity: 2.0 → refer_family_doc (Routine care within days)
    
#     # List all symptoms
#     print(f"\nTotal symptoms available: {len(calc.get_all_symptoms())}")