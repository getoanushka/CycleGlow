import requests
import sys
import json
from datetime import datetime, timedelta

class SkincareAPITester:
    def __init__(self, base_url="https://hormoneskin.preview.emergentagent.com"):
        self.base_url = base_url
        self.api_url = f"{base_url}/api"
        self.token = None
        self.user_id = None
        self.tests_run = 0
        self.tests_passed = 0
        self.test_results = []

    def log_test(self, name, success, details=""):
        """Log test result"""
        self.tests_run += 1
        if success:
            self.tests_passed += 1
        
        result = {
            "test": name,
            "success": success,
            "details": details
        }
        self.test_results.append(result)
        
        status = "✅ PASS" if success else "❌ FAIL"
        print(f"{status} - {name}: {details}")

    def run_test(self, name, method, endpoint, expected_status, data=None, headers=None):
        """Run a single API test"""
        url = f"{self.api_url}/{endpoint}"
        test_headers = {'Content-Type': 'application/json'}
        
        if self.token:
            test_headers['Authorization'] = f'Bearer {self.token}'
        
        if headers:
            test_headers.update(headers)

        try:
            if method == 'GET':
                response = requests.get(url, headers=test_headers, timeout=10)
            elif method == 'POST':
                response = requests.post(url, json=data, headers=test_headers, timeout=10)
            elif method == 'PUT':
                response = requests.put(url, json=data, headers=test_headers, timeout=10)

            success = response.status_code == expected_status
            
            if success:
                try:
                    response_data = response.json()
                    details = f"Status: {response.status_code}"
                except:
                    response_data = {}
                    details = f"Status: {response.status_code} (No JSON response)"
            else:
                try:
                    error_data = response.json()
                    details = f"Expected {expected_status}, got {response.status_code}. Error: {error_data.get('detail', 'Unknown error')}"
                except:
                    details = f"Expected {expected_status}, got {response.status_code}. Response: {response.text[:100]}"
                response_data = {}

            self.log_test(name, success, details)
            return success, response_data

        except Exception as e:
            self.log_test(name, False, f"Exception: {str(e)}")
            return False, {}

    def test_health_check(self):
        """Test API health check"""
        return self.run_test("Health Check", "GET", "", 200)

    def test_register(self):
        """Test user registration"""
        test_user_data = {
            "name": "Test User",
            "email": f"test_{datetime.now().strftime('%H%M%S')}@example.com",
            "password": "TestPass123!",
            "skin_type": "combination",
            "cycle_length": 28,
            "last_period_date": (datetime.now() - timedelta(days=10)).isoformat(),
            "allergies": ["fragrance", "alcohol"]
        }
        
        success, response = self.run_test("User Registration", "POST", "auth/register", 200, test_user_data)
        
        if success and 'token' in response:
            self.token = response['token']
            self.user_id = response['user']['id']
            return True
        return False

    def test_login(self):
        """Test user login with existing credentials"""
        # First register a user for login test
        test_email = f"login_test_{datetime.now().strftime('%H%M%S')}@example.com"
        register_data = {
            "name": "Login Test User",
            "email": test_email,
            "password": "LoginTest123!",
            "skin_type": "oily",
            "cycle_length": 30,
            "last_period_date": (datetime.now() - timedelta(days=5)).isoformat(),
            "allergies": []
        }
        
        # Register user first
        reg_success, reg_response = self.run_test("Pre-Login Registration", "POST", "auth/register", 200, register_data)
        
        if not reg_success:
            return False
        
        # Now test login
        login_data = {
            "email": test_email,
            "password": "LoginTest123!"
        }
        
        success, response = self.run_test("User Login", "POST", "auth/login", 200, login_data)
        
        if success and 'token' in response:
            # Keep the original token for other tests
            return True
        return False

    def test_invalid_login(self):
        """Test login with invalid credentials"""
        invalid_data = {
            "email": "nonexistent@example.com",
            "password": "wrongpassword"
        }
        
        return self.run_test("Invalid Login", "POST", "auth/login", 401, invalid_data)[0]

    def test_get_profile(self):
        """Test getting user profile"""
        if not self.token:
            self.log_test("Get Profile", False, "No auth token available")
            return False
        
        return self.run_test("Get Profile", "GET", "profile", 200)[0]

    def test_update_profile(self):
        """Test updating user profile"""
        if not self.token:
            self.log_test("Update Profile", False, "No auth token available")
            return False
        
        update_data = {
            "name": "Updated Test User",
            "skin_type": "sensitive",
            "cycle_length": 32
        }
        
        return self.run_test("Update Profile", "PUT", "profile", 200, update_data)[0]

    def test_get_current_phase(self):
        """Test getting current cycle phase"""
        if not self.token:
            self.log_test("Get Current Phase", False, "No auth token available")
            return False
        
        success, response = self.run_test("Get Current Phase", "GET", "cycle/current-phase", 200)
        
        if success:
            required_fields = ['day_in_cycle', 'phase', 'phase_description', 'days_until_next_period', 'routine']
            missing_fields = [field for field in required_fields if field not in response]
            
            if missing_fields:
                self.log_test("Current Phase Data Validation", False, f"Missing fields: {missing_fields}")
                return False
            else:
                self.log_test("Current Phase Data Validation", True, "All required fields present")
        
        return success

    def test_log_symptoms(self):
        """Test logging daily symptoms"""
        if not self.token:
            self.log_test("Log Symptoms", False, "No auth token available")
            return False
        
        symptom_data = {
            "symptoms": {
                "acne": 3,
                "oiliness": 2,
                "dryness": 1,
                "sensitivity": 2,
                "mood": "happy",
                "cramps": 0,
                "notes": "Skin feeling good today"
            }
        }
        
        return self.run_test("Log Symptoms", "POST", "cycle/log", 200, symptom_data)[0]

    def test_get_cycle_history(self):
        """Test getting cycle history"""
        if not self.token:
            self.log_test("Get Cycle History", False, "No auth token available")
            return False
        
        return self.run_test("Get Cycle History", "GET", "cycle/history?limit=10", 200)[0]

    def test_ai_recommendations(self):
        """Test AI personalized recommendations"""
        if not self.token:
            self.log_test("AI Recommendations", False, "No auth token available")
            return False
        
        request_data = {
            "user_symptoms": {
                "acne": 2,
                "oiliness": 3,
                "dryness": 1,
                "sensitivity": 2,
                "mood": "calm"
            }
        }
        
        success, response = self.run_test("AI Recommendations", "POST", "recommendations/ai-personalized", 200, request_data)
        
        if success:
            required_fields = ['base_routine', 'phase', 'day_in_cycle', 'ai_personalized_advice']
            missing_fields = [field for field in required_fields if field not in response]
            
            if missing_fields:
                self.log_test("AI Response Validation", False, f"Missing fields: {missing_fields}")
                return False
            else:
                self.log_test("AI Response Validation", True, "All required fields present")
        
        return success

    def test_unauthorized_access(self):
        """Test accessing protected routes without token"""
        # Temporarily remove token
        original_token = self.token
        self.token = None
        
        success = self.run_test("Unauthorized Profile Access", "GET", "profile", 401)[0]
        
        # Restore token
        self.token = original_token
        return success

    def run_all_tests(self):
        """Run all API tests"""
        print("🧪 Starting Skincare API Tests...")
        print("=" * 50)
        
        # Health check
        self.test_health_check()
        
        # Authentication tests
        if self.test_register():
            self.test_get_profile()
            self.test_update_profile()
            self.test_get_current_phase()
            self.test_log_symptoms()
            self.test_get_cycle_history()
            self.test_ai_recommendations()
        
        # Test login separately
        self.test_login()
        self.test_invalid_login()
        self.test_unauthorized_access()
        
        # Print summary
        print("\n" + "=" * 50)
        print(f"📊 Test Summary: {self.tests_passed}/{self.tests_run} tests passed")
        
        if self.tests_passed == self.tests_run:
            print("🎉 All tests passed!")
            return 0
        else:
            print("❌ Some tests failed!")
            print("\nFailed tests:")
            for result in self.test_results:
                if not result['success']:
                    print(f"  - {result['test']}: {result['details']}")
            return 1

def main():
    tester = SkincareAPITester()
    return tester.run_all_tests()

if __name__ == "__main__":
    sys.exit(main())