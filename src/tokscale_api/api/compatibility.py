from datetime import date, datetime
from html import escape
import re
from typing import Annotated, Any, TypedDict
import unicodedata

from fastapi import APIRouter, HTTPException, Path, Query, Request
from fastapi.responses import JSONResponse, RedirectResponse, Response

from tokscale_api.api.dependencies import require_admin
from tokscale_api.core import AuthenticationError
from tokscale_api.models.user_identity import UserIdentity
from tokscale_api.services.group_service import Group, group_json

router = APIRouter(prefix="/api", tags=["Compatibility"])
USERNAME = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?$")
UUID = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$", re.I)
DEVICE_ID = re.compile(r"^[A-Za-z0-9._:-]{1,96}$")


class _DeviceContribution(TypedDict):
    date: date
    tokens: int
    cost: float
    inputTokens: int
    outputTokens: int
    timestampMs: int | None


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


def _required_user(request: Request, *, cookie_only: bool = False) -> UserIdentity:
    user = _user(request, cookie_only=cookie_only)
    if user is None:
        raise HTTPException(status_code=401, detail="Not authenticated")
    return user


def _required_bearer_user(request: Request) -> UserIdentity:
    authorization = request.headers.get("Authorization", "")
    if not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Not authenticated")
    try:
        return request.app.state.auth_service.authenticate_token(authorization[7:])
    except AuthenticationError as error:
        raise HTTPException(status_code=401, detail="Not authenticated") from error


def _required_admin(request: Request) -> UserIdentity:
    return require_admin(request)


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
    user = _user(request)
    membership = group.members.get(user.username) if user is not None else None
    data["membership"] = {"role": membership[1]} if membership is not None else None
    return data


def _device_json(device: Any) -> dict[str, object]:
    return {
        "id": device.device_id or "legacy",
        "deviceId": device.device_id,
        "displayName": device.device_name,
        "deviceName": device.device_name,
        "totalTokens": device.total_tokens,
        "totalCost": device.total_cost,
        "submissionCount": device.submission_count,
        "lastSubmittedAt": device.last_submitted_at,
    }


@router.get("/users/{username}/devices")
def user_devices(username: Annotated[str, Path(pattern=USERNAME.pattern)], request: Request) -> dict[str, object]:
    profile = request.app.state.user_profile_service.get_user_profile(username)
    if profile is None:
        raise HTTPException(status_code=404, detail="User not found")
    return {
        "username": username,
        "devices": [
            _device_json(device) for device in request.app.state.user_profile_service.get_user_devices(username)
        ],
    }


@router.get("/users/{username}/devices/{device_id}")
def user_device(
    username: Annotated[str, Path(pattern=USERNAME.pattern)],
    device_id: Annotated[str, Path(pattern=DEVICE_ID.pattern, max_length=96)],
    request: Request,
) -> dict[str, object]:
    profile = request.app.state.user_profile_service.get_user_profile(username)
    payloads = request.app.state.submission_store.get_device_payloads(username, device_id)
    if profile is None or not payloads:
        raise HTTPException(status_code=404, detail="Device not found")
    contributions: dict[date, _DeviceContribution] = {}
    for payload in payloads:
        for daily in payload.contributions:
            item = contributions.setdefault(
                daily.date,
                {
                    "date": daily.date,
                    "tokens": 0,
                    "cost": 0.0,
                    "inputTokens": 0,
                    "outputTokens": 0,
                    "timestampMs": None,
                },
            )
            item["tokens"] += daily.totals.tokens
            item["cost"] += daily.totals.cost
            item["inputTokens"] += daily.token_breakdown.input
            item["outputTokens"] += daily.token_breakdown.output
            if daily.timestamp_ms is not None:
                item["timestampMs"] = daily.timestamp_ms
    ordered = [contributions[contribution_date] for contribution_date in sorted(contributions, reverse=True)]
    total_tokens = sum(int(item["tokens"]) for item in ordered)
    total_cost = sum(float(item["cost"]) for item in ordered)
    return {
        "user": {"username": username, "avatarUrl": profile.avatar_url},
        "device": {
            "id": device_id,
            "deviceKey": device_id,
            "displayName": next(
                (payload.device.name for payload in payloads if payload.device and payload.device.name),
                "Unnamed device",
            ),
        },
        "totals": {
            "totalTokens": total_tokens,
            "totalCost": total_cost,
            "inputTokens": sum(int(item["inputTokens"]) for item in ordered),
            "outputTokens": sum(int(item["outputTokens"]) for item in ordered),
            "activeDays": sum(1 for item in ordered if item["tokens"] or item["cost"]),
        },
        "contributions": [{**item, "date": item["date"].isoformat()} for item in ordered],
    }


