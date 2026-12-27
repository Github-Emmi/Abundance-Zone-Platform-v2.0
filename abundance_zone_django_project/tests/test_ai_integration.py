import pytest
from django.contrib.auth import get_user_model
from django.test import Client
from django.urls import reverse

from apps.ai.models import AIConversation, AIInsightSnapshot


@pytest.mark.django_db
def test_super_admin_ai_dashboard(client):
    user = get_user_model().objects.create_user(username="aiadmin", password="safe-test-pass", role="SUPER_ADMIN")
    client.force_login(user)
    response = client.get(reverse("ai:dashboard"))
    assert response.status_code == 200
    assert b"Regional AI Assistant" in response.content
    assert b"id=\"ai-floating-chat\"" in response.content
    assert b">History</button>" in response.content
    assert b"Welcome. I can help compare branches, review attendance and youth engagement, explain regional trends, and recommend practical next steps." in response.content
    assert b"fullscreen = !fullscreen" in response.content
    assert b"ai-chat-fullscreen" in response.content
    assert b"document.body.classList.toggle('overflow-hidden', value)" in response.content
    assert b":aria-label=\"fullscreen ? 'Exit full screen chat' : 'Open full screen chat'\"" in response.content
    assert b":aria-pressed=\"fullscreen.toString()\"" in response.content
    assert b"x-show=\"!fullscreen\"" in response.content
    assert b"chatFromHistory" in response.content
    assert b"replaceChildren(document.getElementById('ai-welcome-message').cloneNode(true))" in response.content
    assert b'rows="3"' in response.content
    assert b'h-[78px]' in response.content
    assert b"AI is thinking" in response.content
    assert b"AI &amp; Insights" in response.content or b"AI & Insights" in response.content
    assert b"Youth growth forecast" in response.content
    assert b"Department performance" in response.content
    assert b"Next-month scikit-learn projection" not in response.content
    assert b"Projected registrations using linear-regression" not in response.content
    assert b"Pandas weighted score leaderboard" not in response.content
    assert b">Jun</span>" not in response.content
    assert b">Jul</span>" not in response.content
    assert b">Aug</span>" not in response.content


@pytest.mark.django_db
def test_non_admin_cannot_open_ai_dashboard(client):
    user = get_user_model().objects.create_user(username="aimember", password="safe-test-pass", role="YOUTH_MEMBER")
    client.force_login(user)
    client.raise_request_exception = False
    response = client.get(reverse("ai:dashboard"))
    assert response.status_code == 403


@pytest.mark.django_db
def test_ai_chat_persists_conversation_and_message(client):
    user = get_user_model().objects.create_user(username="aichat", password="safe-test-pass", role="SUPER_ADMIN")
    client.force_login(user)
    response = client.post(reverse("ai:chat"), {"message": "Summarize regional attendance trends."}, HTTP_HX_REQUEST="true")
    assert response.status_code == 200
    assert AIConversation.objects.filter(user=user).count() == 1
    conversation = AIConversation.objects.get(user=user)
    assert conversation.messages.count() == 2


@pytest.mark.django_db
def test_ai_chat_rejects_empty_input(client):
    user = get_user_model().objects.create_user(username="aichatempty", password="safe-test-pass", role="SUPER_ADMIN")
    client.force_login(user)
    response = client.post(reverse("ai:chat"), {"message": "   "}, HTTP_HX_REQUEST="true")
    assert response.status_code == 200
    assert b"Enter a question" in response.content


@pytest.mark.django_db
def test_ai_conversation_history_is_user_scoped(client):
    user_model = get_user_model()
    admin = user_model.objects.create_user(username="historyadmin", role="SUPER_ADMIN")
    other_admin = user_model.objects.create_user(username="otheradmin", role="SUPER_ADMIN")
    own_conversation = AIConversation.objects.create(user=admin, title="My regional report")
    other_conversation = AIConversation.objects.create(user=other_admin, title="Private report")
    client.force_login(admin)

    response = client.get(reverse("ai:history"), HTTP_HX_REQUEST="true")

    assert response.status_code == 200
    assert b"My regional report" in response.content
    assert b"Private report" not in response.content

    loaded = client.get(reverse("ai:conversation_load", args=[own_conversation.id]), HTTP_HX_REQUEST="true")
    assert loaded.status_code == 200
    forbidden = client.get(reverse("ai:conversation_load", args=[other_conversation.id]), HTTP_HX_REQUEST="true")
    assert forbidden.status_code == 404


@pytest.mark.django_db
def test_ai_history_tables_exist():
    from django.db import connection

    table_names = set(connection.introspection.table_names())
    assert "ai_aiconversation" in table_names
    assert "ai_aimessage" in table_names


@pytest.mark.django_db
def test_ai_insight_snapshot_creation(client):
    user = get_user_model().objects.create_user(username="aiinsights", password="safe-test-pass", role="SUPER_ADMIN")
    client.force_login(user)
    response = client.post(reverse("ai:insights"), HTTP_HX_REQUEST="true")
    assert response.status_code == 200
    assert AIInsightSnapshot.objects.filter(generated_by=user).count() == 1


@pytest.mark.django_db
def test_ai_insights_htmx_post_requires_and_accepts_csrf():
    user = get_user_model().objects.create_user(
        username="ai-csrf-insights", password="safe-test-pass", role="SUPER_ADMIN"
    )
    client = Client(enforce_csrf_checks=True)
    client.force_login(user)

    page = client.get(reverse("ai:dashboard"))
    assert page.status_code == 200
    csrf_token = client.cookies["csrftoken"].value

    rejected = client.post(reverse("ai:insights"), HTTP_HX_REQUEST="true")
    assert rejected.status_code == 403

    accepted = client.post(
        reverse("ai:insights"),
        HTTP_HX_REQUEST="true",
        HTTP_X_CSRFTOKEN=csrf_token,
    )
    assert accepted.status_code == 200
    assert AIInsightSnapshot.objects.filter(generated_by=user).exists()


@pytest.mark.django_db
def test_ai_risk_htmx_post_passes_csrf_validation():
    user = get_user_model().objects.create_user(
        username="ai-csrf-risk", password="safe-test-pass", role="SUPER_ADMIN"
    )
    client = Client(enforce_csrf_checks=True)
    client.force_login(user)
    client.get(reverse("ai:dashboard"))

    response = client.post(
        reverse("ai:predict_risk", args=[999999]),
        HTTP_HX_REQUEST="true",
        HTTP_X_CSRFTOKEN=client.cookies["csrftoken"].value,
    )

    # The request gets past CSRF and returns not-found for the deliberately absent youth.
    assert response.status_code == 404
