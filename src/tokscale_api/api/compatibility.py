from html import escape
import re
from typing import Any

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import JSONResponse, RedirectResponse, Response

from tokscale_api.core import AuthenticationError
from tokscale_api.models.user_identity import UserIdentity
from tokscale_api.services.group_service import Group, group_json

router = APIRouter(prefix="/api", tags=["Compatibility"])
USERNAME = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?$")
UUID = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$", re.I)


def _user(request: Request, *, cookie_only: bool = False) -> UserIdentity | None:
    token = request.cookies.get("auth_token")
    if not cookie_only and token is None:
        header = request.headers.get("Authorization", "")
        token = header[7:] if header.startswith("Bearer ") else None
    if not token:
        return None
    try:
        return request.app.state.auth_service.authenticate_token(token)
    except AuthenticationError:
        return None


def _required_user(request: Request) -> UserIdentity:
    user = _user(request)
    if user is None:
        raise HTTPException(status_code=401, detail="Not authenticated")
    return user


def _group_payload(group: Group, request: Request) -> dict[str, Any]:
    data = group_json(group)
    data["members"] = [
        {"username": member.username, "avatarUrl": member.avatar_url, "role": role}
        for member, role in group.members.values()
    ]
    data["leaderboard"] = [
        {
            "username": entry.username,
            "rank": entry.rank,
            "totalTokens": entry.total_tokens,
            "totalCost": entry.total_cost,
        }
        for entry in request.app.state.leaderboard_service.get_leaderboard(limit=100)
        if entry.username in group.members
    ]
    return data


@router.get("/users/{username}/devices")
def user_devices(username: str, request: Request) -> dict[str, object]:
    profile = request.app.state.user_profile_service.get_user_profile(username)
    if profile is None:
        raise HTTPException(status_code=404, detail="User not found")
    return {
        "username": username,
        "devices": [device.__dict__ for device in request.app.state.user_profile_service.get_user_devices(username)],
    }


@router.get("/users/{username}/devices/{device_id}")
def user_device(username: str, device_id: str, request: Request) -> dict[str, object]:
    if not UUID.fullmatch(device_id):
        raise HTTPException(status_code=400, detail="Invalid device id")
    devices = request.app.state.user_profile_service.get_user_devices(username)
    device = next((item for item in devices if item.device_id == device_id), None)
    if device is None:
        raise HTTPException(status_code=404, detail="Device not found")
    return {"user": {"username": username}, "device": device.__dict__, "contributions": []}


@router.get("/users/{username}/groups")
def user_groups(username: str, request: Request) -> dict[str, object]:
    user = (
        request.app.state.token_store.get_by_username(username) if hasattr(request.app.state, "token_store") else None
    )
    groups = request.app.state.group_service.list_groups(user)
    return {"groups": [group_json(group) for group in groups if username in group.members]}


@router.get("/me/stats")
def me_stats(request: Request) -> dict[str, object]:
    user = _required_user(request)
    profile_service = request.app.state.user_profile_service
    contributions = profile_service.get_user_contributions(user.username)
    return {
        "schemaVersion": 1,
        "totalTokens": sum(tokens for _, tokens, _, _ in contributions),
        "totalCost": sum(cost for _, _, cost, _ in contributions),
        "deviceCount": len(profile_service.get_user_devices(user.username)),
        "lastSubmittedAt": None,
        "days": [
            {"date": day, "tokens": tokens, "inputTokens": 0, "outputTokens": 0, "cost": cost}
            for day, tokens, cost, _ in contributions
        ],
        "devices": [device.__dict__ for device in profile_service.get_user_devices(user.username)],
    }


@router.delete("/settings/submitted-data")
def delete_submitted_data(request: Request) -> dict[str, object]:
    user = _required_user(request)
    count = request.app.state.submission_store.delete_user_data(user.username)
    return {"success": True, "deleted": count > 0, "deletedSubmissions": count}


