from fastapi import FastAPI, APIRouter, HTTPException, Depends, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from fastapi.staticfiles import StaticFiles
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import logging
from pathlib import Path
from pydantic import BaseModel, Field, ConfigDict, EmailStr
from typing import List, Optional, Dict
import uuid
from datetime import datetime, timezone, timedelta
import bcrypt
import jwt
try:
    from emergentintegrations.llm.chat import LlmChat, UserMessage
except Exception:
    # Fallback dummy implementations when emergentintegrations isn't available.
    LlmChat = None
    class UserMessage:
        def __init__(self, text: str):
            self.text = text

    class _DummyLlmChat:
        def __init__(self, *args, **kwargs):
            pass
        def with_model(self, *args, **kwargs):
            return self
        async def send_message(self, user_message: UserMessage):
            return "AI integration not available in this environment."

    LlmChat = _DummyLlmChat
import asyncio

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

# MongoDB connection
mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

# JWT Settings
JWT_SECRET = os.environ.get('JWT_SECRET', 'your_super_secret_jwt_key_change_in_production')
JWT_ALGORITHM = 'HS256'
JWT_EXPIRATION_DAYS = 30

# Create the main app without a prefix
app = FastAPI()

# Serve frontend static files (JS/CSS) from /static and serve pages via routes
frontend_build_dir = ROOT_DIR.parent / 'frontend' / 'build'
if frontend_build_dir.exists():
    static_dir = frontend_build_dir / 'static'
    if static_dir.exists():
        app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")

    # serve index at root via route (below)

# Create a router with the /api prefix
api_router = APIRouter(prefix="/api")

# Security
security = HTTPBearer(auto_error=False)

# ==================== MODELS ====================

class UserRegister(BaseModel):
    name: str
    email: EmailStr
    password: str
    skin_type: str  # oily, dry, combination, sensitive
    cycle_length: int = 28
    last_period_date: str  # ISO date format
    allergies: Optional[List[str]] = []

class UserLogin(BaseModel):
    email: EmailStr
    password: str

class UserProfile(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str
    name: str
    email: EmailStr
    skin_type: str
    cycle_length: int
    last_period_date: str
    allergies: List[str]

class UserUpdate(BaseModel):
    name: Optional[str] = None
    skin_type: Optional[str] = None
    cycle_length: Optional[int] = None
    last_period_date: Optional[str] = None
    allergies: Optional[List[str]] = None

class SymptomLog(BaseModel):
    acne: int  # 0-5 scale
    oiliness: int  # 0-5 scale
    dryness: int  # 0-5 scale
    sensitivity: int  # 0-5 scale
    mood: str  # happy, tired, anxious, calm
    cramps: int  # 0-5 scale
    notes: Optional[str] = None

class CycleLogCreate(BaseModel):
    symptoms: SymptomLog

class CycleLogResponse(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str
    user_id: str
    date: str
    day_in_cycle: int
    phase: str
    symptoms: Dict

class CurrentPhaseResponse(BaseModel):
    day_in_cycle: int
    phase: str
    phase_description: str
    days_until_next_period: int
    routine: Dict

class RecommendationRequest(BaseModel):
    user_symptoms: Optional[Dict] = None

# ==================== HELPER FUNCTIONS ====================

def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')

def verify_password(password: str, hashed: str) -> bool:
    return bcrypt.checkpw(password.encode('utf-8'), hashed.encode('utf-8'))

def create_token(user_id: str) -> str:
    payload = {
        'user_id': user_id,
        'exp': datetime.now(timezone.utc) + timedelta(days=JWT_EXPIRATION_DAYS)
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)

async def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security)) -> str:
    # When HTTPBearer is created with auto_error=False, missing credentials will
    # pass None into this dependency. Return 401 for missing or invalid tokens.
    if credentials is None:
        raise HTTPException(status_code=401, detail="Missing authorization credentials")

    try:
        token = credentials.credentials
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        user_id = payload.get('user_id')
        if not user_id:
            raise HTTPException(status_code=401, detail="Invalid token")
        return user_id
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token has expired")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Invalid token")

def calculate_cycle_phase(day_in_cycle: int) -> tuple:
    if 1 <= day_in_cycle <= 5:
        return "Menstrual", "Skin tends to be dry and sensitive. Focus on hydration and soothing."
    elif 6 <= day_in_cycle <= 12:
        return "Follicular", "Skin is brighter and more stable. Great time for exfoliation and active ingredients."
    elif 13 <= day_in_cycle <= 15:
        return "Ovulation", "Oil production increases. Use clay masks and oil-control products."
    else:
        return "Luteal", "Breakouts are likely. Focus on acne prevention and anti-inflammatory ingredients."

