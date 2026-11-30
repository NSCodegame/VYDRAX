"""
VYDRAX AI Assistant (Chatbot) API Tests

Covers:
  1. Rule-based fallback  — no LLM key → rule engine returns sensible responses
  2. DB-grounded answers  — incident/camera counts match actual DB records
  3. Permission enforcement — unauthenticated → 401; analyst can chat
  4. Message persistence  — POST /chat stores messages visible via GET conversations/{id}
  5. Conversation management — list, get, delete
"""
from __future__ import annotations

import re
from datetime import timedelta

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import create_access_token, get_password_hash
from app.models.camera import Camera, CameraStatus, CameraType
from app.models.incident import (
    Incident,
    IncidentCategory,
    IncidentSeverity,
    VerificationStatus,
)
from app.models.organisation import Location, Organisation
from app.models.user import Role, User

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

CHAT_URL = "/api/assistant/chat"
CONVERSATIONS_URL = "/api/assistant/conversations"
_PASSWORD = "ChatTest@789"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _token(user: User, role_name: str) -> str:
    return create_access_token(
        data={"sub": user.id, "role": role_name},
        expires_delta=timedelta(minutes=60),
    )


# ---------------------------------------------------------------------------
# Local fixtures: roles, users, tokens
# ---------------------------------------------------------------------------


@pytest_asyncio.fixture()
async def chat_roles(db: AsyncSession) -> dict[str, Role]:
    names = [
        "super_administrator",
        "security_administrator",
        "surveillance_operator",
        "read_only_analyst",
    ]
    roles: dict[str, Role] = {}
    for name in names:
        role = Role(name=name, description=f"{name} role", is_system=True, permissions={})
        db.add(role)
        roles[name] = role
    await db.commit()
    for r in roles.values():
        await db.refresh(r)
    return roles


@pytest_asyncio.fixture()
async def chat_users(db: AsyncSession, chat_roles: dict[str, Role]) -> dict[str, User]:
    hashed = get_password_hash(_PASSWORD)
    users: dict[str, User] = {}
    for role_name, role in chat_roles.items():
        slug = role_name.replace("_", "")
        user = User(
            email=f"{slug}@chat.test",
            username=f"chat_{slug}",
            full_name=f"Chat {role_name.replace('_', ' ').title()}",
            hashed_password=hashed,
            role_id=role.id,
            is_active=True,
        )
        db.add(user)
        users[role_name] = user
    await db.commit()
    for u in users.values():
        await db.refresh(u)
    return users


@pytest_asyncio.fixture()
async def chat_tokens(chat_users: dict[str, User]) -> dict[str, str]:
    return {role: _token(user, role) for role, user in chat_users.items()}


# ---------------------------------------------------------------------------
# DB fixtures: organisation, location, cameras, incidents
# ---------------------------------------------------------------------------


@pytest_asyncio.fixture()
async def chat_org(db: AsyncSession) -> Organisation:
    org = Organisation(
        name="Chat Test Org",
        description="Chatbot test organisation",
        city="Chat City",
        country="Testland",
    )
    db.add(org)
    await db.commit()
    await db.refresh(org)
    return org


@pytest_asyncio.fixture()
async def chat_location(db: AsyncSession, chat_org: Organisation) -> Location:
    loc = Location(
        name="Chat Test Facility",
        address="1 Chat Street",
        latitude=51.5,
        longitude=-0.1,
        organisation_id=chat_org.id,
        location_type="FACILITY",
        is_active=True,
    )
    db.add(loc)
    await db.commit()
    await db.refresh(loc)
    return loc


@pytest_asyncio.fixture()
async def chat_cameras(db: AsyncSession, chat_location: Location) -> list[Camera]:
    """Three cameras: 2 online, 1 offline."""
    cams = [
        Camera(
            name="Chat Camera 01",
            location_id=chat_location.id,
            camera_type=CameraType.IP,
            stream_url="rtsp://chat.local/stream1",
            status=CameraStatus.ONLINE,
            resolution="1920x1080",
            fps=30,
            is_recording=False,
        ),
        Camera(
            name="Chat Camera 02",
            location_id=chat_location.id,
            camera_type=CameraType.IP,
            stream_url="rtsp://chat.local/stream2",
            status=CameraStatus.ONLINE,
            resolution="1920x1080",
            fps=30,
            is_recording=False,
        ),
        Camera(
            name="Chat Camera 03",
            location_id=chat_location.id,
            camera_type=CameraType.IP,
            stream_url="rtsp://chat.local/stream3",
            status=CameraStatus.OFFLINE,
            resolution="1920x1080",
            fps=30,
            is_recording=False,
        ),
    ]
    for cam in cams:
        db.add(cam)
    await db.commit()
    for cam in cams:
        await db.refresh(cam)
    return cams


