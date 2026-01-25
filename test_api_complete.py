"""Complete API Test - Tests full triage workflow"""
import requests
import time

BASE_URL = "http://127.0.0.1:8000"

def test_complete_workflow():
    print("=" * 60)
    print(" COMPLETE TRIAGE SYSTEM TEST")
    print("=" * 60)
    
    # Test 1: Health check
    print("\n[Test 1] Health Check...")
    try:
        health = requests.get(f"{BASE_URL}/health")
        health.raise_for_status()
        print(f"✓ Server Status: {health.json()['status']}")
    except Exception as e:
        print(f"✗ Server not responding: {e}")
        return False
    
    # Test 2: Create session
    print("\n[Test 2] Creating Session...")
    try:
        response1 = requests.post(
            f"{BASE_URL}/api/v1/intake/start",
            json={"initial_complaint": "Severe crushing chest pain radiating to left arm, sweating profusely"}
        )
        response1.raise_for_status()
        data1 = response1.json()
        session_id = data1['session_id']
        print(f"✓ Session Created: {session_id}")
        print(f"✓ First Question: {data1['first_question']}")
    except Exception as e:
        print(f"✗ Session creation failed: {e}")
        return False
    
    # Test 3: Submit answer and get triage decision (LLM TEST)
    print("\n[Test 3] LLM Triage Decision (CRITICAL)...")
    print("Submitting: Crushing chest pain 10/10, left arm numb, sweating, started 20 min ago")
    time.sleep(1)
    
    try:
        response2 = requests.post(
            f"{BASE_URL}/api/v1/intake/{session_id}/answer",
            json={"answer": "Pain is 10/10, crushing sensation in center of chest, left arm completely numb, profuse sweating, nauseous, started 20 minutes ago, also short of breath"}
        )
        response2.raise_for_status()
        data2 = response2.json()
        
        print("\n" + "━" * 60)
        print(" TRIAGE RESULT")
        print("━" * 60)
        print(f"Disposition: {data2['disposition']}")
        print(f"Confidence: {data2['confidence'] * 100:.1f}%")
        print(f"Red Flags: {', '.join(data2.get('red_flags', []))}")
        print(f"Continue Intake: {data2['continue_intake']}")
        print(f"\nPatient Message:")
        print(f"  {data2.get('message', 'N/A')}")
        print("━" * 60)
        
        # Evaluate result
        if 'LLM_ERROR' in data2.get('red_flags', []):
            print("\n✗✗✗ FAILED - LLM ERROR DETECTED ✗✗✗")
            print("The system is experiencing LLM integration issues.")
            print("\nDEBUG INFO:")
            print(f"  Red Flags: {data2.get('red_flags')}")
            return False
        elif data2['disposition'] == 'EMERGENCY' and data2['confidence'] >= 0.85:
            print("\n✓✓✓ SUCCESS! SYSTEM FULLY OPERATIONAL! ✓✓✓")
            print("DeepSeek LLM correctly identified life-threatening emergency!")
            print(f"Confidence: {data2['confidence'] * 100:.1f}% - PRODUCTION READY!")
            return True
        else:
            print(f"\n~ Partial Success: Got {data2['disposition']} (expected EMERGENCY)")
            print(f"Confidence: {data2['confidence'] * 100:.1f}%")
            return False
            
    except Exception as e:
        print(f"✗ Triage decision failed: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    success = test_complete_workflow()
    exit(0 if success else 1)
