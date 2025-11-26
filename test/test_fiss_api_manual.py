import requests
import json

# Configuration
BASE_URL = "https://apidev.fiss.com.vn/api/v1"
ACCESS_TOKEN = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJhY2NvdW50SWQiOjI5MywidXNlcm5hbWUiOiIwOTQzMjIzNDcwIiwiYWNjb3VudFR5cGUiOiJzZWxsZXIiLCJhcGlWZXJzaW9uIjoiMi4xLjMiLCJidWlkIjoiRklTUyIsImlkIjoiOTlkY2Y5ZTgtYTg3Yi00NzFhLThiNDYtNGUyNzQxZGJiMWNkIiwiaWF0IjoxNzY0MDg1Njk4LCJleHAiOjE3NjQ2OTA0OTh9.sivheKUINyYZR4899ncVPdnSjt-STJAq8VE6LdRKmHI"

def test_get_orders():
    # It seems https://apidev.fiss.com.vn is the correct base, but needs version
    base_url = "https://apidev.fiss.com.vn"
    endpoints = ["/orders"]
    
    # Try different ways to pass version
    version_headers_variations = [
        {"x-api-version": "2.1.3"},
        {"api-version": "2.1.3"},
        {"X-API-Version": "2.1.3"},
        {} # Try without just in case
    ]

    for headers_variation in version_headers_variations:
        headers = {
            "Authorization": f"Bearer {ACCESS_TOKEN}",
            "Content-Type": "application/json",
            **headers_variation
        }
        
        for endpoint in endpoints:
            url = f"{base_url}{endpoint}"
            print(f"\nTesting GET {url} with headers {headers_variation}...")
            try:
                response = requests.get(url, headers=headers, timeout=5)
                print(f"Status Code: {response.status_code}")
                
                if response.status_code == 200:
                    print("✅ Success! Found correct configuration.")
                    try:
                        data = response.json()
                        print(json.dumps(data, indent=2, ensure_ascii=False)[:1000] + "...")
                    except:
                        print("Response is not JSON")
                    return # Stop if found
                else:
                     print(f"Response: {response.text[:200]}")
            except Exception as e:
                print(f"❌ Error: {e}")

if __name__ == "__main__":
    test_get_orders()
