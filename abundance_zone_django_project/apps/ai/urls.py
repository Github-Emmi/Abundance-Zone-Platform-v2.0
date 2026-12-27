from django.urls import path

from .views import (
    ai_chat,
    ai_conversation_delete,
    ai_conversation_load,
    ai_dashboard,
    ai_history,
    ai_insights,
    ai_predict_risk,
)

app_name = "ai"

urlpatterns = [
    path("", ai_dashboard, name="dashboard"),
    path("chat/", ai_chat, name="chat"),
    path("history/", ai_history, name="history"),
    path("insights/", ai_insights, name="insights"),
    path("predict-risk/<int:youth_id>/", ai_predict_risk, name="predict_risk"),
    path("conversations/<uuid:conversation_id>/", ai_conversation_load, name="conversation_load"),
    path("conversations/<uuid:conversation_id>/delete/", ai_conversation_delete, name="conversation_delete"),
]