@router.get("/settings/account")
def settings_account(request: Request) -> dict[str, object]:
    user = _required_user(request)
    return {"user": {"username": user.username, "avatarUrl": user.avatar_url}}


@router.get("/settings/tokens")
def settings_tokens(request: Request) -> dict[str, object]:
    _required_user(request)
    return {"tokens": []}


@router.post("/settings/tokens")
def create_settings_token(request: Request) -> dict[str, object]:
    user = _required_user(request)
    token = request.app.state.auth_service.create_token_for_user(user)
    return {"token": {"token": token, "username": user.username}}


@router.get("/settings/tokens/{token_id}")
@router.delete("/settings/tokens/{token_id}")
def settings_token(token_id: str, request: Request) -> dict[str, object]:
    _required_user(request)
    raise HTTPException(status_code=404, detail="Token not found")


@router.get("/settings/devices/{device_id}")
@router.delete("/settings/devices/{device_id}")
def settings_device(device_id: str, request: Request) -> dict[str, object]:
    _required_user(request)
    raise HTTPException(status_code=404, detail="Device not found")


@router.get("/groups")
def list_groups(request: Request, my: bool = False) -> dict[str, object]:
    user = _user(request)
    if my and user is None:
        raise HTTPException(status_code=401, detail="Not authenticated")
    return {
        "groups": [
            group_json(group)
            for group in request.app.state.group_service.list_groups(user)
            if not my or (user is not None and user.username in group.members)
        ]
    }


@router.post("/groups", status_code=201)
async def create_group(request: Request) -> dict[str, object]:
    user = _required_user(request)
    body = await request.json()
    name = body.get("name", "").strip() if isinstance(body, dict) else ""
    if not name or len(name) > 100:
        raise HTTPException(status_code=400, detail="Group name is required")
    group = request.app.state.group_service.create(name, body.get("description"), body.get("isPublic", True), user)
    return group_json(group)


@router.get("/groups/{slug}")
def get_group(slug: str, request: Request) -> dict[str, object]:
    group = request.app.state.group_service.get(slug)
    if group is None:
        raise HTTPException(status_code=404, detail="Group not found")
    return _group_payload(group, request)


@router.get("/groups/{slug}/members")
def group_members(slug: str, request: Request) -> dict[str, object]:
    return {"members": get_group(slug, request)["members"]}


@router.get("/groups/{slug}/leaderboard")
def group_leaderboard(slug: str, request: Request) -> dict[str, object]:
    return {"entries": get_group(slug, request)["leaderboard"]}


@router.post("/groups/{slug}/leave")
def leave_group(slug: str, request: Request) -> dict[str, bool]:
    group = request.app.state.group_service.get(slug)
    if group is None or not request.app.state.group_service.leave(group, _required_user(request)):
        raise HTTPException(status_code=400, detail="Unable to leave group")
    return {"success": True}


@router.post("/groups/{slug}/invite")
async def invite_group(slug: str, request: Request) -> dict[str, str]:
    group = request.app.state.group_service.get(slug)
    user = _required_user(request)
    if group is None or group.owner.username != user.username:
        raise HTTPException(status_code=404, detail="Group not found")
    body = await request.json()
    invitee = str(body.get("username", "")).strip() if isinstance(body, dict) else ""
    if not invitee:
        raise HTTPException(status_code=400, detail="Username is required")
    return {"token": request.app.state.group_service.invite(group, UserIdentity(username=invitee))}


@router.post("/groups/{slug}/transfer-ownership")
async def transfer_group_ownership(slug: str, request: Request) -> dict[str, bool]:
    group = request.app.state.group_service.get(slug)
    user = _required_user(request)
    body = await request.json()
    username = str(body.get("username", "")).strip() if isinstance(body, dict) else ""
    if (
        group is None
        or group.owner.username != user.username
        or not request.app.state.group_service.set_role(group, username, "owner")
    ):
        raise HTTPException(status_code=400, detail="Unable to transfer ownership")
    group.members[user.username] = (user, "admin")
    return {"success": True}


