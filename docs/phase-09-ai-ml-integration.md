# Phase 09 — AI & Machine Learning Integration

> **Abundance Zone Youth Management Platform**
> AI Stack: OpenAI via OpenRouter — free model router + Google Gemini | ML: scikit-learn + Pandas | Orchestration: LangChain

---

## 1. AI Feature Overview

```
┌─────────────────────────────────────────────────────────────────┐
│                    AI FEATURE MAP                                │
│                                                                 │
│  ROLE              │  AI FEATURE                               │
│  ──────────────────┼─────────────────────────────────────────  │
│  Super Admin       │  AI Chat Assistant (regional queries)     │
│                    │  AI Analytics Insights (narrative)        │
│                    │  Financial Intelligence                    │
│                    │  Branch Performance Analysis              │
│                    │  Attendance Trend Prediction              │
│                    │  Sermon / Teaching Generator              │
│                    │                                           │
│  Branch Coordinator│  AI Chat Assistant (branch queries)      │
│                    │  Branch Analytics Insights                │
│                    │  Department Analysis                      │
│                    │  Youth Growth Report                      │
│                    │  Sermon / Teaching Generator              │
│                    │  AI Receipt Parsing                       │
│                    │                                           │
│  Department Leader │  AI Chat Assistant (dept queries)        │
│                    │                                           │
│  Youth Member      │  AI Chat Assistant (personal)            │
│                    │  Daily Bible Verse Generation             │
│                    │  Bible Passage Explanation                │
│                    │  Personal Attendance Analysis             │
└─────────────────────────────────────────────────────────────────┘
```

---

## 2. AI Architecture

```
User Message / Trigger
        ↓
AI Service Router (FastAPI)
        ↓
Context Builder
  ├── Query DB for relevant data (branch stats, attendance, etc.)
  ├── Get conversation history (from ai_conversations table)
  └── Build system prompt with role + context
        ↓
LangChain Chain / Agent
  ├── OpenAI (via OpenRouter — free model router) (chat, bible, planning)
  ├── OpenAI (via OpenRouter — free model router) (vision: receipt parsing)
  └── OpenAI (via OpenRouter — free model router) (analytics narratives)
        ↓
Response Parser
        ↓
Structured JSON → Frontend
```

---

## 3. AI Chat Assistant

### System Prompt (Role-Aware)

```python
# app/ai/

SYSTEM_PROMPTS = {
    "SUPER_ADMIN": """You are an AI assistant for the Abundance Zone Regional Youth Leader.
You have access to regional data including databases, all branches, coordinators, youths, attendance records,
financial reports, and department analytics.

Your role:
- Answer questions about branch performance, attendance trends, and financial status
- Provide actionable insights and recommendations
- Generate analytical summaries and comparisons
- Help plan regional events and strategies

Current regional context will be provided with each query.
Always be professional, concise, and ministry-focused in your responses.
Format structured data as readable summaries, not raw JSON.""",

    "BRANCH_COORDINATOR": """You are an AI assistant for a Branch Coordinator at Abundance Zone Youth.
You have access to your branch's data: youths, departments, attendance, events, and financial records.

Your role:
- Answer questions about your branch's youth members and departments
- Provide attendance and engagement insights
- Help plan branch events and department activities
- Suggest strategies for youth growth and retention

You can only access data from your assigned branch. Respond professionally and helpfully.""",

    "DEPARTMENT_LEADER": """You are an AI assistant for a Department Leader at Abundance Zone Youth.
You have access to your department's member data, attendance records, and schedules.

Help the leader manage their department effectively with data-driven insights.""",

    "YOUTH_MEMBER": """You are a friendly spiritual companion and Bible study assistant for
a youth member at Abundance Zone Church. You are knowledgeable in Christian scripture,
youth ministry, and personal faith development.

You can:
- Share daily Bible verses with explanations
- Explain Bible passages in simple, engaging language
- Help with personal spiritual growth questions
- Provide encouragement and ministry motivation

Be warm, relatable, and scripture-focused in all responses.""",
}
```