@pytest_asyncio.fixture()
async def chat_incidents(db: AsyncSession) -> list[Incident]:
    """
    Five incidents:
      - 2 CRITICAL, unresolved
      - 1 HIGH, unresolved
      - 1 MEDIUM, unresolved
      - 1 LOW, resolved
    """
    incidents = [
        Incident(
            title="Critical Intrusion Alpha",
            category=IncidentCategory.INTRUSION,
            severity=IncidentSeverity.CRITICAL,
            verification_status=VerificationStatus.PENDING,
            detection_confidence=0.92,
        ),
        Incident(
            title="Critical Fire Detected",
            category=IncidentCategory.FIRE_SMOKE,
            severity=IncidentSeverity.CRITICAL,
            verification_status=VerificationStatus.CONFIRMED,
            detection_confidence=0.88,
        ),
        Incident(
            title="High Severity Loitering",
            category=IncidentCategory.LOITERING,
            severity=IncidentSeverity.HIGH,
            verification_status=VerificationStatus.PENDING,
            detection_confidence=0.75,
        ),
        Incident(
            title="Medium Crowd Anomaly",
            category=IncidentCategory.CROWD_ANOMALY,
            severity=IncidentSeverity.MEDIUM,
            verification_status=VerificationStatus.PENDING,
            detection_confidence=0.65,
        ),
        Incident(
            title="Low Suspicious Object",
            category=IncidentCategory.SUSPICIOUS_OBJECT,
            severity=IncidentSeverity.LOW,
            verification_status=VerificationStatus.FALSE_POSITIVE,
            detection_confidence=0.55,
            # Mark as resolved by setting resolved_at via direct attribute
        ),
    ]
    for inc in incidents:
        db.add(inc)
    await db.commit()
    for inc in incidents:
        await db.refresh(inc)

    # Resolve the last incident
    from datetime import datetime, timezone
    incidents[-1].resolved_at = datetime.now(timezone.utc)
    await db.commit()
    await db.refresh(incidents[-1])

    return incidents


# ---------------------------------------------------------------------------
# 1. Permission enforcement
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_chat_unauthenticated_returns_401(client):
    """POST /api/assistant/chat without a token must return 401."""
    resp = await client.post(CHAT_URL, json={"message": "hello"})
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_list_conversations_unauthenticated_returns_401(client):
    """GET /api/assistant/conversations without a token must return 401."""
    resp = await client.get(CONVERSATIONS_URL)
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_analyst_can_chat(client, chat_tokens):
    """A read_only_analyst role must be able to POST a chat message."""
    token = chat_tokens["read_only_analyst"]
    resp = await client.post(
        CHAT_URL,
        json={"message": "Hello VYDRAX"},
        headers=_bearer(token),
    )
    assert resp.status_code == 200
    body = resp.json()
    assert "message" in body
    assert "conversation_id" in body
    assert body["message"]  # non-empty reply


@pytest.mark.asyncio
async def test_operator_can_chat(client, chat_tokens):
    """A surveillance_operator must also be able to POST a chat message."""
    token = chat_tokens["surveillance_operator"]
    resp = await client.post(
        CHAT_URL,
        json={"message": "What is the status?"},
        headers=_bearer(token),
    )
    assert resp.status_code == 200


# ---------------------------------------------------------------------------
# 2. Rule-based fallback responses
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_rule_based_help_response(client, chat_tokens):
    """An unknown query should trigger the help/default rule-based reply."""
    token = chat_tokens["surveillance_operator"]
    resp = await client.post(
        CHAT_URL,
        json={"message": "What can you do?"},
        headers=_bearer(token),
    )
    assert resp.status_code == 200
    body = resp.json()
    # The default help response always mentions VYDRAX Intelligence
    assert "VYDRAX" in body["message"] or "vydrax" in body["message"].lower()