@router.patch("/groups/{slug}/members/{user_id}/role")
async def update_group_role(slug: str, user_id: str, request: Request) -> dict[str, bool]:
    group = request.app.state.group_service.get(slug)
    user = _required_user(request)
    body = await request.json()
    role = str(body.get("role", "member")).strip() if isinstance(body, dict) else "member"
    if (
        group is None
        or group.owner.username != user.username
        or not request.app.state.group_service.set_role(group, user_id, role)
    ):
        raise HTTPException(status_code=400, detail="Unable to update member role")
    return {"success": True}


@router.post("/groups/join/{token}")
def join_group(token: str, request: Request) -> dict[str, object]:
    group = request.app.state.group_service.join_invite(token, _required_user(request))
    if group is None:
        raise HTTPException(status_code=404, detail="Invite not found")
    return group_json(group)


@router.get("/admin/moderation/candidates")
def moderation_candidates(request: Request) -> dict[str, object]:
    _required_user(request)
    return {"candidates": []}


@router.get("/admin/moderation/{username}")
def moderation_user(username: str, request: Request) -> dict[str, object]:
    _required_user(request)
    return {"username": username, "flags": []}


@router.get("/admin/reconciliation/census")
def reconciliation_census(request: Request, candidate_limit: int = Query(50, ge=1, le=500)) -> dict[str, object]:
    _required_user(request)
    return {"candidateLimit": candidate_limit, "candidates": [], "total": 0}


@router.get("/auth/github", response_model=None)
def github_login(
    request: Request, return_to: str | None = Query(None, alias="returnTo")
) -> RedirectResponse | JSONResponse:
    oauth_service = getattr(request.app.state, "oauth_service", None)
    if oauth_service is None:
        return JSONResponse(status_code=503, content={"error": "OAuth is not configured"})
    return RedirectResponse(oauth_service.begin_direct_authorization(), status_code=302)


@router.get("/auth/github/callback", response_model=None)
async def github_callback(
    request: Request, code: str | None = None, state: str | None = None
) -> RedirectResponse | JSONResponse:
    oauth_service = getattr(request.app.state, "oauth_service", None)
    if oauth_service is None:
        return JSONResponse(status_code=503, content={"error": "OAuth is not configured"})
    if code is None or state is None:
        return JSONResponse(status_code=400, content={"error": "Missing OAuth parameters"})
    try:
        _, token = await oauth_service.complete_authorization_with_token(code=code, state=state)
    except Exception as error:
        return JSONResponse(status_code=400, content={"error": str(error)})
    response = RedirectResponse("/leaderboard", status_code=302)
    response.set_cookie("auth_token", token, httponly=True, max_age=60 * 60 * 24 * 365, path="/", samesite="lax")
    return response


def _svg_response(svg: str, status: int = 200) -> Response:
    return Response(svg, status_code=status, media_type="image/svg+xml", headers={"X-Content-Type-Options": "nosniff"})


@router.get("/badge/{username}/svg")
def badge(username: str, request: Request, metric: str = "tokens") -> Response:
    if not USERNAME.fullmatch(username):
        return _svg_response("<svg xmlns='http://www.w3.org/2000/svg'><text>invalid username</text></svg>", 400)
    profile = request.app.state.user_profile_service.get_user_profile(username)
    value = (
        "not found"
        if profile is None
        else f"{metric}: {profile.total_tokens if metric == 'tokens' else profile.total_cost}"
    )
    return _svg_response(
        f"<svg xmlns='http://www.w3.org/2000/svg' width='220' height='32'><text x='8' y='21'>{escape(username)} {escape(str(value))}</text></svg>"
    )


@router.get("/embed/{username}/svg")
def embed(username: str, request: Request) -> Response:
    return badge(username, request)
