import requests

# Put your API key here to test
API_KEY = "AIzaSyC3MGJCPsFdTN5vzrP8NGQ7-EQQVZRICAc"

def test_models():
    if not API_KEY:
        print("Please enter your API Key in the script first.")
        return

    url = f"https://generativelanguage.googleapis.com/v1beta/models?key={API_KEY}"
    print("Fetching available models...\n")
    
    response = requests.get(url)
    
    if response.status_code == 200:
        models = response.json().get('models', [])
        
        valid_models = []
        for m in models:
            if 'generateContent' in m.get('supportedGenerationMethods', []):
                valid_models.append(m.get('name').replace('models/', ''))
                
        print(f"Found {len(valid_models)} models supporting generateContent:")
        for name in valid_models:
            print(f"   - {name}")
            
        print("\nIf you see 'gemini-1.5-flash', 'gemini-1.5-flash-latest', or 'gemini-1.0-pro' in the list above, we can use that EXACT string in app.py!")
    else:
        print(f"Error {response.status_code}: {response.text}")

if __name__ == "__main__":
    test_models()
