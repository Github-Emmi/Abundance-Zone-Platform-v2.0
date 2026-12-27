from datetime import timedelta
import hashlib
import json

import numpy as np
import pandas as pd
from django.conf import settings
from django.core.cache import cache
from django.db.models import Count
from django.utils import timezone
from sklearn.linear_model import LinearRegression

from apps.attendance.models import Attendance
from apps.branches.models import Branch
from apps.departments.models import Department
from apps.events.models import Event
from apps.finance.models import Payment, Pledge
from apps.youths.models import Youth


class AICache:
    TTL = {"analytics_narrative": 30 * 24 * 3600, "bible_verse": 24 * 3600, "teaching": 7 * 24 * 3600, "chat": 0}

    @staticmethod
    def make_key(cache_type, key_data):
        digest = hashlib.sha256(json.dumps(key_data, sort_keys=True, default=str).encode()).hexdigest()[:16]
        return f"ai:{cache_type}:{digest}"

    def get(self, cache_type, key_data):
        ttl = self.TTL.get(cache_type, 3600)
        if ttl == 0:
            return None
        return cache.get(self.make_key(cache_type, key_data))

    def set(self, cache_type, key_data, value):
        ttl = self.TTL.get(cache_type, 3600)
        if ttl:
            cache.set(self.make_key(cache_type, key_data), value, ttl)


class AIProvider:
    name = "base"

    def generate(self, system_prompt, messages):
        raise NotImplementedError


class OpenRouterProvider(AIProvider):
    name = "OpenRouter"

    def generate(self, system_prompt, messages):
        if not settings.OPENROUTER_API_KEY:
            return None
        try:
            from langchain_core.messages import HumanMessage, SystemMessage, AIMessage
            from langchain_openai import ChatOpenAI

            model = ChatOpenAI(
                model=settings.OPENROUTER_MODEL,
                api_key=settings.OPENROUTER_API_KEY,
                base_url="https://openrouter.ai/api/v1",
                temperature=0.7,
                max_tokens=1000,
            )
            chain = [SystemMessage(content=system_prompt)]
            for message in messages[-10:]:
                chain.append(AIMessage(content=message["content"] if isinstance(message, dict) else str(message)) if isinstance(message, dict) and message.get("role") == "assistant" else HumanMessage(content=message["content"] if isinstance(message, dict) else str(message)))
            response = model.invoke(chain)
            return response.content
        except Exception:
            return None


class GeminiProvider(AIProvider):
    name = "Google Gemini"

    def generate(self, system_prompt, messages):
        if not settings.GOOGLE_AI_API_KEY:
            return None
        try:
            import google.generativeai as genai

            genai.configure(api_key=settings.GOOGLE_AI_API_KEY)
            model = genai.GenerativeModel(settings.GOOGLE_AI_MODEL, system_instruction=system_prompt)
            prompt = "\n".join(f'{message["role"]}: {message["content"]}' for message in messages[-10:])
            response = model.generate_content(prompt)
            return response.text
        except Exception:
            return None


class LocalFallbackProvider(AIProvider):
    name = "Local analysis"

    def generate(self, system_prompt, messages):
        question = messages[-1]["content"].lower() if messages else ""
        if "attendance" in question:
            return "Regional attendance data is available in the platform dashboard. Use the attendance trend and at-risk youth sections to compare the selected 30–60 day period before scheduling interventions."
        if "finance" in question or "revenue" in question:
            return "Financial insights should combine verified payment totals, pledge fulfillment, overdue balances, and branch-level revenue. Open the finance and analytics modules for the underlying records."
        if "youth" in question or "growth" in question:
            return "Youth growth should be measured from monthly registrations, active membership, at-risk status, and engagement. The dashboard growth chart is updated directly from youth joined dates."
        if "branch" in question:
            return "Compare branches using youth count, active events, attendance records, and recorded payments. Prioritize branches with low attendance and rising overdue pledges."
        return "I can summarize the regional dashboard, identify attendance concerns, compare branches, review youth engagement, and outline practical ministry actions. Ask for a specific branch, metric, or time period."