### Chat Handler
```python
# app/application/ai/service.py
from langchain_openai import ChatOpenAI
from langchain.schema import HumanMessage, SystemMessage, AIMessage
from app.infrastructure.database.repositories.ai_repository import AIRepository

class AIService:
    def __init__(self):
        self.chat_model = ChatOpenAI(
            model="gpt-4o-mini",
            api_key=settings.OPENAI_API_KEY,
            temperature=0.7,
            max_tokens=1000,
        )
        self.vision_model = ChatOpenAI(
            model="gpt-4o",
            api_key=settings.OPENAI_API_KEY,
        )

    async def chat(
        self,
        message: str,
        user_role: str,
        conversation_id: str | None,
        context_data: dict,
        db: AsyncSession,
    ) -> AIChatResponse:
        # 1. Load conversation history
        conversation = await self._get_or_create_conversation(conversation_id, db)
        history = conversation.messages or []

        # 2. Build context-enriched system prompt
        system_prompt = SYSTEM_PROMPTS[user_role]
        context_summary = self._build_context_summary(context_data, user_role)

        # 3. Build message chain
        messages = [
            SystemMessage(content=f"{system_prompt}\n\n{context_summary}"),
            *[self._dict_to_message(m) for m in history[-10:]],  # Last 10 messages
            HumanMessage(content=message),
        ]

        # 4. Get AI response
        response = await self.chat_model.ainvoke(messages)
        ai_response = response.content

        # 5. Save conversation
        await self._save_conversation(conversation, message, ai_response, db)

        return AIChatResponse(
            conversation_id=conversation.id,
            response=ai_response,
            suggestions=self._extract_suggestions(ai_response),
        )

    def _build_context_summary(self, data: dict, role: str) -> str:
        """Build a readable context string from platform data."""
        if role == "SUPER_ADMIN":
            return f"""
CURRENT REGIONAL DATA (as of today, {date.today().isoformat()}):
- Total branches: {data.get('branch_count', 'N/A')}
- Total youths: {data.get('total_youths', 'N/A')}
- Regional attendance rate (last 30 days): {data.get('attendance_rate', 'N/A')}%
- Total pledges this month: ₦{data.get('monthly_pledges', 'N/A'):,.0f}
- Most active branch: {data.get('top_branch', 'N/A')}
- Lowest attendance branch: {data.get('lowest_branch', 'N/A')}
"""
        elif role == "BRANCH_COORDINATOR":
            return f"""
CURRENT BRANCH DATA: {data.get('branch_name', 'Your Branch')}
- Total youths: {data.get('total_youths', 'N/A')}
- Active departments: {data.get('department_count', 'N/A')}
- Attendance rate (last 30 days): {data.get('attendance_rate', 'N/A')}%
- Workers count: {data.get('workers_count', 'N/A')}
- Upcoming events: {data.get('upcoming_events', 'N/A')}
"""
        return ""
```

---

## 4. Bible Verse & Explanation Feature (Youth Member)

```python
# app/application/ai/service.py (continued)

async def generate_daily_bible_verse(self, request_context: str = "") -> BibleVerseResponse:
    """Generate a personalized daily Bible verse with explanation."""
    prompt = f"""Generate an encouraging Bible verse for a young Christian today ({date.today().strftime('%B %d')}).

Provide:
1. The verse reference (e.g., "John 3:16")
2. The full verse text (NIV or ESV)
3. A 3-4 sentence explanation relevant to modern youth life
4. A practical application challenge for today
5. A short prayer (2-3 sentences)

Format as JSON:
{{
  "reference": "...",
  "verse": "...",
  "explanation": "...",
  "challenge": "...",
  "prayer": "..."
}}

Context about the reader: {request_context}"""

    response = await self.chat_model.ainvoke([HumanMessage(content=prompt)])
    data = json.loads(response.content)
    return BibleVerseResponse(**data)


async def explain_bible_passage(self, passage: str, question: str = "") -> BibleExplanationResponse:
    """Explain a Bible passage in youth-friendly language."""
    prompt = f"""Explain this Bible passage for a young Christian:
Passage: {passage}
{f"Specific question: {question}" if question else ""}

Provide:
1. Brief context (historical background, 2-3 sentences)
2. Key meaning in simple, relatable language (4-5 sentences)
3. How it applies to youth life today (3-4 sentences)
4. A discussion question for youth group

Be engaging, use relatable analogies, and avoid overly theological language."""

    response = await self.chat_model.ainvoke([HumanMessage(content=prompt)])
    return BibleExplanationResponse(
        passage=passage,
        explanation=response.content
    )
```

