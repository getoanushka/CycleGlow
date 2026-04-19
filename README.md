# 🌸 CycleGlow – Hormonal Cycle-Based Skincare Recommendation System

CycleGlow is a backend-driven recommendation system that provides **personalized skincare routines** based on different phases of the menstrual cycle.  
It uses a **rule-based decision engine** to map hormonal changes to skincare needs.

---

## 🧠 Overview

The menstrual cycle significantly impacts skin behavior — including oil production, sensitivity, hydration levels, and acne occurrence.  
CycleGlow translates these biological patterns into **structured, phase-specific skincare recommendations** using a scalable backend architecture.

---

## ✨ Features

- 🔁 Phase-based skincare recommendations (Menstrual, Follicular, Ovulation, Luteal)
- ⚙️ Rule-based decision engine for consistent and reliable outputs
- 🚀 FastAPI backend with clean API architecture
- 🧩 Modular and scalable backend design
- 📊 Structured data flow for predictable recommendations
- ✅ Comprehensive API testing using pytest

---

## 🛠️ Tech Stack

- **Backend:** FastAPI, Python  
- **Database:** MongoDB  
- **API Testing:** Pytest  
- **Architecture:** REST API  

---

## 📂 Project Structure
CycleGlow/
│── app/
│ ├── main.py
│ ├── routes/
│ ├── models/
│ ├── services/
│ └── utils/
│
│── tests/
│── requirements.txt
│── README.md



---

## ⚙️ How It Works

1. User provides cycle phase or relevant input  
2. System maps input to predefined rules  
3. Backend processes logic using decision trees  
4. API returns a personalized skincare routine  

---

## 🔌 API Endpoints (Example)

| Method | Endpoint           | Description                           |
|--------|------------------|---------------------------------------|
| GET    | /recommendation  | Get skincare routine based on phase   |
| POST   | /user-input      | Submit user data                      |

---

## 🧪 Running Locally

### 1. Clone the repository
```bash
git clone https://github.com/getoanushka/CycleGlow
cd CycleGlow

python -m venv venv

# Windows
venv\Scripts\activate

# Mac/Linux
source venv/bin/activate

pip install -r requirements.txt

uvicorn app.main:app --reload

