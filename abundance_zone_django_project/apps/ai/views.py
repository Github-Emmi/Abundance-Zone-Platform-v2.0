import json
from django.contrib.auth.decorators import login_required

from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render

from apps.accounts.decorators import role_required
from apps.youths.models import Youth

from .models import AIConversation, AIInsightSnapshot, AIMessage
from .services import (
    AttendanceRiskPredictor,
    DepartmentScorer,
    RegionalContextBuilder,
    SuperAdminAIService,
    YouthGrowthPredictor,
)


@login_required
@role_required("SUPER_ADMIN")
def ai_dashboard(request):
    context = RegionalContextBuilder.build()
    risk_rows = AttendanceRiskPredictor().at_risk_youths("medium", 100)
    context.update({
        "page_title": "AI & Insights",
        "page_description": "Regional intelligence, youth risk signals, branch scoring, and AI-assisted planning.",
        "conversations": request.user.ai_conversations.all()[:8],
        "growth_forecast": YouthGrowthPredictor().forecast(6),
        "at_risk_youths": risk_rows[:10],
        "at_risk_count": len(risk_rows),
        "critical_risk_count": sum(row["risk_level"] == "critical" for row in risk_rows),
        "high_risk_count": sum(row["risk_level"] == "high" for row in risk_rows),
        "department_scores": DepartmentScorer().score_departments(),
        "narrative": AIInsightSnapshot.objects.filter(generated_by=request.user).first(),
    })
    return render(request, "ai/dashboard.html", context)


@login_required
@role_required("SUPER_ADMIN")
def ai_chat(request):
    if request.method == "POST":
        message = request.POST.get("message", "").strip()
        if not message:
            return render(request, "ai/partials/chat_error.html", {"error": "Enter a question before sending."})
        if len(message) > 2000:
            return render(request, "ai/partials/chat_error.html", {"error": "Keep the question under 2,000 characters."})

        conversation_id = request.POST.get("conversation_id")
        conversation = None
        if conversation_id:
            conversation = AIConversation.objects.filter(id=conversation_id, user=request.user).first()
        if conversation is None:
            conversation = AIConversation.objects.create(user=request.user, title=message[:80])

        AIMessage.objects.create(conversation=conversation, role=AIMessage.Role.USER, content=message)
        history = list(conversation.messages.order_by("created_at").values("role", "content"))[ -11: ]
        result = SuperAdminAIService().chat(message, history)
        AIMessage.objects.create(
            conversation=conversation,
            role=AIMessage.Role.ASSISTANT,
            content=result["response"],
            metadata={"provider": result["provider"]},
        )
        if conversation.title == "New conversation":
            conversation.title = message[:80]
            conversation.save(update_fields=["title"])

        response = render(request, "ai/partials/chat_exchange.html", {
            "conversation": conversation,
            "user_message": message,
            "assistant_message": result["response"],
            "provider": result["provider"],
        })
        response["HX-Trigger"] = json.dumps({"aiConversationCreated": {"id": str(conversation.id)}})
        return response

    return redirect("ai:dashboard")


@login_required
@role_required("SUPER_ADMIN")
def ai_insights(request):
    narrative = SuperAdminAIService().narrative()
    snapshot = AIInsightSnapshot.objects.create(
        scope="regional",
        generated_by=request.user,
        content=narrative,
        context=RegionalContextBuilder.build(),
    )
    if request.headers.get("HX-Request"):
        return render(request, "ai/partials/narrative.html", {"narrative": narrative, "snapshot": snapshot})
    return JsonResponse({"narrative": narrative, "snapshot_id": str(snapshot.id)})


@login_required
@role_required("SUPER_ADMIN")
def ai_predict_risk(request, youth_id):
    youth = get_object_or_404(Youth.objects.select_related("user"), id=youth_id)
    analysis = AttendanceRiskPredictor().analyze_youth(youth)
    if request.headers.get("HX-Request"):
        return render(request, "ai/partials/risk_analysis.html", {"analysis": analysis})
    return JsonResponse(analysis)


@login_required
@role_required("SUPER_ADMIN")
def ai_conversation_delete(request, conversation_id):
    if request.method != "POST":
        return redirect("ai:dashboard")
    AIConversation.objects.filter(id=conversation_id, user=request.user).delete()
    if request.headers.get("HX-Request"):
        conversations = request.user.ai_conversations.prefetch_related("messages")[:20]
        return render(request, "ai/partials/history.html", {"conversations": conversations})
    return redirect("ai:dashboard")


@login_required
@role_required("SUPER_ADMIN")
def ai_history(request):
    conversations = request.user.ai_conversations.prefetch_related("messages")[:20]
    return render(request, "ai/partials/history.html", {"conversations": conversations})


@login_required
@role_required("SUPER_ADMIN")
def ai_conversation_load(request, conversation_id):
    conversation = get_object_or_404(AIConversation, id=conversation_id, user=request.user)
    messages = conversation.messages.all()
    response = render(request, "ai/partials/conversation.html", {"messages": messages})
    response["HX-Trigger"] = json.dumps({"aiConversationLoaded": {"id": str(conversation.id)}})
    return response
