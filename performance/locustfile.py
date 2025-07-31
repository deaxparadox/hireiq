# performance/locustfile.py
"""Performance testing with Locust"""

from locust import HttpUser, task, between
import json
import uuid

class CareerAdvisorUser(HttpUser):
    wait_time = between(1, 3)
    
    def on_start(self):
        """Initialize conversation for each user"""
        response = self.client.post("/chat/initialize", json={})
        if response.status_code == 200:
            self.session_id = response.json()["session_id"]
        else:
            self.session_id = str(uuid.uuid4())
    
    @task(3)
    def search_companies(self):
        """Test company search"""
        messages = [
            "Show me fintech companies in London",
            "I want to work at AI startups",
            "Find me renewable energy companies",
            "Show me remote tech companies"
        ]
        
        import random
        message = random.choice(messages)
        
        self.client.post("/chat", json={
            "content": message,
            "session_id": self.session_id
        })
    
    @task(1)
    def get_more_results(self):
        """Test getting more results"""
        self.client.post("/chat", json={
            "content": "show me more",
            "session_id": self.session_id
        })
    
    @task(1)
    def share_profile(self):
        """Test profile sharing"""
        profiles = [
            "I'm a product manager with 5 years experience",
            "I'm a software engineer looking for remote work",
            "I have a background in marketing and sales"
        ]
        
        import random
        profile = random.choice(profiles)
        
        self.client.post("/chat", json={
            "content": profile,
            "session_id": self.session_id
        })
    
    @task(1)
    def health_check(self):
        """Test health endpoint"""
        self.client.get("/health")
