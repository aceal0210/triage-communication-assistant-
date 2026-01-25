"""Demo scenarios for hackathon presentation"""

DEMO_SCENARIOS = {
    "scenario_a": {
        "name": "Non-Urgent Care",
        "description": "Common cold symptoms - should route to primary care",
        "responses": [
            "I've had a runny nose and sore throat for 3 days",
            "No, no fever",
            "Just some mild fatigue, nothing serious",
            "No, I can breathe fine",
            "No other symptoms"
        ]
    },
    
    "scenario_b": {
        "name": "Red Flag Emergency",
        "description": "Severe chest pain - should route to emergency",
        "responses": [
            "I'm having severe chest pain",
            "Yes, it's crushing pain in the center of my chest",
            "It started about 20 minutes ago",
            "Yes, I feel short of breath and I'm sweating a lot",
            "The pain is radiating down my left arm"
        ]
    },
    
    "scenario_c": {
        "name": "Ambiguous Case",
        "description": "Moderate abdominal pain - tests LLM reasoning",
        "responses": [
            "I have stomach pain that's been bothering me",
            "It's in my lower right abdomen",
            "It's been getting worse over the last 6 hours",
            "Yes, I feel a bit nauseous",
            "No vomiting, but I have no appetite",
            "Maybe a slight fever, I feel warm"
        ]
    }
}