@router.get("/users/{username}/groups")
def user_groups(username: Annotated[str, Path(pattern=USERNAME.pattern)], request: Request) -> dict[str, object]:
    user = (
        request.app.state.token_store.get_by_username(username) if hasattr(request.app.state, "token_store") else None
    )
    groups = request.app.state.group_service.list_groups(user)
    result = [group_json(group) for group in groups if username in group.members]
    names = {group["name"] for group in result}
    if user is not None:
        for group_name in user.groups:
            if group_name in names:
                continue
            names.add(group_name)
            result.append(
                {
                    "id": f"resolved:{group_name}",
                    "name": group_name,
                    "slug": group_name,
                    "description": None,
                    "avatarUrl": None,
                    "isPublic": True,
                    "timeZone": "UTC",
                    "weekStartsOn": 1,
                    "createdBy": None,
                    "createdAt": None,
                    "updatedAt": None,
                    "owner": None,
                    "memberCount": 1,
                    "source": "resolved",
                }
            )
    return {"groups": result}


@router.get("/me/stats")
def me_stats(request: Request) -> dict[str, object]:
    user = _required_bearer_user(request)
    payloads = request.app.state.submission_store.get_user_payloads(user.username)
    days: dict[date, dict[str, int | float]] = {}
    devices: dict[str, dict[str, object]] = {}
    last_submitted_at: datetime | None = None
    for payload in payloads:
        submitted_at = payload.meta.generated_at
        if last_submitted_at is None or submitted_at > last_submitted_at:
            last_submitted_at = submitted_at
        device_id = payload.device.id if payload.device is not None else "legacy"
        device = devices.setdefault(
            device_id,
            {
                "id": device_id,
                "displayName": payload.device.name if payload.device and payload.device.name else "Legacy submissions",
                "lastSubmittedAt": submitted_at,
            },
        )
        device_last_submitted_at = device["lastSubmittedAt"]
        if isinstance(device_last_submitted_at, datetime) and submitted_at > device_last_submitted_at:
            device["lastSubmittedAt"] = submitted_at
        for daily in payload.contributions:
            aggregate = days.setdefault(
                daily.date,
                {"tokens": 0, "inputTokens": 0, "outputTokens": 0, "cost": 0.0},
            )
            aggregate["tokens"] += daily.totals.tokens
            aggregate["inputTokens"] += daily.token_breakdown.input
            aggregate["outputTokens"] += daily.token_breakdown.output
            aggregate["cost"] += daily.totals.cost
    day_entries = [{"date": day.isoformat(), **totals} for day, totals in sorted(days.items())]
    total_tokens = sum(int(day["tokens"]) for day in days.values())
    total_cost = sum(float(day["cost"]) for day in days.values())
    if not payloads:
        devices = {}
    return {
        "schemaVersion": 1,
        "totalTokens": total_tokens,
        "totalCost": total_cost,
        "deviceCount": len(devices),
        "lastSubmittedAt": last_submitted_at,
        "days": day_entries,
        "devices": sorted(devices.values(), key=lambda device: str(device["id"])),
    }


@router.delete("/settings/submitted-data")
def delete_submitted_data(request: Request) -> dict[str, object]:
    user = _required_user(request)
    count = request.app.state.submission_store.delete_user_data(user.username)
    return {"success": True, "deleted": count > 0, "deletedSubmissions": count}