@pytest.mark.asyncio
async def test_rule_based_unresolved_incidents_query(client, chat_tokens, chat_incidents):
    """Asking about unresolved incidents returns a numeric answer."""
    token = chat_tokens["super_administrator"]
    resp = await client.post(
        CHAT_URL,
        json={"message": "How many open incidents are there?"},
        headers=_bearer(token),
    )
    assert resp.status_code == 200
    body = resp.json()
    # The service returns a string containing a number; at least one digit must appear
    assert re.search(r"\d+", body["message"]), "Expected a numeric count in the response"


@pytest.mark.asyncio
async def test_rule_based_camera_status_query(client, chat_tokens, chat_cameras):
    """Asking about cameras returns camera counts."""
    token = chat_tokens["super_administrator"]
    resp = await client.post(
        CHAT_URL,
        json={"message": "How many cameras are online?"},
        headers=_bearer(token),
    )
    assert resp.status_code == 200
    body = resp.json()
    assert re.search(r"\d+", body["message"]), "Expected numeric camera count in response"
    # The rule engine uses bold markers for the Camera Status header
    assert "camera" in body["message"].lower()


@pytest.mark.asyncio
async def test_rule_based_critical_incidents_query(client, chat_tokens, chat_incidents):
    """Asking about critical incidents uses the CRITICAL_INCIDENTS rule."""
    token = chat_tokens["super_administrator"]
    resp = await client.post(
        CHAT_URL,
        json={"message": "Show me active critical incidents"},
        headers=_bearer(token),
    )
    assert resp.status_code == 200
    body = resp.json()
    msg = body["message"]
    # With 2 CRITICAL unresolved incidents in the DB, the response should name them
    assert "Critical" in msg or "critical" in msg.lower()


@pytest.mark.asyncio
async def test_rule_based_high_incidents_query(client, chat_tokens, chat_incidents):
    """Asking about high severity incidents uses the HIGH_INCIDENTS rule."""
    token = chat_tokens["super_administrator"]
    resp = await client.post(
        CHAT_URL,
        json={"message": "Show high severity incidents"},
        headers=_bearer(token),
    )
    assert resp.status_code == 200
    body = resp.json()
    msg = body["message"]
    assert "high" in msg.lower() or "HIGH" in msg


@pytest.mark.asyncio
async def test_rule_based_today_summary_query(client, chat_tokens, chat_incidents):
    """Asking for today's summary returns a structured today/unresolved summary."""
    token = chat_tokens["super_administrator"]
    resp = await client.post(
        CHAT_URL,
        json={"message": "Give me a summary of today's incidents"},
        headers=_bearer(token),
    )
    assert resp.status_code == 200
    body = resp.json()
    msg = body["message"]
    # The rule formats "Today's Summary" with bullet points
    assert "today" in msg.lower() or "Today" in msg
    assert re.search(r"\d+", msg), "Expected numeric count in today summary"


@pytest.mark.asyncio
async def test_rule_based_notification_query(client, chat_tokens):
    """Asking about notifications returns unread/today counts."""
    token = chat_tokens["surveillance_operator"]
    resp = await client.post(
        CHAT_URL,
        json={"message": "How many unread notifications do I have?"},
        headers=_bearer(token),
    )
    assert resp.status_code == 200
    body = resp.json()
    msg = body["message"]
    assert "notification" in msg.lower()
    assert re.search(r"\d+", msg), "Expected a numeric count in notifications response"


# ---------------------------------------------------------------------------
# 3. DB-grounded answers
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_unresolved_count_matches_db(client, chat_tokens, chat_incidents):
    """
    Insert 4 unresolved + 1 resolved incident.
    The chatbot's unresolved-count answer must contain exactly 4.
    """
    token = chat_tokens["super_administrator"]
    resp = await client.post(
        CHAT_URL,
        json={"message": "How many unresolved incidents are there?"},
        headers=_bearer(token),
    )
    assert resp.status_code == 200
    body = resp.json()
    # chat_incidents creates 5 incidents, 1 resolved → 4 unresolved
    assert "4" in body["message"], (
        f"Expected '4' unresolved incidents in response, got: {body['message']}"
    )