def get_base_routine(phase: str, skin_type: str) -> Dict:
    routines = {
        "Menstrual": {
            "oily": {
                "morning": ["Gentle gel cleanser", "Hyaluronic acid serum", "Lightweight moisturizer", "SPF 50"],
                "night": ["Oil-free cleanser", "Ceramide serum", "Hydrating night cream"]
            },
            "dry": {
                "morning": ["Cream cleanser", "Hyaluronic acid serum", "Rich moisturizer", "SPF 50"],
                "night": ["Gentle milk cleanser", "Ceramide serum", "Nourishing night cream"]
            },
            "combination": {
                "morning": ["Gentle foaming cleanser", "Hyaluronic acid serum", "Balanced moisturizer", "SPF 50"],
                "night": ["Balanced cleanser", "Ceramide serum", "Hydrating gel cream"]
            },
            "sensitive": {
                "morning": ["Ultra-gentle cleanser", "Soothing serum", "Barrier repair moisturizer", "Mineral SPF 50"],
                "night": ["Micellar water", "Calming serum", "Repair night cream"]
            }
        },
        "Follicular": {
            "oily": {
                "morning": ["Salicylic acid cleanser", "Niacinamide serum", "Oil-free moisturizer", "SPF 50"],
                "night": ["Gentle exfoliating cleanser", "AHA/BHA toner", "Light gel moisturizer"]
            },
            "dry": {
                "morning": ["Gentle cleanser", "Vitamin C serum", "Hydrating moisturizer", "SPF 50"],
                "night": ["Cream cleanser", "Gentle lactic acid toner", "Rich night cream"]
            },
            "combination": {
                "morning": ["Balanced cleanser", "Niacinamide serum", "Lightweight moisturizer", "SPF 50"],
                "night": ["Gentle exfoliating cleanser", "Multi-acid toner", "Balanced moisturizer"]
            },
            "sensitive": {
                "morning": ["Gentle cleanser", "Soothing serum", "Lightweight moisturizer", "Mineral SPF 50"],
                "night": ["Micellar water", "PHA toner", "Calming night cream"]
            }
        },
        "Ovulation": {
            "oily": {
                "morning": ["Salicylic acid cleanser", "Niacinamide serum", "Mattifying moisturizer", "SPF 50"],
                "night": ["Deep cleansing oil", "Clay mask (2x/week)", "Oil-free gel moisturizer"]
            },
            "dry": {
                "morning": ["Gentle cleanser", "Balancing serum", "Hydrating moisturizer", "SPF 50"],
                "night": ["Cleansing balm", "Hydrating toner", "Rich night cream"]
            },
            "combination": {
                "morning": ["Foaming cleanser", "Niacinamide serum", "Mattifying moisturizer", "SPF 50"],
                "night": ["Double cleanse", "Clay mask (1x/week)", "Balanced moisturizer"]
            },
            "sensitive": {
                "morning": ["Gentle cleanser", "Soothing serum", "Barrier moisturizer", "Mineral SPF 50"],
                "night": ["Micellar water", "Calming toner", "Repair cream"]
            }
        },
        "Luteal": {
            "oily": {
                "morning": ["Benzoyl peroxide cleanser", "Niacinamide serum", "Oil-free moisturizer", "SPF 50"],
                "night": ["Salicylic acid cleanser", "Spot treatment", "Sulfur mask (2x/week)", "Gel moisturizer"]
            },
            "dry": {
                "morning": ["Gentle cleanser", "Anti-inflammatory serum", "Hydrating moisturizer", "SPF 50"],
                "night": ["Cream cleanser", "Gentle spot treatment", "Rich moisturizer"]
            },
            "combination": {
                "morning": ["Balanced cleanser", "Niacinamide serum", "Lightweight moisturizer", "SPF 50"],
                "night": ["Salicylic acid cleanser", "Spot treatment", "Balanced moisturizer"]
            },
            "sensitive": {
                "morning": ["Ultra-gentle cleanser", "Anti-inflammatory serum", "Barrier moisturizer", "Mineral SPF 50"],
                "night": ["Micellar water", "Calming spot treatment", "Repair cream"]
            }
        }
    }
    
    return routines.get(phase, {}).get(skin_type, routines[phase]["combination"])