@router.get("/settings/account")
def settings_account(request: Request) -> dict[str, object]:
    user = _required_user(request)
    return {
        "user": {
            "username": user.username,
            "displayName": user.display_name,
            "avatarUrl": user.avatar_url,
        }
    }


@router.delete("/settings/account")
def delete_account(request: Request, response: Response) -> dict[str, bool]:
    user = _required_user(request, cookie_only=True)
    request.app.state.submission_store.delete_user_data(user.username)
    request.app.state.token_store.delete_for_user(user.username)
    response.delete_cookie(key="auth_token", path="/", samesite="lax")
    return {"success": True, "deleted": True}


@router.get("/settings/tokens")
def settings_tokens(request: Request) -> dict[str, object]:
    user = _required_user(request, cookie_only=True)
    return {"tokens": request.app.state.auth_service.list_tokens_for_user(user.username)}


@router.post("/settings/tokens", status_code=201)
async def create_settings_token(request: Request) -> dict[str, object]:
    user = _required_user(request, cookie_only=True)
    body = await request.json() if request.headers.get("content-type", "").startswith("application/json") else {}
    name = body.get("name") if isinstance(body, dict) else None
    name = name.strip()[:100] if isinstance(name, str) else ""
    token_name = name or "CI token"
    auth_service = request.app.state.auth_service
    token = auth_service.create_token_for_user(user, token_name)
    metadata = auth_service.get_token_metadata(token)
    if metadata is None:
        raise HTTPException(status_code=500, detail="Failed to create token")
    return {"token": {**metadata, "token": token}}


@router.delete("/settings/tokens/{token_id}")
def settings_token(token_id: Annotated[str, Path(pattern=UUID.pattern)], request: Request) -> dict[str, object]:
    user = _required_user(request, cookie_only=True)
    if not request.app.state.auth_service.revoke_token_for_user(user.username, token_id):
        raise HTTPException(status_code=404, detail="Token not found")
    return {"success": True}


@router.patch("/settings/devices/{device_id}")
async def settings_device(
    device_id: Annotated[str, Path(pattern=DEVICE_ID.pattern, max_length=96)], request: Request
) -> dict[str, object]:
    user = _required_user(request, cookie_only=True)
    try:
        body = await request.json()
    except ValueError as error:
        raise HTTPException(status_code=400, detail="Invalid JSON body") from error
    if (
        not isinstance(body, dict)
        or "name" not in body
        or (body["name"] is not None and not isinstance(body["name"], str))
    ):
        raise HTTPException(status_code=400, detail="Invalid request body")
    raw_name = body["name"]
    name = raw_name.strip() or None if isinstance(raw_name, str) else None
    if name is not None and (
        len(name) > 120 or any(unicodedata.category(character).startswith("C") for character in name)
    ):
        raise HTTPException(status_code=400, detail="Invalid device name")
    if not request.app.state.submission_store.rename_device(user.username, device_id, name):
        raise HTTPException(status_code=404, detail="Device not found")
    return {"success": True, "device": {"id": device_id, "deviceKey": device_id, "displayName": name}}


