import requests
import sys

BASE_URL = "http://127.0.0.1:8000"

def run_tests():
    print("=== STARTING GEOWORK AI INTEGRATION TESTS ===")

    # 1. Register Client User
    client_reg_data = {
        "full_name": "Test Client",
        "email": "client@test.com",
        "password": "clientpassword",
        "role": "client"
    }
    r = requests.post(f"{BASE_URL}/register", json=client_reg_data)
    if r.status_code in [200, 400]:
        print("[PASS] Client Registration successful or already exists")
    else:
        print(f"[FAIL] Client Registration failed: {r.status_code} - {r.text}")
        sys.exit(1)

    # 2. Register Freelancer User
    freelancer_reg_data = {
        "full_name": "Test Freelancer",
        "email": "freelancer@test.com",
        "password": "freelancerpassword",
        "role": "freelancer"
    }
    r = requests.post(f"{BASE_URL}/register", json=freelancer_reg_data)
    if r.status_code in [200, 400]:
        print("[PASS] Freelancer Registration successful or already exists")
    else:
        print(f"[FAIL] Freelancer Registration failed: {r.status_code} - {r.text}")
        sys.exit(1)

    # 3. Login Client
    login_data = {
        "email": "client@test.com",
        "password": "clientpassword"
    }
    r = requests.post(f"{BASE_URL}/login", json=login_data)
    if r.status_code == 200:
        client_token = r.json()["access_token"]
        print("[PASS] Client Login successful")
    else:
        print(f"[FAIL] Client Login failed: {r.status_code} - {r.text}")
        sys.exit(1)

    # 4. Login Freelancer
    login_data = {
        "email": "freelancer@test.com",
        "password": "freelancerpassword"
    }
    r = requests.post(f"{BASE_URL}/login", json=login_data)
    if r.status_code == 200:
        freelancer_token = r.json()["access_token"]
        print("[PASS] Freelancer Login successful")
    else:
        print(f"[FAIL] Freelancer Login failed: {r.status_code} - {r.text}")
        sys.exit(1)

    # 5. Fetch Client Profile /me
    headers = {"Authorization": f"Bearer {client_token}"}
    r = requests.get(f"{BASE_URL}/me", headers=headers)
    if r.status_code == 200 and r.json()["role"] == "client":
        print("[PASS] /me endpoint works for Client")
    else:
        print(f"[FAIL] /me client failed: {r.status_code} - {r.text}")
        sys.exit(1)

    # 6. Create GIS Project
    project_data = {
        "title": "Satellite Forest Coverage Analysis",
        "description": "Analyze Sentinel-2 multispectral images to detect deforestation.",
        "category": "Satellite Analysis",
        "budget": 800.0,
        "duration_days": 10
    }
    r = requests.post(f"{BASE_URL}/projects", json=project_data, headers=headers)
    if r.status_code == 200:
        project_id = r.json()["project_id"]
        print(f"[PASS] Project created successfully: ID {project_id}")
    else:
        print(f"[FAIL] Project creation failed: {r.status_code} - {r.text}")
        sys.exit(1)

    # 7. Create Freelancer Profile
    freelancer_headers = {"Authorization": f"Bearer {freelancer_token}"}
    profile_data = {
        "title": "GIS Developer & Earth Observation Analyst",
        "bio": "Specialized in GEE, python raster processing and ArcGIS.",
        "skills": "QGIS, Satellite Analysis, Python, Sentinel-2",
        "hourly_rate": 45.0,
        "experience_years": 4
    }
    r = requests.post(f"{BASE_URL}/freelancer/profile", json=profile_data, headers=freelancer_headers)
    if r.status_code == 200:
        print("[PASS] Freelancer profile created successfully")
    else:
        print(f"[FAIL] Freelancer profile creation failed: {r.status_code} - {r.text}")
        sys.exit(1)

    # 8. Get AI Recommendations for Project
    r = requests.get(f"{BASE_URL}/recommend/freelancers/{project_id}", headers=headers)
    if r.status_code == 200:
        recommendations = r.json()
        print(f"[PASS] AI Recommendations active. Found {len(recommendations)} matches.")
        for rec in recommendations:
            print(f"  -> Candidate: {rec['name']} | Match Score: {rec['match_score']} | Final Score: {rec['final_score']}")
    else:
        print(f"[FAIL] AI Recommendations failed: {r.status_code} - {r.text}")
        sys.exit(1)

    # 9. Create GIS Layer (Marker)
    geojson_mock = '{"type":"Feature","geometry":{"type":"Point","coordinates":[2.2945,48.8584]},"properties":{"name":"Eiffel Tower"}}'
    r = requests.post(
        f"{BASE_URL}/gis/layer?layer_name=EiffelTower&layer_type=Point&geojson={geojson_mock}", 
        headers=freelancer_headers
    )
    if r.status_code == 200:
        print("[PASS] GIS Layer created successfully")
    else:
        print(f"[FAIL] GIS Layer creation failed: {r.status_code} - {r.text}")
        sys.exit(1)

    # 10. Fetch layers list
    r = requests.get(f"{BASE_URL}/gis/layers")
    if r.status_code == 200:
        layers = r.json()
        print(f"[PASS] GIS Layers directory contains {len(layers)} items.")
    else:
        print(f"[FAIL] Get layers failed: {r.status_code} - {r.text}")
        sys.exit(1)

    print("\n=== ALL INTEGRATION TESTS PASSED SUCCESSFULLY! ===")

if __name__ == "__main__":
    run_tests()
