import requests
import sys

BASE_URL = "http://127.0.0.1:8000"

def run_tests():
    print("=== STARTING COMPREHENSIVE GEOWORK AI INTEGRATION TESTS ===")

    # ==========================================
    # 1. SECURITY & CORS VERIFICATION
    # ==========================================
    print("\n--- Testing CORS & Security Configuration ---")
    
    # Check OPTIONS preflight request for CORS headers
    cors_headers = {
        "Origin": "http://example.com",
        "Access-Control-Request-Method": "POST",
        "Access-Control-Request-Headers": "content-type"
    }
    r = requests.options(f"{BASE_URL}/register", headers=cors_headers)
    if r.status_code == 200 and "access-control-allow-origin" in r.headers:
        print("[PASS] CORS preflight headers verified successfully")
    else:
        print(f"[FAIL] CORS preflight failed: {r.status_code} - {r.headers}")
        sys.exit(1)

    # ==========================================
    # 2. USER REGISTRATION & AUTHENTICATION (JWT, Bcrypt)
    # ==========================================
    print("\n--- Testing Authentication Flow (JWT / Bcrypt) ---")
    
    import random
    rand_suffix = random.randint(1000, 9999)
    client_email = f"client_{rand_suffix}@test.com"
    freelancer_email = f"freelancer_{rand_suffix}@test.com"

    # Register Client
    client_reg_data = {
        "full_name": "Test Client",
        "email": client_email,
        "password": "secureclientpassword",
        "role": "client"
    }
    r = requests.post(f"{BASE_URL}/register", json=client_reg_data)
    if r.status_code == 200:
        client_user_id = r.json()["user_id"]
        print(f"[PASS] Client registered successfully: {client_email}")
    else:
        print(f"[FAIL] Client Registration failed: {r.status_code} - {r.text}")
        sys.exit(1)

    # Register Freelancer
    freelancer_reg_data = {
        "full_name": "Test Freelancer",
        "email": freelancer_email,
        "password": "securefreelancerpassword",
        "role": "freelancer"
    }
    r = requests.post(f"{BASE_URL}/register", json=freelancer_reg_data)
    if r.status_code == 200:
        freelancer_user_id = r.json()["user_id"]
        print(f"[PASS] Freelancer registered successfully: {freelancer_email}")
    else:
        print(f"[FAIL] Freelancer Registration failed: {r.status_code} - {r.text}")
        sys.exit(1)

    # Login Client (Success)
    r = requests.post(f"{BASE_URL}/login", json={"email": client_email, "password": "secureclientpassword"})
    if r.status_code == 200:
        client_token = r.json()["access_token"]
        client_headers = {"Authorization": f"Bearer {client_token}"}
        print("[PASS] Client login success, token retrieved")
    else:
        print(f"[FAIL] Client login failed: {r.status_code} - {r.text}")
        sys.exit(1)

    # Login Freelancer (Success)
    r = requests.post(f"{BASE_URL}/login", json={"email": freelancer_email, "password": "securefreelancerpassword"})
    if r.status_code == 200:
        freelancer_token = r.json()["access_token"]
        freelancer_headers = {"Authorization": f"Bearer {freelancer_token}"}
        print("[PASS] Freelancer login success, token retrieved")
    else:
        print(f"[FAIL] Freelancer login failed: {r.status_code} - {r.text}")
        sys.exit(1)

    # Login Failure (Invalid Credentials)
    r = requests.post(f"{BASE_URL}/login", json={"email": client_email, "password": "wrongpassword"})
    if r.status_code == 401:
        print("[PASS] Login failure with invalid credentials returns 401 correctly")
    else:
        print(f"[FAIL] Expected 401 for invalid credentials but got: {r.status_code} - {r.text}")
        sys.exit(1)

    # Protected Endpoint Check
    r = requests.get(f"{BASE_URL}/me", headers={"Authorization": "Bearer invalidtoken"})
    if r.status_code == 401:
        print("[PASS] Accessing protected endpoint with invalid token returns 401")
    else:
        print(f"[FAIL] Expected 401 for invalid token but got: {r.status_code} - {r.text}")
        sys.exit(1)

    # ==========================================
    # 3. WALLET, DEPOSITS, SUBSCRIPTION & ESCROW (PAYMENTS)
    # ==========================================
    print("\n--- Testing Payments, Wallet, Subscription, and Escrow ---")

    # Check Client Initial Wallet Balance (Seed is 1000.0)
    r = requests.get(f"{BASE_URL}/wallet", headers=client_headers)
    if r.status_code == 200:
        client_balance = r.json()["balance"]
        print(f"[PASS] Client initial balance is: INR{client_balance}")
    else:
        print(f"[FAIL] Client wallet fetch failed: {r.status_code} - {r.text}")
        sys.exit(1)

    # Check Freelancer Initial Wallet Balance (Seed is 1000.0)
    r = requests.get(f"{BASE_URL}/wallet", headers=freelancer_headers)
    if r.status_code == 200:
        freelancer_balance = r.json()["balance"]
        print(f"[PASS] Freelancer initial balance is: INR{freelancer_balance}")
    else:
        print(f"[FAIL] Freelancer wallet fetch failed: {r.status_code} - {r.text}")
        sys.exit(1)

    # Stripe Session Creation
    r = requests.post(f"{BASE_URL}/payments/stripe/create-session?amount=2000.0", headers=client_headers)
    if r.status_code == 200:
        stripe_res = r.json()
        stripe_tx_id = stripe_res["tx_id"]
        print("[PASS] Stripe checkout session created successfully")
        
        # Verify Stripe callback (success redirect)
        r_success = requests.get(
            f"{BASE_URL}/payments/stripe/success?session_id=mock_cs_stripe_test&tx_id={stripe_tx_id}", 
            headers=client_headers,
            allow_redirects=False
        )
        if r_success.status_code in [200, 302, 307]:
            print("[PASS] Stripe success callback processed successfully")
        else:
            print(f"[FAIL] Stripe callback failed: {r_success.status_code} - {r_success.text}")
            sys.exit(1)
    else:
        print(f"[FAIL] Stripe session creation failed: {r.status_code} - {r.text}")
        sys.exit(1)

    # Razorpay Order Creation
    r = requests.post(f"{BASE_URL}/payments/razorpay/create-order", json={"amount": 3000.0}, headers=client_headers)
    if r.status_code == 200:
        rzp_res = r.json()
        rzp_order_id = rzp_res["order_id"]
        rzp_tx_id = rzp_res["tx_id"]
        print("[PASS] Razorpay order created successfully")
        
        # Verify Razorpay signature verification
        verify_payload = {
            "razorpay_payment_id": "pay_mock_test",
            "razorpay_order_id": rzp_order_id,
            "razorpay_signature": "mock_sig_pay_mock_test",
            "tx_id": rzp_tx_id
        }
        r_verify = requests.post(f"{BASE_URL}/payments/razorpay/verify-payment", json=verify_payload, headers=client_headers)
        if r_verify.status_code == 200:
            print("[PASS] Razorpay payment signature verified successfully")
        else:
            print(f"[FAIL] Razorpay verification failed: {r_verify.status_code} - {r_verify.text}")
            sys.exit(1)
    else:
        print(f"[FAIL] Razorpay order creation failed: {r.status_code} - {r.text}")
        sys.exit(1)

    # Check balance after deposits (1000 seed + 2000 stripe + 3000 razorpay = 6000)
    r = requests.get(f"{BASE_URL}/wallet", headers=client_headers)
    if r.status_code == 200 and r.json()["balance"] == 6000.0:
        print("[PASS] Wallet balance matches expected total of INR6000.0")
    else:
        print(f"[FAIL] Wallet balance mismatch: {r.json()['balance']} vs 6000.0")
        sys.exit(1)

    # Subscribe Client to Plan (Startup Plan is 4999.00)
    r = requests.post(f"{BASE_URL}/subscriptions/startup", headers=client_headers)
    if r.status_code == 200:
        sub_info = r.json()
        print(f"[PASS] Subscribed client to STARTUP plan: {sub_info['message']}")
    else:
        print(f"[FAIL] Subscription purchase failed: {r.status_code} - {r.text}")
        sys.exit(1)

    # Verify Client Subscription Status
    r = requests.get(f"{BASE_URL}/subscriptions/me", headers=client_headers)
    if r.status_code == 200 and r.json()["plan_name"] == "STARTUP" and r.json()["active"] is True:
        print("[PASS] Subscription status registered and active")
    else:
        print(f"[FAIL] Subscription verification mismatch: {r.json()}")
        sys.exit(1)

    # Check Client balance after subscription (6000 - 4999 = 1001)
    r = requests.get(f"{BASE_URL}/wallet", headers=client_headers)
    client_new_balance = r.json()["balance"]
    if r.status_code == 200 and client_new_balance == 1001.0:
        print(f"[PASS] Wallet balance after subscription is correct: INR{client_new_balance}")
    else:
        print(f"[FAIL] Client balance after subscription is incorrect: {client_new_balance}")
        sys.exit(1)

    # ==========================================
    # 4. MARKETPLACE, AI MATCHING, PROPOSALS & ESCROW LOCKING
    # ==========================================
    print("\n--- Testing Marketplace, AI Recommendations, Proposals, and Escrow Locking ---")

    # Create Freelancer Profile (Identity pending)
    profile_data = {
        "title": "GIS Expert Developer",
        "bio": "Expert in QGIS plugins, satellite imaging analysis, and remote sensing.",
        "skills": "QGIS, Satellite Analysis, Web GIS, Python",
        "hourly_rate": 50.0,
        "experience_years": 5
    }
    r = requests.post(f"{BASE_URL}/freelancer/profile", json=profile_data, headers=freelancer_headers)
    if r.status_code == 200:
        print("[PASS] Freelancer profile created successfully")
    else:
        print(f"[FAIL] Freelancer profile creation failed: {r.status_code}")
        sys.exit(1)

    # Post Project
    project_data = {
        "title": "Web GIS Mapping Dashboard",
        "description": "Design an interactive map dashboard using Leaflet.js, satellite layers, and remote sensing overlays.",
        "category": "Web GIS",
        "budget": 500.0,
        "duration_days": 5
    }
    r = requests.post(f"{BASE_URL}/projects", json=project_data, headers=client_headers)
    if r.status_code == 200:
        project_id = r.json()["project_id"]
        print(f"[PASS] Project posted successfully: ID {project_id}")
    else:
        print(f"[FAIL] Project posting failed: {r.status_code} - {r.text}")
        sys.exit(1)

    # AI Match Score Estimate & Recommendations
    r = requests.get(f"{BASE_URL}/recommend/freelancers/{project_id}", headers=client_headers)
    if r.status_code == 200:
        recs = r.json()
        print(f"[PASS] AI Recommendations list successfully retrieved. Matches: {len(recs)}")
        # Check if freelancer we registered is listed
        my_rec = next((x for x in recs if x["freelancer_id"] == freelancer_user_id), None)
        if my_rec:
            print(f"  -> Match Index for our Freelancer: {my_rec['final_score']}% (Match score: {my_rec['match_score']}%)")
        else:
            print("[WARNING] Created freelancer not in recommendations list.")
    else:
        print(f"[FAIL] AI Recommendations failed: {r.status_code}")
        sys.exit(1)

    # Freelancer submits a proposal
    proposal_data = {
        "project_id": project_id,
        "cover_letter": "I will deliver an advanced Web GIS platform utilizing Mapbox and local Geoserver layers.",
        "bid_amount": 500.0,
        "estimated_days": 4
    }
    r = requests.post(f"{BASE_URL}/proposals", json=proposal_data, headers=freelancer_headers)
    if r.status_code == 200:
        proposal_id = r.json()["proposal_id"]
        print(f"[PASS] Proposal submitted by Freelancer: ID {proposal_id}")
    else:
        print(f"[FAIL] Proposal submission failed: {r.status_code} - {r.text}")
        sys.exit(1)

    # Award Contract & Lock Funds in Escrow (Budget is 500)
    contract_data = {
        "project_id": project_id,
        "freelancer_id": freelancer_user_id,
        "amount": 500.0
    }
    r = requests.post(f"{BASE_URL}/contracts", json=contract_data, headers=client_headers)
    if r.status_code == 200:
        contract_id = r.json()["contract_id"]
        print(f"[PASS] Contract created. Funds locked in Escrow. Contract ID: {contract_id}")
    else:
        print(f"[FAIL] Contract creation failed: {r.status_code} - {r.text}")
        sys.exit(1)

    # Verify Client Balance is Deducted (1001 - 500 = 501)
    r = requests.get(f"{BASE_URL}/wallet", headers=client_headers)
    client_post_contract_bal = r.json()["balance"]
    if r.status_code == 200 and client_post_contract_bal == 501.0:
        print(f"[PASS] Client balance correctly updated after Escrow lock: INR{client_post_contract_bal}")
    else:
        print(f"[FAIL] Client balance after contract incorrect: {client_post_contract_bal}")
        sys.exit(1)

    # ==========================================
    # 5. MESSAGING & CHAT SYSTEM
    # ==========================================
    print("\n--- Testing Messaging & Chat Room ---")

    # Send message from client to freelancer
    r = requests.post(
        f"{BASE_URL}/messages", 
        json={"recipient_id": freelancer_user_id, "message": "Hi, I have locked the funds. Let us begin the Web GIS project."},
        headers=client_headers
    )
    if r.status_code == 200:
        print("[PASS] Message sent from Client to Freelancer")
    else:
        print(f"[FAIL] Message sending failed: {r.status_code} - {r.text}")
        sys.exit(1)

    # Send message from freelancer back to client
    r = requests.post(
        f"{BASE_URL}/messages", 
        json={"recipient_id": client_user_id, "message": "Thank you! I will start working on the satellite data layer overlays today."},
        headers=freelancer_headers
    )
    if r.status_code == 200:
        print("[PASS] Message sent from Freelancer to Client")
    else:
        print(f"[FAIL] Message sending failed: {r.status_code}")
        sys.exit(1)

    # Fetch Chat history between client and freelancer (should contain 2 messages)
    r = requests.get(f"{BASE_URL}/messages/{freelancer_user_id}", headers=client_headers)
    if r.status_code == 200:
        history = r.json()
        if len(history) >= 2:
            print(f"[PASS] Message history fetched successfully. Found {len(history)} messages.")
            for msg in history:
                sender_label = "Me" if msg["sender_id"] == client_user_id else "Freelancer"
                print(f"  -> {sender_label}: {msg['message']}")
        else:
            print(f"[FAIL] Expected at least 2 messages in history, found: {len(history)}")
            sys.exit(1)
    else:
        print(f"[FAIL] Fetch chat history failed: {r.status_code}")
        sys.exit(1)

    # Fetch unique conversations list for client
    r = requests.get(f"{BASE_URL}/messages/conversations/me", headers=client_headers)
    if r.status_code == 200:
        convs = r.json()
        if len(convs) >= 1:
            print(f"[PASS] Conversations list fetched. Conversations count: {len(convs)}")
            for c in convs:
                print(f"  -> Chat partner: {c['full_name']} ({c['role']}) | Last Msg: '{c['last_message']}' | Partner Verified: {c['is_verified']}")
        else:
            print(f"[FAIL] Expected at least 1 active conversation, found: {len(convs)}")
            sys.exit(1)
    else:
        print(f"[FAIL] Fetch conversations list failed: {r.status_code}")
        sys.exit(1)

    # ==========================================
    # 6. TRUST, VERIFICATION & REVIEWS
    # ==========================================
    print("\n--- Testing Trust, Verification & Ratings ---")

    # Email Verification
    r = requests.post(f"{BASE_URL}/verify/email", headers=freelancer_headers)
    if r.status_code == 200 and r.json()["is_email_verified"] is True:
        print("[PASS] Freelancer email verified successfully")
    else:
        print(f"[FAIL] Email verification failed: {r.status_code}")
        sys.exit(1)

    # Freelancer Identity Verification
    r = requests.post(f"{BASE_URL}/verify/freelancer", headers=freelancer_headers)
    if r.status_code == 200 and r.json()["is_freelancer_verified"] is True:
        print("[PASS] Freelancer identity & skills verified successfully")
    else:
        print(f"[FAIL] Freelancer verification failed: {r.status_code}")
        sys.exit(1)

    # Fetch Client /me to see profile verification update
    r = requests.get(f"{BASE_URL}/me", headers=freelancer_headers)
    if r.status_code == 200 and r.json()["is_freelancer_verified"] is True and r.json()["is_email_verified"] is True:
        print("[PASS] Verification statuses returned on profile GET /me successfully")
    else:
        print(f"[FAIL] Verification status missing or false on profile: {r.json()}")
        sys.exit(1)

    # Check Leaderboard returns verification badge flag
    r = requests.get(f"{BASE_URL}/leaderboard")
    if r.status_code == 200:
        leaders = r.json()
        my_leader = next((x for x in leaders if x["user_id"] == freelancer_user_id), None)
        if my_leader and my_leader["is_freelancer_verified"] is True:
            print("[PASS] Leaderboard shows freelancer verification state correctly")
        else:
            print(f"[WARNING] Freelancer not in leaderboard or verification flag missing: {my_leader}")
    else:
        print(f"[FAIL] Leaderboard fetch failed: {r.status_code}")
        sys.exit(1)

    # Client reviews freelancer
    review_data = {
        "reviewed_user_id": freelancer_user_id,
        "rating": 5,
        "review_text": "Excellent Web GIS development. Delivered shapefile layers and LiDAR dataset catalogs ahead of schedule!"
    }
    r = requests.post(f"{BASE_URL}/reviews", json=review_data, headers=client_headers)
    if r.status_code == 200:
        print("[PASS] Review submitted successfully from Client to Freelancer")
    else:
        print(f"[FAIL] Review submission failed: {r.status_code}")
        sys.exit(1)

    # Fetch reviews of Freelancer
    r = requests.get(f"{BASE_URL}/reviews/{freelancer_user_id}")
    if r.status_code == 200:
        revs = r.json()
        if len(revs) >= 1:
            print(f"[PASS] Reviews list verified. Review details: rating {revs[0]['rating']} - '{revs[0]['review_text']}'")
        else:
            print(f"[FAIL] Expected at least 1 review, found: {len(revs)}")
            sys.exit(1)
    else:
        print(f"[FAIL] Fetch reviews failed: {r.status_code}")
        sys.exit(1)

    # ==========================================
    # 7. ESCROW RELEASE & FREELANCER PAYOUT
    # ==========================================
    print("\n--- Testing Escrow Release and Freelancer Payout ---")

    # In our local backend implementation:
    # release_escrow takes the escrow_id. But wait, how do we find the escrow ID?
    # In main.py contracts creation, we added the escrow to the session.
    # Let's write a quick SQLite query or check the database to find it, or we can just mock an escrow ID.
    # Wait, the contract creation locked funds, and the escrow record was created. Let's find it!
    # In SQLite, we can select from the escrow table. Since we don't have an endpoint to list escrows,
    # let's look at the contract's code:
    # db.query(Escrow).filter(Escrow.contract_id == contract_id).first()
    # Wait! In release_escrow(escrow_id), let's see how it finds the escrow:
    # "escrow = db.query(Escrow).filter(Escrow.id == escrow_id).first()"
    # Oh! Since we know the contract_id (which is contract_id returned in POST /contracts),
    # let's look up the database directly or write a small python database query in main.py, or
    # wait! Can we run a python shell command to find the escrow ID for this contract?
    # Yes! Let's write a python one-liner to query the sqlite database to retrieve the escrow ID for this contract_id.
    
    import sqlite3
    conn = sqlite3.connect("geowork.db")
    cursor = conn.cursor()
    cursor.execute("SELECT id FROM escrow WHERE contract_id = ?", (contract_id,))
    row = cursor.fetchone()
    if row:
        escrow_id = row[0]
        print(f"[PASS] Retreived Escrow ID: {escrow_id}")
    else:
        print("[FAIL] Escrow record not found in database")
        sys.exit(1)
    conn.close()

    # Release Escrow (marking project completed and paying freelancer)
    # Commission is 10%. Escrow is 500. Freelancer receives 500 * 0.90 = 450.
    r = requests.post(f"{BASE_URL}/escrow/release/{escrow_id}")
    if r.status_code == 200:
        print("[PASS] Escrow released successfully")
    else:
        print(f"[FAIL] Escrow release failed: {r.status_code} - {r.text}")
        sys.exit(1)

    # Check Freelancer Balance (Seed 1000 + 450 payout = 1450)
    r = requests.get(f"{BASE_URL}/wallet", headers=freelancer_headers)
    freelancer_new_balance = r.json()["balance"]
    if r.status_code == 200 and freelancer_new_balance == 1450.0:
        print(f"[PASS] Freelancer payout balance matches expected: INR{freelancer_new_balance}")
    else:
        print(f"[FAIL] Freelancer wallet balance mismatch: {freelancer_new_balance} vs 1450.0")
        sys.exit(1)

    # ==========================================
    # 8. LEGAL POLICY AGREEEMENTS
    # ==========================================
    print("\n--- Testing Legal Policy Documents ---")

    docs = ["terms", "privacy", "refund", "freelancer-agreement"]
    for doc in docs:
        r = requests.get(f"{BASE_URL}/legal/{doc}")
        if r.status_code == 200:
            doc_data = r.json()
            print(f"[PASS] Legal document '{doc}' retrieved successfully. Title: {doc_data['title']}")
        else:
            print(f"[FAIL] Fetching legal document '{doc}' failed: {r.status_code}")
            sys.exit(1)

    print("\n=======================================================")
    print("=== ALL COMPREHENSIVE INTEGRATION TESTS PASSED! ===")
    print("=======================================================")

if __name__ == "__main__":
    run_tests()