@router.get("/groups")
def list_groups(
    request: Request,
    my: bool = False,
    page: Annotated[int, Query(ge=1)] = 1,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
) -> dict[str, object]:
    user = _user(request)
    if my and user is None:
        raise HTTPException(status_code=401, detail="Not authenticated")
    page_number = page
    page_limit = limit
    groups = request.app.state.group_service.list_groups(user)
    if my and user is not None:
        groups = [group for group in groups if user.username in group.members]
    total = len(groups)
    offset = (page_number - 1) * page_limit
    page_groups = groups[offset : offset + page_limit]
    return {
        "groups": [
            {**group_json(group), "role": group.members[user.username][1]}
            if user is not None and user.username in group.members
            else group_json(group)
            for group in page_groups
        ],
        "pagination": {
            "page": page_number,
            "limit": page_limit,
            "total": total,
            "totalPages": (total + page_limit - 1) // page_limit,
            "hasNext": offset + len(page_groups) < total,
            "hasPrev": page_number > 1,
        },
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
    user = _user(request)
    if not group.is_public and (user is None or user.username not in group.members):
        raise HTTPException(status_code=404, detail="Group not found")
    return _group_payload(group, request)


@router.patch("/groups/{slug}")
async def update_group(slug: str, request: Request) -> dict[str, object]:
    user = _required_user(request, cookie_only=True)
    group = request.app.state.group_service.get(slug)
    if group is None:
        raise HTTPException(status_code=404, detail="Group not found")
    membership = group.members.get(user.username)
    if membership is None or membership[1] == "member":
        raise HTTPException(status_code=403, detail="Forbidden")
    try:
        body = await request.json()
    except ValueError as error:
        raise HTTPException(status_code=400, detail="Invalid JSON body") from error
    if not isinstance(body, dict):
        raise HTTPException(status_code=400, detail="Invalid JSON body")
    name = body.get("name", group.name)
    description = body.get("description", group.description)
    is_public = body.get("isPublic", group.is_public)
    if not isinstance(name, str) or not name.strip() or len(name.strip()) > 100:
        raise HTTPException(status_code=400, detail="Group name is invalid")
    if description is not None and not isinstance(description, str):
        raise HTTPException(status_code=400, detail="Description must be a string or null")
    if not isinstance(is_public, bool):
        raise HTTPException(status_code=400, detail="isPublic must be a boolean")
    updated = request.app.state.group_service.update(group, name.strip(), description, is_public)
    if updated is None:
        raise HTTPException(status_code=404, detail="Group not found")
    return group_json(updated)


@router.delete("/groups/{slug}")
def delete_group(slug: str, request: Request) -> dict[str, bool]:
    user = _required_user(request, cookie_only=True)
    group = request.app.state.group_service.get(slug)
    if group is None:
        raise HTTPException(status_code=404, detail="Group not found")
    if group.owner.username != user.username:
        raise HTTPException(status_code=403, detail="Only the owner can delete this group")
    if not request.app.state.group_service.delete(group):
        raise HTTPException(status_code=404, detail="Group not found")
    return {"success": True}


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
    _required_admin(request)
    candidates = [
        {"username": username, "reason": "Recent activity requires review"}
        for username in request.app.state.submission_store.get_all_usernames()
    ]
    return {"candidates": candidates}


@router.get("/admin/moderation/{username}")
def moderation_user(username: Annotated[str, Path(pattern=USERNAME.pattern)], request: Request) -> dict[str, object]:
    _required_admin(request)
    profile = request.app.state.user_profile_service.get_user_profile(username)
    if profile is None:
        raise HTTPException(status_code=404, detail="User not found")
    moderation = request.app.state.moderation_state.get(username, {"leaderboardHidden": False, "history": []})
    return {
        "user": {"username": username, "leaderboardHidden": moderation["leaderboardHidden"]},
        "history": moderation["history"],
    }


@router.post("/admin/moderation/{username}")
async def apply_moderation(
    username: Annotated[str, Path(pattern=USERNAME.pattern)], request: Request
) -> dict[str, object]:
    actor = _required_admin(request)
    profile = request.app.state.user_profile_service.get_user_profile(username)
    if profile is None:
        raise HTTPException(status_code=404, detail="User not found")
    try:
        body = await request.json()
    except ValueError as error:
        raise HTTPException(status_code=400, detail="Invalid JSON body") from error
    if not isinstance(body, dict) or body.get("action") not in {
        "hide",
        "unhide",
        "hide_leaderboard",
        "unhide_leaderboard",
    }:
        raise HTTPException(status_code=400, detail="Invalid moderation action")
    reason = body.get("reason")
    if not isinstance(reason, str) or not reason.strip() or len(reason.strip()) > 500:
        raise HTTPException(status_code=400, detail="A reason is required")
    hidden = body["action"] in {"hide", "hide_leaderboard"}
    moderation = request.app.state.moderation_state.setdefault(username, {"leaderboardHidden": False, "history": []})
    changed = moderation["leaderboardHidden"] != hidden
    moderation["leaderboardHidden"] = hidden
    moderation["history"].append({"action": body["action"], "reason": reason.strip(), "actorUsername": actor.username})
    return {"username": username, "leaderboardHidden": hidden, "changed": changed}


@router.get("/admin/reconciliation/census")
def reconciliation_census(
    request: Request, candidate_limit: Annotated[int, Query(ge=1, le=500)] = 50
) -> dict[str, object]:
    _required_admin(request)
    usernames = request.app.state.submission_store.get_all_usernames()
    return {
        "candidateLimit": candidate_limit,
        "candidates": [{"username": username} for username in usernames[:candidate_limit]],
        "total": len(usernames),
    }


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


def _svg_response(svg: str, status: int = 200, headers: dict[str, str] | None = None) -> Response:
    response_headers = {"X-Content-Type-Options": "nosniff"}
    if headers is not None:
        response_headers.update(headers)
    return Response(svg, status_code=status, media_type="image/svg+xml", headers=response_headers)


@router.get("/badge/{username}/svg")
def badge(
    username: Annotated[str, Path(pattern=USERNAME.pattern)],
    request: Request,
    metric: str = "tokens",
    style: str = "flat",
    sort: str = "tokens",
    compact: bool = False,
    label: str | None = None,
    color: str | None = None,
) -> Response:
    if not USERNAME.fullmatch(username):
        return _svg_response("<svg xmlns='http://www.w3.org/2000/svg'><text>invalid username</text></svg>", 400)
    profile = request.app.state.user_profile_service.get_user_profile(username)
    normalized_metric = metric if metric in {"tokens", "cost", "rank"} else "tokens"
    value = (
        "not found"
        if profile is None
        else f"{normalized_metric}: {profile.total_tokens if normalized_metric == 'tokens' else profile.total_cost}"
    )
    prefix = escape(label or username)
    suffix = " square" if style == "flat-square" else ""
    compact_suffix = " compact" if compact else ""
    svg = f"<svg xmlns='http://www.w3.org/2000/svg' width='260' height='32'><text x='8' y='21'>{prefix}{suffix}{compact_suffix} {escape(str(value))}</text></svg>"
    return _svg_response(
        svg,
        headers={
            "Cache-Control": "public, max-age=0, s-maxage=60, stale-while-revalidate=300",
            "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline';",
        },
    )


@router.get("/embed/{username}/svg")
def embed(
    username: Annotated[str, Path(pattern=USERNAME.pattern)],
    request: Request,
    template: str = "classic",
    theme: str = "dark",
    period: str = "all",
    sort: str = "tokens",
    compact: bool = False,
    graph: bool = False,
    view: str = "2d",
) -> Response:
    profile = request.app.state.user_profile_service.get_user_profile(
        username, period=period if period in {"all", "month", "week", "this-month", "last-month"} else "all"
    )
    if profile is None:
        return _svg_response(
            f"<svg xmlns='http://www.w3.org/2000/svg'><text>{escape(username)} not found</text></svg>",
            headers={"Cache-Control": "public, max-age=0, s-maxage=60"},
        )
    details = f"{template} {theme} {sort}"
    if compact:
        details += " compact"
    if graph:
        details += " graph"
    if view == "3d":
        details += " 3d"
    svg = f"<svg xmlns='http://www.w3.org/2000/svg' width='420' height='96'><text x='12' y='24'>{escape(username)}</text><text x='12' y='48'>{escape(details)}</text><text x='12' y='72'>{profile.total_tokens} tokens / {profile.total_cost} cost</text></svg>"
    return _svg_response(
        svg,
        headers={
            "Cache-Control": "public, max-age=0, s-maxage=60, stale-while-revalidate=300",
            "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline';",
        },
    )
