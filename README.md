# EdgeCare: Automated Phone Triage Communication Assistant

**Team Astra**  
AI at the Edge of Innovation Hackathon Submission

EdgeCare is a prototype healthcare intake assistant. It uses large language models and machine learning to support safe triage, reduce clinician workload, and improve the flow of information between patients and healthcare providers.

## Problem

Canada's healthcare system is under serious strain.

- An estimated 15,000 Canadians die each year due to hospital overcrowding  
- Nurses are overwhelmed by administrative intake work  
- Systems like Health Links are helpful but rely on long phone calls and manual work

Patients are waiting too long. Nurses are burned out. Many avoid care altogether.

## Solution

Astra automates the first step of patient intake. It guides patients through a triage conversation using an AI model and outputs a structured chart for healthcare professionals to review.

This allows:

- Less hold time for patients  
- Fewer manual steps for nurses  
- Safer routing of non-urgent cases  
- Automatic escalation for urgent or unclear situations  

This is not a diagnosis tool. Final clinical decisions stay with healthcare professionals.

## Workflow

1. Patient calls a triage number  
2. AI assistant asks questions based on clinical logic  
3. Patient responds to questions in natural language  
4. A Random Forest model checks for urgency or red flags  
5. A clean summary is generated and reviewed by a clinician

## Model Design

- **LLM (DeepSeek-v32)** handles reasoning and follow-up questions  
- **LLM (Gemma-3-27b)** makes the conversation sound patient-friendly  
- **Random Forest Classifier** detects urgent cases based on symptoms and context  
- **Structured Output Generator** produces a chart-like summary for review

## Dataset and ML Pipeline

- Synthetic dataset with 6000 records on over 50 symptom types  
- Features include:  
  - Age group  
  - Symptom history  
  - Time of week  
  - Presence of red flags  
- One-hot encoding for symptom types  
- Model trained with scikit-learn  
- Precision, recall, and F1-score are measured to evaluate performance  

## Safety

- Escalates every case with red flags  
- Escalates when the model is not confident  
- Patient language is handled with care  
- No diagnosis is made by the system  
- Intended for decision support only  

## Team

- **Vance Castro**  
- **Qlirim Teneqja**
- **Aylie Nagler**
- **Zainab Hassan**

## Tech Stack

- Python 3.11  
- FastAPI  
- Streamlit  
- HuggingFace Transformers  
- scikit-learn  

## Impact

EdgeCare reduces time spent on intake and routing. It supports patients with quicker responses and helps nurses focus on clinical decisions, not call handling. It brings safety, structure, and speed to an area of healthcare that needs it urgently.