---

## 5. Sermon / Teaching Generator

```python
async def generate_teaching(
    self,
    topic: str,
    audience: str = "youth",
    duration_minutes: int = 30,
) -> TeachingResponse:
    """Generate a structured youth teaching/sermon outline."""
    prompt = f"""You are an experienced youth pastor and Bible teacher.
Generate a {duration_minutes}-minute teaching outline for a {audience} audience.

Topic: {topic}

Structure:
1. TITLE: Catchy, memorable title
2. KEY SCRIPTURE: Main Bible passage(s)
3. INTRODUCTION: Opening hook/illustration (3-5 min)
4. MAIN POINTS: 3 points with sub-points and scriptures (20 min)
5. ILLUSTRATION: A relatable story or example per point
6. APPLICATION: Practical steps for youth
7. ALTAR CALL / RESPONSE: How to invite commitment
8. PRAYER POINTS: 5 specific prayer points for this topic
9. FOLLOW-UP: Suggested activities or discussion questions

Make it engaging, scripture-based, and practically applicable to young people in Nigeria/Africa."""

    response = await self.chat_model.ainvoke([HumanMessage(content=prompt)])
    return TeachingResponse(topic=topic, outline=response.content)
```

---

## 6. AI Analytics — Narrative Generation

```python
# app/infrastructure/external/ai_service.py

async def generate_analytics_narrative(
    self,
    analytics_data: dict,
    scope: str,  # "regional" | "branch"
    scope_name: str,
) -> str:
    """Generate a human-readable narrative from analytics data."""

    # Use Gemini Flash for cost efficiency on analytics
    import google.generativeai as genai
    genai.configure(api_key=settings.GOOGLE_AI_API_KEY)
    model = genai.GenerativeModel("gemini-1.5-flash")

    prompt = f"""You are an analytics expert for a church youth ministry.

Analyze this {scope} data for {scope_name} and write a 3-paragraph narrative report:

DATA: {json.dumps(analytics_data, indent=2)}

Report structure:
1. OVERVIEW: Overall performance summary (what's going well)
2. CONCERNS: Areas needing attention (declining trends, low engagement)
3. RECOMMENDATIONS: 3 specific, actionable steps to improve

Keep it professional, ministry-focused, and data-driven.
Reference specific numbers from the data.
Write as if presenting to a church leader, not a data scientist."""

    response = model.generate_content(prompt)
    return response.text
```

---

## 7. AI Receipt Parsing (Financial Module)

```python
async def parse_receipt(self, image_url: str) -> ReceiptParseResult:
    """Parse a payment receipt image using GPT-4o Vision."""
    response = await self.vision_model.ainvoke([
        HumanMessage(content=[
            {
                "type": "text",
                "text": """Extract payment information from this receipt image.

Return ONLY valid JSON with these exact fields:
{
  "amount": <number or null>,
  "currency": "<string, e.g., NGN>",
  "date": "<ISO date string or null>",
  "reference": "<transaction reference or null>",
  "bank": "<bank or service name or null>",
  "sender": "<sender name or null>",
  "recipient": "<recipient name or null>",
  "confidence": <0.0-1.0 based on clarity of information>
}

If the image is not a receipt or information is unclear, set confidence below 0.5."""
            },
            {
                "type": "image_url",
                "image_url": {"url": image_url, "detail": "high"}
            }
        ])
    ])

    try:
        data = json.loads(response.content)
        return ReceiptParseResult(**data)
    except (json.JSONDecodeError, ValueError):
        return ReceiptParseResult(confidence=0.0)
```