@pytest.mark.asyncio
async def test_camera_counts_match_db(client, chat_tokens, chat_cameras):
    """
    Three cameras are seeded (2 online, 1 offline).
    The chatbot must report total=3 and online=2.
    """
    token = chat_tokens["super_administrator"]
    resp = await client.post(
        CHAT_URL,
        json={"message": "What is the camera status?"},
        headers=_bearer(token),
    )
    assert resp.status_code == 200
    body = resp.json()
    msg = body["message"]
    assert "3" in msg, f"Expected total camera count '3' in response: {msg}"
    assert "2" in msg, f"Expected online camera count '2' in response: {msg}"


@pytest.mark.asyncio
async def test_critical_incident_titles_appear_in_response(client, chat_tokens, chat_incidents):
    """
    Two CRITICAL incidents are seeded.
    When asked for critical incidents, their titles must appear in the response.
    """
    token = chat_tokens["super_administrator"]
    resp = await client.post(
        CHAT_URL,
        json={"message": "Show active critical incidents"},
        headers=_bearer(token),
    )
    assert resp.status_code == 200
    body = resp.json()
    msg = body["message"]
    # At least one of the two seeded critical incident titles must appear
    critical_titles = ["Critical Intrusion Alpha", "Critical Fire Detected"]
    assert any(title in msg for title in critical_titles), (
        f"Expected a seeded critical incident title in response: {msg}"
    )


@pytest.mark.asyncio
async def test_sources_populated_for_incident_queries(client, chat_tokens, chat_incidents):
    """
    For a critical incidents query the rule engine should populate `sources`
    with incident records (type=incident).
    """
    token = chat_tokens["super_administrator"]
    resp = await client.post(
        CHAT_URL,
        json={"message": "Show active critical incidents"},
        headers=_bearer(token),
    )
    assert resp.status_code == 200
    body = resp.json()
    sources = body.get("sources", [])
    assert len(sources) > 0, "Expected non-empty sources for a critical incident query"
    assert all(s["type"] == "incident" for s in sources), "All sources should be of type 'incident'"


@pytest.mark.asyncio
async def test_suggested_actions_for_critical_incidents(client, chat_tokens, chat_incidents):
    """
    For critical/high incident queries the service returns suggested follow-up actions.
    """
    token = chat_tokens["super_administrator"]
    resp = await client.post(
        CHAT_URL,
        json={"message": "Show active critical incidents"},
        headers=_bearer(token),
    )
    assert resp.status_code == 200
    body = resp.json()
    suggested = body.get("suggested_actions", [])
    assert len(suggested) > 0, "Expected suggested_actions for a critical incident query"


# ---------------------------------------------------------------------------
# 4. Message persistence
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_messages_persisted_after_chat(client, chat_tokens):
    """
    POST /api/assistant/chat should persist both the user message and the
    assistant reply. They must appear when the conversation is fetched by ID.
    """
    token = chat_tokens["surveillance_operator"]
    headers = _bearer(token)

    # Send a message
    resp = await client.post(
        CHAT_URL,
        json={"message": "What cameras are online?"},
        headers=headers,
    )
    assert resp.status_code == 200
    conv_id = resp.json()["conversation_id"]

    # Fetch the conversation
    detail_resp = await client.get(f"{CONVERSATIONS_URL}/{conv_id}", headers=headers)
    assert detail_resp.status_code == 200
    detail = detail_resp.json()

    assert detail["id"] == conv_id
    messages = detail["messages"]
    # Must contain at least the user message and the assistant reply
    assert len(messages) >= 2

    roles_in_thread = {m["role"] for m in messages}
    assert "USER" in roles_in_thread, "User message not persisted"
    assert "ASSISTANT" in roles_in_thread, "Assistant reply not persisted"

    # The user message content must match what was sent
    user_msgs = [m for m in messages if m["role"] == "USER"]
    assert user_msgs[0]["content"] == "What cameras are online?"