class RegionalContextBuilder:
    @staticmethod
    def build():
        now = timezone.now()
        start_60 = now - timedelta(days=60)
        recent_attendance = Attendance.objects.filter(checked_in_at__gte=start_60)
        present_statuses = [Attendance.Status.PRESENT, Attendance.Status.CHECKED_IN, Attendance.Status.LATE]
        total_attendance = recent_attendance.count()
        present_attendance = recent_attendance.filter(status__in=present_statuses).count()
        attendance_rate = round(present_attendance / total_attendance * 100, 2) if total_attendance else 0

        branch_rows = []
        for branch in Branch.objects.filter(is_active=True):
            youth_count = branch.youths.exclude(status=Youth.Status.ARCHIVED).count()
            branch_attendance = Attendance.objects.filter(event__branch=branch, checked_in_at__gte=start_60)
            branch_present = branch_attendance.filter(status__in=[Attendance.Status.PRESENT, Attendance.Status.CHECKED_IN, Attendance.Status.LATE]).count()
            branch_attendance_total = branch_attendance.count()
            branch_attendance_rate = round(branch_present / branch_attendance_total * 100, 2) if branch_attendance_total else 0
            branch_revenue = sum(payment.amount for payment in Payment.objects.filter(pledge__branch=branch, paid_at__gte=start_60).only("amount"))
            branch_rows.append({
                "branch": branch.name,
                "youth_count": youth_count,
                "department_count": branch.departments.filter(is_active=True).count(),
                "event_count": branch.events.filter(starts_at__gte=now).count(),
                "attendance_rate": branch_attendance_rate,
                "revenue_60_days": float(branch_revenue),
            })

        top_branch = max(branch_rows, key=lambda row: row["youth_count"], default={"branch": "N/A"})["branch"]
        return {
            "generated_at": now.isoformat(),
            "branch_count": len(branch_rows),
            "total_youths": Youth.objects.exclude(status=Youth.Status.ARCHIVED).count(),
            "attendance_rate_60_days": attendance_rate,
            "active_events": Event.objects.filter(status__in=[Event.Status.SCHEDULED, Event.Status.RESCHEDULED, Event.Status.IN_PROGRESS]).count(),
            "monthly_overdue_pledges": Pledge.objects.filter(status=Pledge.Status.OVERDUE).count(),
            "top_branch": top_branch,
            "branch_rows": branch_rows,
        }


class YouthGrowthPredictor:
    def forecast(self, months=6):
        now = timezone.now().date()
        rows = list(Youth.objects.exclude(status=Youth.Status.ARCHIVED).values_list("joined_at", flat=True))
        history = []
        counts = []
        for offset in range(months - 1, -1, -1):
            start = (now.replace(day=1) - timedelta(days=32 * offset)).replace(day=1)
            end = (start + timedelta(days=32)).replace(day=1)
            count = sum(start <= value < end for value in rows if value)
            history.append({"count": count})
            counts.append(count)

        if len(set(counts)) == 1:
            forecast = counts[-1]
            confidence = "low"
        else:
            model = LinearRegression().fit(np.arange(len(counts)).reshape(-1, 1), np.array(counts))
            forecast = max(0, round(float(model.predict([[len(counts)]])[0]), 0))
            confidence = "medium" if len(rows) >= 10 else "low"
        return {
            "forecast": forecast,
            "confidence": confidence,
            "history": history,
        }


class AttendanceRiskPredictor:
    @staticmethod
    def risk_level(attendance_rate, consistency_score):
        if attendance_rate >= 80 and consistency_score >= 70:
            return "low"
        if attendance_rate >= 60 and consistency_score >= 50:
            return "medium"
        if attendance_rate >= 40:
            return "high"
        return "critical"

    @staticmethod
    def recommendations(risk_level):
        recommendations = {
            "low": ["Continue positive reinforcement", "Consider peer mentor opportunities"],
            "medium": ["Send a friendly event reminder", "Invite the youth to a small group or team"],
            "high": ["Schedule a personal check-in", "Invite the youth to an upcoming special event", "Identify participation barriers"],
            "critical": ["Arrange immediate coordinator outreach", "Schedule a one-on-one meeting", "Assign a mentor or buddy for support"],
        }
        return recommendations[risk_level]

    def analyze_youth(self, youth):
        now = timezone.now()
        start_60 = now - timedelta(days=60)
        start_14 = now - timedelta(days=14)
        records = Attendance.objects.filter(user=youth.user, checked_in_at__gte=start_60)
        present_statuses = [Attendance.Status.PRESENT, Attendance.Status.CHECKED_IN, Attendance.Status.LATE]
        attended = records.filter(status__in=present_statuses)
        attended_count = attended.count()
        total_events = Event.objects.filter(starts_at__gte=start_60, starts_at__lte=now).distinct().count()
        attendance_rate = round(attended_count / total_events * 100, 2) if total_events else 0
        weeks_active = len({record.checked_in_at.isocalendar()[:2] for record in attended if record.checked_in_at})
        consistency_score = round(min(weeks_active / 8 * 100, 100), 2)
        recent_activity = attended.filter(checked_in_at__gte=start_14).count()
        engagement_score = round(attendance_rate * .5 + consistency_score * .3 + min(recent_activity * 10, 100) * .2)
        risk_level = self.risk_level(attendance_rate, consistency_score)
        return {
            "youth_id": youth.id,
            "youth_name": str(youth),
            "period_days": 60,
            "attendance_rate": attendance_rate,
            "consistency_score": consistency_score,
            "recent_activity": recent_activity,
            "engagement_score": engagement_score,
            "risk_level": risk_level,
            "recommendations": self.recommendations(risk_level),
        }

    def at_risk_youths(self, minimum="medium", limit=100):
        ranks = {"low": 1, "medium": 2, "high": 3, "critical": 4}
        threshold = ranks.get(minimum, 2)
        results = [self.analyze_youth(youth) for youth in Youth.objects.exclude(status=Youth.Status.ARCHIVED).select_related("user")]
        results = [row for row in results if ranks[row["risk_level"]] >= threshold]
        return sorted(results, key=lambda row: (-ranks[row["risk_level"]], row["engagement_score"]))[:limit]