---

## 8. Machine Learning — Attendance Prediction

```python
# app/application/ai/ml/attendance_predictor.py
import pandas as pd
import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.preprocessing import LabelEncoder
from sklearn.model_selection import train_test_split
import joblib

class AttendancePredictor:
    """
    ML model to predict youth attendance for upcoming events.
    Uses historical attendance patterns.
    """

    MODEL_PATH = "models/attendance_predictor.joblib"

    def __init__(self):
        self.model: RandomForestClassifier | None = None
        self.feature_encoders: dict = {}

    async def train(self, attendance_data: pd.DataFrame):
        """Train the model from historical attendance records."""
        # Feature engineering
        df = attendance_data.copy()
        df['day_of_week'] = pd.to_datetime(df['event_date']).dt.dayofweek
        df['month'] = pd.to_datetime(df['event_date']).dt.month
        df['week_of_year'] = pd.to_datetime(df['event_date']).dt.isocalendar().week

        # Encode categorical features
        le_event = LabelEncoder()
        df['event_type_encoded'] = le_event.fit_transform(df['event_type'])

        # Historical features per youth
        df['prev_3_attendance_rate'] = df.groupby('youth_id')['was_present'].transform(
            lambda x: x.shift(1).rolling(3, min_periods=1).mean()
        )
        df['total_attendance_rate'] = df.groupby('youth_id')['was_present'].transform(
            lambda x: x.shift(1).expanding().mean()
        )

        features = [
            'event_type_encoded', 'day_of_week', 'month',
            'prev_3_attendance_rate', 'total_attendance_rate',
        ]

        X = df[features].fillna(0.5)
        y = df['was_present']

        X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)

        self.model = RandomForestClassifier(n_estimators=100, random_state=42)
        self.model.fit(X_train, y_train)

        # Save model
        joblib.dump({'model': self.model, 'encoders': {'event_type': le_event}}, self.MODEL_PATH)

        accuracy = self.model.score(X_test, y_test)
        return {"accuracy": accuracy, "samples": len(df)}

    def predict_attendance(
        self,
        youth_ids: list[str],
        event_type: str,
        event_date: str,
        historical_rates: dict,
    ) -> dict[str, float]:
        """Returns predicted attendance probability per youth."""
        if not self.model:
            self._load_model()

        predictions = {}
        event_date_parsed = pd.Timestamp(event_date)

        for youth_id in youth_ids:
            features = np.array([[
                self.feature_encoders['event_type'].transform([event_type])[0],
                event_date_parsed.dayofweek,
                event_date_parsed.month,
                historical_rates.get(youth_id, {}).get('prev_3_rate', 0.7),
                historical_rates.get(youth_id, {}).get('total_rate', 0.7),
            ]])
            prob = self.model.predict_proba(features)[0][1]
            predictions[youth_id] = round(float(prob), 3)

        return predictions
```

---

## 9. Department Performance Scoring

```python
# app/application/analytics/department_scorer.py
import pandas as pd

class DepartmentScorer:
    """
    Score departments based on attendance, member growth, and activity.
    Used for the Top 5 Department Leaderboard.
    """

    WEIGHTS = {
        'attendance_rate': 0.50,    # 50% — most important
        'member_growth': 0.20,      # 20% — new members added
        'activity_count': 0.15,     # 15% — events/schedules created
        'leader_consistency': 0.15, # 15% — leader actively recording
    }

    def score_departments(self, dept_data: list[dict]) -> list[dict]:
        df = pd.DataFrame(dept_data)

        # Normalize each metric to 0-100 range
        for col in ['attendance_rate', 'member_growth', 'activity_count', 'leader_consistency']:
            if df[col].max() > df[col].min():
                df[f'{col}_norm'] = (
                    (df[col] - df[col].min()) / (df[col].max() - df[col].min()) * 100
                )
            else:
                df[f'{col}_norm'] = 50.0  # Default middle score if all equal

        # Compute weighted score
        df['performance_score'] = sum(
            df[f'{metric}_norm'] * weight
            for metric, weight in self.WEIGHTS.items()
        )

        # Rank and return top 5
        df_sorted = df.nlargest(5, 'performance_score').reset_index(drop=True)
        df_sorted['rank'] = df_sorted.index + 1

        return df_sorted[['rank', 'department_id', 'name', 'performance_score']].to_dict('records')
```