# ==================== AUTH ENDPOINTS ====================

@api_router.post("/auth/register")
async def register(user_data: UserRegister):
    # Check if user exists
    existing_user = await db.users.find_one({"email": user_data.email})
    if existing_user:
        raise HTTPException(status_code=400, detail="Email already registered")
    
    # Create user
    user_id = str(uuid.uuid4())
    user_dict = {
        "id": user_id,
        "name": user_data.name,
        "email": user_data.email,
        "password": hash_password(user_data.password),
        "skin_type": user_data.skin_type,
        "cycle_length": user_data.cycle_length,
        "last_period_date": user_data.last_period_date,
        "allergies": user_data.allergies,
        "created_at": datetime.now(timezone.utc).isoformat()
    }
    
    await db.users.insert_one(user_dict)
    
    # Generate token
    token = create_token(user_id)
    
    return {
        "token": token,
        "user": {
            "id": user_id,
            "name": user_data.name,
            "email": user_data.email,
            "skin_type": user_data.skin_type
        }
    }

@api_router.post("/auth/login")
async def login(credentials: UserLogin):
    # Find user
    user = await db.users.find_one({"email": credentials.email})
    if not user or not verify_password(credentials.password, user["password"]):
        raise HTTPException(status_code=401, detail="Invalid email or password")
    
    # Generate token
    token = create_token(user["id"])
    
    return {
        "token": token,
        "user": {
            "id": user["id"],
            "name": user["name"],
            "email": user["email"],
            "skin_type": user["skin_type"]
        }
    }

# ==================== PROFILE ENDPOINTS ====================

@api_router.get("/profile", response_model=UserProfile)
async def get_profile(user_id: str = Depends(get_current_user)):
    user = await db.users.find_one({"id": user_id}, {"_id": 0, "password": 0})
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return user

@api_router.put("/profile")
async def update_profile(updates: UserUpdate, user_id: str = Depends(get_current_user)):
    update_dict = {k: v for k, v in updates.model_dump().items() if v is not None}
    if not update_dict:
        raise HTTPException(status_code=400, detail="No updates provided")
    
    await db.users.update_one({"id": user_id}, {"$set": update_dict})
    user = await db.users.find_one({"id": user_id}, {"_id": 0, "password": 0})
    return user

# ==================== CYCLE ENDPOINTS ====================

@api_router.get("/cycle/current-phase")
async def get_current_phase(user_id: str = Depends(get_current_user)):
    user = await db.users.find_one({"id": user_id})
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    
    # Calculate day in cycle
    last_period = datetime.fromisoformat(user["last_period_date"])
    today = datetime.now(timezone.utc).date()
    days_since_period = (today - last_period.date()).days
    day_in_cycle = (days_since_period % user["cycle_length"]) + 1
    
    # Calculate phase
    phase, phase_description = calculate_cycle_phase(day_in_cycle)
    
    # Calculate days until next period
    days_until_next = user["cycle_length"] - day_in_cycle + 1
    
    # Get routine
    routine = get_base_routine(phase, user["skin_type"])
    
    return {
        "day_in_cycle": day_in_cycle,
        "phase": phase,
        "phase_description": phase_description,
        "days_until_next_period": days_until_next,
        "routine": routine
    }

@api_router.post("/cycle/log")
async def log_cycle_data(log_data: CycleLogCreate, user_id: str = Depends(get_current_user)):
    user = await db.users.find_one({"id": user_id})
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    
    # Calculate day in cycle
    last_period = datetime.fromisoformat(user["last_period_date"])
    today = datetime.now(timezone.utc)
    days_since_period = (today.date() - last_period.date()).days
    day_in_cycle = (days_since_period % user["cycle_length"]) + 1
    
    phase, _ = calculate_cycle_phase(day_in_cycle)
    
    # Create log
    log_id = str(uuid.uuid4())
    log_dict = {
        "id": log_id,
        "user_id": user_id,
        "date": today.isoformat(),
        "day_in_cycle": day_in_cycle,
        "phase": phase,
        "symptoms": log_data.symptoms.model_dump(),
        "created_at": today.isoformat()
    }
    
    await db.cycle_logs.insert_one(log_dict)
    
    return {"message": "Symptoms logged successfully", "log_id": log_id}