class DepartmentScorer:
    WEIGHTS = {"attendance_rate": .35, "member_growth": .25, "activity_count": .25, "leader_consistency": .15}

    def score_departments(self):
        rows = []
        for department in Department.objects.filter(is_active=True).select_related("branch", "leader"):
            youth_count = department.youths.exclude(status=Youth.Status.ARCHIVED).count()
            event_count = Event.objects.filter(departments=department).count()
            attendance_records = Attendance.objects.filter(event__departments=department)
            present_statuses = [Attendance.Status.PRESENT, Attendance.Status.CHECKED_IN, Attendance.Status.EARLY_DEPARTURE, Attendance.Status.LATE]
            present_count = attendance_records.filter(status__in=present_statuses).count()
            attendance_total = attendance_records.exclude(status=Attendance.Status.EXCUSED).count()
            attendance_rate = round(present_count / attendance_total * 100, 2) if attendance_total else 0
            rows.append({
                "department_id": department.id,
                "name": department.name,
                "branch_name": department.branch.name,
                "attendance_rate": float(attendance_rate),
                "member_growth": float(youth_count),
                "activity_count": float(event_count),
                "leader_consistency": 100 if department.leader_id else 50,
            })
        if not rows:
            return []
        frame = pd.DataFrame(rows)
        for column in ("attendance_rate", "member_growth", "activity_count", "leader_consistency"):
            minimum = frame[column].min()
            maximum = frame[column].max()
            frame[f"{column}_norm"] = 50 if maximum == minimum else (frame[column] - minimum) / (maximum - minimum) * 100
        frame["performance_score"] = sum(frame[f"{metric}_norm"] * weight for metric, weight in self.WEIGHTS.items())
        frame = frame.nlargest(5, "performance_score").reset_index(drop=True)
        frame["rank"] = frame.index + 1
        columns = ["rank", "department_id", "name", "branch_name", "performance_score", "attendance_rate", "member_growth", "activity_count", "leader_consistency"]
        return frame[columns].round({"performance_score": 1, "attendance_rate": 1}).to_dict("records")


class SuperAdminAIService:
    def __init__(self):
        self.providers = [OpenRouterProvider(), GeminiProvider(), LocalFallbackProvider()]
        self.cache = AICache()

    @staticmethod
    def system_prompt():
        return """You are an AI assistant for the Abundance Zone Super Administrator.
Use only the regional platform context supplied with the request. Answer professionally and concisely in ministry-focused language.
Cover branch performance, youth growth, attendance, finance, event planning, and actionable regional recommendations.
Never invent data, contacts, user records, or provider data. If the supplied context is insufficient, state that clearly."""

    def chat(self, message, history):
        context = RegionalContextBuilder.build()
        system_prompt = f"{self.system_prompt()}\n\nCURRENT REGIONAL DATA: {json.dumps(context, default=str)}"
        for provider in self.providers:
            response = provider.generate(system_prompt, history)
            if response:
                return {"response": response.strip(), "provider": provider.name}
        return {"response": "The AI providers are unavailable. No external AI data was used.", "provider": "Unavailable"}

    def narrative(self):
        context = RegionalContextBuilder.build()
        cached = self.cache.get("analytics_narrative", context)
        if cached:
            return cached
        result = self.chat("Write a concise regional analytics narrative with overview, concerns, and three actionable recommendations.", [{"role": "user", "content": "Write a concise regional analytics narrative with overview, concerns, and three actionable recommendations."}])
        text = result["response"]
        self.cache.set("analytics_narrative", context, text)
        return text