---

## 10. AI Caching Strategy

```python
# app/application/ai/cache.py
from app.core.redis import redis_client
import json
import hashlib

class AICache:
    """Cache AI responses to reduce API costs and latency."""

    CACHE_DURATIONS = {
        "analytics_narrative": 30 * 24 * 3600,  # 30 days
        "bible_verse": 24 * 3600,                # 1 day (refreshed daily)
        "teaching_outline": 7 * 24 * 3600,       # 7 days
        "department_scores": 30 * 24 * 3600,     # 30 days
        "chat": 0,                               # Never cache chat (real-time)
    }

    async def get_cached(self, cache_type: str, key_data: dict) -> dict | None:
        cache_key = self._make_key(cache_type, key_data)
        cached = await redis_client.get(cache_key)
        if cached:
            return json.loads(cached)
        return None

    async def set_cached(self, cache_type: str, key_data: dict, data: dict):
        ttl = self.CACHE_DURATIONS.get(cache_type, 3600)
        if ttl == 0:
            return
        cache_key = self._make_key(cache_type, key_data)
        await redis_client.setex(cache_key, ttl, json.dumps(data))

    def _make_key(self, cache_type: str, key_data: dict) -> str:
        hash_input = json.dumps(key_data, sort_keys=True)
        data_hash = hashlib.md5(hash_input.encode()).hexdigest()[:8]
        return f"ai_cache:{cache_type}:{data_hash}"
```

---

## 11. AI Cost Optimization

| Feature                   | Model              | Avg Tokens/Call | Est. Cost/Call | Caching TTL |
|---------------------------|--------------------|-----------------|----------------|-------------|
| Chat (simple query)       | GPT-4o-mini        | ~500            | $0.0003        | None        |
| Chat (complex analytics)  | GPT-4o-mini        | ~1200           | $0.0007        | None        |
| Bible verse daily         | GPT-4o-mini        | ~400            | $0.0002        | 24 hours    |
| Bible explanation         | GPT-4o-mini        | ~600            | $0.0004        | None        |
| Analytics narrative       | Gemini Flash       | ~1000           | $0.0001        | 30 days     |
| Sermon generator          | GPT-4o-mini        | ~2000           | $0.0012        | 7 days      |
| Receipt parsing           | GPT-4o (vision)    | ~500            | $0.005         | None        |
| Dept scoring              | Python (local ML)  | N/A             | $0             | 30 days     |
| Attendance prediction     | Python (local ML)  | N/A             | $0             | None        |

**Estimated Monthly AI Cost (100 active users):** ~$15-30 USD

---

## 12. Model Training Pipeline (Celery Task)

```python
# app/tasks/ai_processing.py

@celery_app.task
async def retrain_attendance_model():
    """
    Retrain the attendance prediction model monthly.
    Uses last 6 months of attendance data.
    """
    async with AsyncSessionLocal() as db:
        # Fetch attendance data
        six_months_ago = datetime.now() - timedelta(days=180)
        attendance_df = await attendance_repo.get_training_data(
            after_date=six_months_ago,
            db=db
        )

        if len(attendance_df) < 100:
            logger.warning("Insufficient data for model training. Skipping.")
            return

        predictor = AttendancePredictor()
        result = await predictor.train(attendance_df)
        logger.info(f"Model retrained. Accuracy: {result['accuracy']:.2%} on {result['samples']} samples.")
```