@api_router.get("/cycle/history")
async def get_cycle_history(limit: int = 30, user_id: str = Depends(get_current_user)):
    logs = await db.cycle_logs.find(
        {"user_id": user_id},
        {"_id": 0}
    ).sort("date", -1).limit(limit).to_list(limit)
    
    return logs

# ==================== AI RECOMMENDATIONS ====================

@api_router.post("/recommendations/ai-personalized")
async def get_ai_personalized_recommendations(
    request: RecommendationRequest,
    user_id: str = Depends(get_current_user)
):
    user = await db.users.find_one({"id": user_id})
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    
    # Get current phase info
    last_period = datetime.fromisoformat(user["last_period_date"])
    today = datetime.now(timezone.utc).date()
    days_since_period = (today - last_period.date()).days
    day_in_cycle = (days_since_period % user["cycle_length"]) + 1
    phase, phase_desc = calculate_cycle_phase(day_in_cycle)
    
    # Get base routine
    base_routine = get_base_routine(phase, user["skin_type"])
    
    # Get recent symptoms if provided
    symptoms_info = ""
    if request.user_symptoms:
        symptoms_info = f"\nCurrent symptoms: Acne level: {request.user_symptoms.get('acne', 'N/A')}, Oiliness: {request.user_symptoms.get('oiliness', 'N/A')}, Dryness: {request.user_symptoms.get('dryness', 'N/A')}, Sensitivity: {request.user_symptoms.get('sensitivity', 'N/A')}, Mood: {request.user_symptoms.get('mood', 'N/A')}"
    
    # Call AI for personalized recommendations
    try:
        chat = LlmChat(
            api_key=os.environ.get('EMERGENT_LLM_KEY'),
            session_id=f"skincare_{user_id}_{datetime.now().timestamp()}",
            system_message="You are an expert skincare advisor who specializes in hormonal cycle-based skincare. Provide personalized, practical advice based on menstrual cycle phases and skin concerns. Keep responses concise and actionable."
        ).with_model("openai", "gpt-4o-mini")
        
        user_message = UserMessage(
            text=f"""User Profile:
- Skin Type: {user['skin_type']}
- Current Cycle Day: {day_in_cycle}
- Current Phase: {phase}
- Phase Description: {phase_desc}
- Allergies: {', '.join(user.get('allergies', [])) or 'None'}{symptoms_info}

Base Routine:
Morning: {', '.join(base_routine['morning'])}
Night: {', '.join(base_routine['night'])}

Please provide:
1. Any modifications to the base routine based on current symptoms
2. One specific ingredient recommendation for this phase
3. One lifestyle tip (diet/sleep/stress) for better skin during this phase
4. A brief prediction of what to expect in the next 2-3 days

Keep it under 150 words, practical and encouraging."""
        )
        
        ai_response = await chat.send_message(user_message)
        
        return {
            "base_routine": base_routine,
            "phase": phase,
            "day_in_cycle": day_in_cycle,
            "ai_personalized_advice": ai_response,
            "phase_description": phase_desc
        }
    except Exception as e:
        logging.error(f"AI recommendation error: {str(e)}")
        # Fallback to base routine
        return {
            "base_routine": base_routine,
            "phase": phase,
            "day_in_cycle": day_in_cycle,
            "ai_personalized_advice": "Based on your current phase, follow the base routine provided. Stay hydrated and get adequate sleep for better skin health.",
            "phase_description": phase_desc
        }

# ==================== HEALTH CHECK ====================

@api_router.get("/")
async def root():
    return {"message": "Hormonal Cycle Skincare API is running"}

# Include the router in the main app
app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get('CORS_ORIGINS', '*').split(','),
    allow_methods=["*"],
    allow_headers=["*"],
)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

from fastapi.responses import FileResponse

@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()


# Serve dashboard HTML explicitly so /dashboard works even with StaticFiles mount
@app.get("/dashboard")
async def dashboard():
    dashboard_path = ROOT_DIR.parent / 'frontend' / 'build' / 'dashboard.html'
    if dashboard_path.exists():
        return FileResponse(str(dashboard_path))
    raise HTTPException(status_code=404, detail="Dashboard not found")


# Serve the index.html at root
@app.get("/")
async def index():
    index_path = ROOT_DIR.parent / 'frontend' / 'build' / 'index.html'
    if index_path.exists():
        return FileResponse(str(index_path))
    return {"message": "API running"}