@pytest.mark.asyncio
async def test_conversation_continuation(client, chat_tokens):
    """
    Sending a second message with the same conversation_id should append
    to the same thread rather than creating a new conversation.
    """
    token = chat_tokens["surveillance_operator"]
    headers = _bearer(token)

    # First message — starts a new conversation
    resp1 = await client.post(
        CHAT_URL,
        json={"message": "Show critical incidents"},
        headers=headers,
    )
    assert resp1.status_code == 200
    conv_id = resp1.json()["conversation_id"]

    # Second message — continues the same conversation
    resp2 = await client.post(
        CHAT_URL,
        json={"message": "How many are unresolved?", "conversation_id": conv_id},
        headers=headers,
    )
    assert resp2.status_code == 200
    assert resp2.json()["conversation_id"] == conv_id, (
        "Follow-up message should return the same conversation_id"
    )

    # Detail should now have 4 messages (2 turns × 2 roles)
    detail_resp = await client.get(f"{CONVERSATIONS_URL}/{conv_id}", headers=headers)
    assert detail_resp.status_code == 200
    messages = detail_resp.json()["messages"]
    assert len(messages) >= 4, (
        f"Expected at least 4 messages after 2 turns, got {len(messages)}"
    )


@pytest.mark.asyncio
async def test_message_count_in_conversation_list(client, chat_tokens):
    """
    The conversation list should report the correct message_count for each thread.
    """
    token = chat_tokens["read_only_analyst"]
    headers = _bearer(token)

    # Send two messages in one conversation
    resp1 = await client.post(
        CHAT_URL,
        json={"message": "Summarise today"},
        headers=headers,
    )
    assert resp1.status_code == 200
    conv_id = resp1.json()["conversation_id"]

    await client.post(
        CHAT_URL,
        json={"message": "Any critical ones?", "conversation_id": conv_id},
        headers=headers,
    )

    list_resp = await client.get(CONVERSATIONS_URL, headers=headers)
    assert list_resp.status_code == 200
    conversations = list_resp.json()["conversations"]
    # Find our conversation
    our_conv = next((c for c in conversations if c["id"] == conv_id), None)
    assert our_conv is not None, "Conversation not found in list"
    assert our_conv["message_count"] >= 4, (
        f"Expected message_count >= 4 (2 turns × 2 messages), got {our_conv['message_count']}"
    )


# ---------------------------------------------------------------------------
# 5. Conversation management
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_list_conversations_returns_own_threads(client, chat_tokens):
    """GET /api/assistant/conversations returns only the authenticated user's threads."""
    op_token = chat_tokens["surveillance_operator"]
    analyst_token = chat_tokens["read_only_analyst"]

    # Operator creates a conversation
    await client.post(
        CHAT_URL,
        json={"message": "Operator query"},
        headers=_bearer(op_token),
    )

    # Analyst creates a separate conversation
    await client.post(
        CHAT_URL,
        json={"message": "Analyst query"},
        headers=_bearer(analyst_token),
    )

    # Operator list should only contain the operator's conversations
    op_list = (await client.get(CONVERSATIONS_URL, headers=_bearer(op_token))).json()
    analyst_list = (await client.get(CONVERSATIONS_URL, headers=_bearer(analyst_token))).json()

    assert op_list["total"] >= 1
    assert analyst_list["total"] >= 1

    # Cross-check: none of the analyst's conversation IDs appear in the operator's list
    op_ids = {c["id"] for c in op_list["conversations"]}
    analyst_ids = {c["id"] for c in analyst_list["conversations"]}
    assert op_ids.isdisjoint(analyst_ids), (
        "Users should not share conversation threads"
    )


@pytest.mark.asyncio
async def test_get_conversation_404_for_other_user(client, chat_tokens):
    """A user must not be able to fetch another user's conversation (404)."""
    op_token = chat_tokens["surveillance_operator"]
    analyst_token = chat_tokens["read_only_analyst"]

    # Operator creates a conversation
    resp = await client.post(
        CHAT_URL,
        json={"message": "Operator-only query"},
        headers=_bearer(op_token),
    )
    assert resp.status_code == 200
    conv_id = resp.json()["conversation_id"]

    # Analyst tries to access the operator's conversation
    resp_other = await client.get(
        f"{CONVERSATIONS_URL}/{conv_id}",
        headers=_bearer(analyst_token),
    )
    assert resp_other.status_code == 404


@pytest.mark.asyncio
async def test_delete_conversation(client, chat_tokens):
    """DELETE /api/assistant/conversations/{id} should remove the conversation (204)."""
    token = chat_tokens["surveillance_operator"]
    headers = _bearer(token)

    # Create a conversation
    resp = await client.post(
        CHAT_URL,
        json={"message": "To be deleted"},
        headers=headers,
    )
    assert resp.status_code == 200
    conv_id = resp.json()["conversation_id"]

    # Delete it
    del_resp = await client.delete(f"{CONVERSATIONS_URL}/{conv_id}", headers=headers)
    assert del_resp.status_code == 204

    # Fetching it now should return 404
    get_resp = await client.get(f"{CONVERSATIONS_URL}/{conv_id}", headers=headers)
    assert get_resp.status_code == 404


@pytest.mark.asyncio
async def test_delete_conversation_404_for_other_user(client, chat_tokens):
    """A user trying to delete another user's conversation should get 404."""
    op_token = chat_tokens["surveillance_operator"]
    analyst_token = chat_tokens["read_only_analyst"]

    resp = await client.post(
        CHAT_URL,
        json={"message": "Operator private"},
        headers=_bearer(op_token),
    )
    assert resp.status_code == 200
    conv_id = resp.json()["conversation_id"]

    del_resp = await client.delete(
        f"{CONVERSATIONS_URL}/{conv_id}",
        headers=_bearer(analyst_token),
    )
    assert del_resp.status_code == 404


@pytest.mark.asyncio
async def test_list_conversations_pagination(client, chat_tokens):
    """Pagination parameters (page, page_size) work correctly."""
    token = chat_tokens["security_administrator"]
    headers = _bearer(token)

    # Create 3 conversations
    for msg in ["First query", "Second query", "Third query"]:
        await client.post(CHAT_URL, json={"message": msg}, headers=headers)

    # Page 1, size 2 → at most 2 items
    page1 = (
        await client.get(CONVERSATIONS_URL, params={"page": 1, "page_size": 2}, headers=headers)
    ).json()
    assert len(page1["conversations"]) <= 2
    assert page1["page"] == 1
    assert page1["page_size"] == 2
    assert page1["total"] >= 3

    # Page 2, size 2 → remaining items
    page2 = (
        await client.get(CONVERSATIONS_URL, params={"page": 2, "page_size": 2}, headers=headers)
    ).json()
    assert page2["page"] == 2


# ---------------------------------------------------------------------------
# 6. Response schema shape
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_chat_response_schema(client, chat_tokens):
    """The ChatResponse schema must include all required fields."""
    token = chat_tokens["surveillance_operator"]
    resp = await client.post(
        CHAT_URL,
        json={"message": "Show camera status"},
        headers=_bearer(token),
    )
    assert resp.status_code == 200
    body = resp.json()
    assert "message" in body
    assert "conversation_id" in body
    assert "sources" in body
    assert "suggested_actions" in body
    assert isinstance(body["sources"], list)
    assert isinstance(body["suggested_actions"], list)


@pytest.mark.asyncio
async def test_conversation_detail_schema(client, chat_tokens):
    """The ConversationDetailResponse schema includes id, title, messages."""
    token = chat_tokens["surveillance_operator"]
    headers = _bearer(token)

    resp = await client.post(
        CHAT_URL,
        json={"message": "What is the system status?"},
        headers=headers,
    )
    conv_id = resp.json()["conversation_id"]

    detail = (await client.get(f"{CONVERSATIONS_URL}/{conv_id}", headers=headers)).json()
    assert "id" in detail
    assert "title" in detail
    assert "is_active" in detail
    assert "message_count" in detail
    assert "messages" in detail
    assert isinstance(detail["messages"], list)

    for msg in detail["messages"]:
        assert "id" in msg
        assert "role" in msg
        assert "content" in msg
        assert "created_at" in msg


@pytest.mark.asyncio
async def test_conversation_list_schema(client, chat_tokens):
    """The ConversationListResponse schema includes conversations, total, page, page_size."""
    token = chat_tokens["surveillance_operator"]
    headers = _bearer(token)

    await client.post(CHAT_URL, json={"message": "schema check"}, headers=headers)

    list_resp = (await client.get(CONVERSATIONS_URL, headers=headers)).json()
    assert "conversations" in list_resp
    assert "total" in list_resp
    assert "page" in list_resp
    assert "page_size" in list_resp
    assert isinstance(list_resp["conversations"], list)
