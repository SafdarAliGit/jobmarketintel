from datetime import timedelta

from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db.models import Q
from django.middleware.csrf import get_token
from django.utils import timezone
from ninja import Router, Schema
from ninja.errors import HttpError

from ..core.api_utils import auth, check_csrf, paginate, require
from ..core.audit import audit
from ..jobs.models import Skill
from .models import Organization, Role, StudentSkill, User
from .rbac import PERMISSIONS, can_view_student, has_perm, user_permissions

router = Router(tags=["auth & users"])
_ip_failures: dict[str, list] = {}
MAX_FAILS, WINDOW = 5, timedelta(minutes=15)


def user_dict(u: User, detail=False):
    d = {"id": u.id, "username": u.username, "first_name": u.first_name, "last_name": u.last_name,
         "email": u.email, "role": u.role.code if u.role_id else ("admin" if u.is_superuser else ""),
         "role_name": u.role.name if u.role_id else "", "organization": u.organization.name if u.organization_id else None,
         "organization_id": u.organization_id, "is_active": u.is_active,
         "last_login": u.last_login.isoformat() if u.last_login else None}
    if detail:
        d["permissions"] = sorted(user_permissions(u))
        d["counselor_ids"] = list(u.counselors.values_list("id", flat=True))
    return d


class LoginIn(Schema):
    username: str
    password: str


@router.get("/auth/csrf", auth=None)
def csrf(request):
    return {"csrftoken": get_token(request)}


@router.post("/auth/login", auth=None)
def do_login(request, data: LoginIn):
    check_csrf(request)
    ip = request.META.get("REMOTE_ADDR", "")
    now = timezone.now()
    fails = [t for t in _ip_failures.get(ip, []) if now - t < WINDOW]
    _ip_failures[ip] = fails
    if len(fails) >= MAX_FAILS * 3:
        raise HttpError(429, "too many failed attempts from this address; try again later")
    u = User.objects.filter(username=data.username).first()
    if u and u.locked_until and u.locked_until > now:
        raise HttpError(429, "account temporarily locked after repeated failures")
    user = authenticate(request, username=data.username, password=data.password)
    if user is None:
        _ip_failures[ip].append(now)
        if u:
            u.failed_logins += 1
            if u.failed_logins >= MAX_FAILS:
                u.locked_until, u.failed_logins = now + WINDOW, 0
            u.save(update_fields=["failed_logins", "locked_until"])
        audit(request, "auth.login_failed", changes={"username": data.username[:150]})
        raise HttpError(401, "invalid username or password")
    login(request, user)
    User.objects.filter(pk=user.pk).update(failed_logins=0, locked_until=None)
    audit(request, "auth.login", user)
    return user_dict(user, detail=True)


@router.post("/auth/logout", auth=auth)
def do_logout(request):
    audit(request, "auth.logout", request.user)
    logout(request)
    return {"ok": True}


@router.get("/auth/me", auth=auth)
def me(request):
    return user_dict(request.user, detail=True)


class PasswordIn(Schema):
    current_password: str
    new_password: str


@router.post("/auth/password", auth=auth)
def change_password(request, data: PasswordIn):
    u = request.user
    if not u.check_password(data.current_password):
        raise HttpError(400, "current password is incorrect")
    try:
        validate_password(data.new_password, u)
    except ValidationError as exc:
        raise HttpError(400, " ".join(exc.messages)) from exc
    u.set_password(data.new_password)
    u.save()
    login(request, u)
    audit(request, "auth.password_changed", u)
    return {"ok": True}


# ------------------------------------------------------------- users (admin)
class UserIn(Schema):
    username: str
    email: str = ""
    first_name: str = ""
    last_name: str = ""
    role: str
    organization_id: int | None = None
    password: str | None = None
    is_active: bool = True
    counselor_ids: list[int] = []


@router.get("/users", auth=auth)
def list_users(request, q: str = "", role: str = "", page: int = 1, page_size: int = 50):
    u = request.user
    if has_perm(u, "manage_users"):
        qs = User.objects.all()
    elif has_perm(u, "view_org_users") and u.organization_id:
        qs = User.objects.filter(organization_id=u.organization_id)
    elif has_perm(u, "skill_gap_assigned"):
        qs = u.assigned_students.all()
    else:
        raise HttpError(403, "permission denied")
    if q:
        qs = qs.filter(Q(username__icontains=q) | Q(email__icontains=q) | Q(first_name__icontains=q) | Q(last_name__icontains=q))
    if role:
        qs = qs.filter(role__code=role)
    res = paginate(qs.select_related("role", "organization").order_by("username"), page, page_size)
    res["items"] = [user_dict(x) for x in res["items"]]
    return res


def _apply_user(u: User, data: UserIn):
    role = Role.objects.filter(code=data.role).first()
    if role is None:
        raise HttpError(400, f"unknown role '{data.role}'")
    u.username, u.email, u.first_name, u.last_name = data.username, data.email, data.first_name, data.last_name
    u.role, u.organization_id, u.is_active = role, data.organization_id, data.is_active
    u.is_superuser = u.is_staff = role.code == "admin"
    if data.password:
        try:
            validate_password(data.password, u)
        except ValidationError as exc:
            raise HttpError(400, " ".join(exc.messages)) from exc
        u.set_password(data.password)


@router.post("/users", auth=auth)
@require("manage_users")
def create_user(request, data: UserIn):
    if User.objects.filter(username=data.username).exists():
        raise HttpError(400, "username already exists")
    if not data.password:
        raise HttpError(400, "password is required")
    u = User()
    _apply_user(u, data)
    u.save()
    u.counselors.set(User.objects.filter(id__in=data.counselor_ids, role__code="counselor"))
    audit(request, "user.create", u, {"username": u.username, "role": data.role})
    return user_dict(u, detail=True)


@router.put("/users/{uid}", auth=auth)
@require("manage_users")
def update_user(request, uid: int, data: UserIn):
    u = User.objects.get(pk=uid)
    if u.pk == request.user.pk and (data.role != "admin" or not data.is_active):
        raise HttpError(400, "you cannot remove your own administrator role or deactivate yourself")
    before = user_dict(u)
    _apply_user(u, data)
    u.save()
    u.counselors.set(User.objects.filter(id__in=data.counselor_ids, role__code="counselor"))
    audit(request, "user.update", u, {"before": before, "after": user_dict(u)})
    return user_dict(u, detail=True)


@router.delete("/users/{uid}", auth=auth)
@require("manage_users")
def delete_user(request, uid: int):
    u = User.objects.get(pk=uid)
    if u.pk == request.user.pk:
        raise HttpError(400, "you cannot delete yourself")
    u.is_active = False
    u.save(update_fields=["is_active"])
    audit(request, "user.deactivate", u)
    return {"ok": True}


# ------------------------------------------------------------- roles & orgs
@router.get("/roles", auth=auth)
def roles(request):
    return {"permissions": PERMISSIONS, "roles": [
        {"id": r.id, "code": r.code, "name": r.name, "description": r.description, "permissions": r.permissions,
         "is_system": r.is_system, "users": r.users.count()} for r in Role.objects.order_by("id")]}


class RoleIn(Schema):
    code: str
    name: str
    description: str = ""
    permissions: list[str]


@router.post("/roles", auth=auth)
@require("manage_users")
def save_role(request, data: RoleIn):
    bad = set(data.permissions) - set(PERMISSIONS)
    if bad:
        raise HttpError(400, f"unknown permissions: {', '.join(sorted(bad))}")
    role, created = Role.objects.get_or_create(code=data.code, defaults={"name": data.name})
    if role.code == "admin" and set(data.permissions) != set(PERMISSIONS):
        raise HttpError(400, "the administrator role always has all permissions")
    role.name, role.description, role.permissions = data.name, data.description, sorted(data.permissions)
    role.save()
    audit(request, "role.create" if created else "role.update", role, {"permissions": role.permissions})
    return {"ok": True, "id": role.id}


@router.get("/organizations", auth=auth)
def orgs(request):
    return [{"id": o.id, "name": o.name, "kind": o.kind, "members": o.members.count()} for o in Organization.objects.order_by("name")]


class OrgIn(Schema):
    name: str
    kind: str = "university"


@router.post("/organizations", auth=auth)
@require("manage_users")
def create_org(request, data: OrgIn):
    o, _ = Organization.objects.get_or_create(name=data.name.strip(), defaults={"kind": data.kind})
    audit(request, "organization.create", o)
    return {"id": o.id, "name": o.name}


# ------------------------------------------------------------- student skills
def _target_user(request, user_id: int | None) -> User:
    if not user_id or user_id == request.user.id:
        if not has_perm(request.user, "skill_gap_self"):
            raise HttpError(403, "permission denied")
        return request.user
    target = User.objects.filter(pk=user_id).first()
    if target is None or not can_view_student(request.user, target):
        raise HttpError(403, "you may not view this student")
    return target


@router.get("/student-skills", auth=auth)
def get_student_skills(request, user_id: int | None = None):
    u = _target_user(request, user_id)
    return {"user": user_dict(u), "skills": [{"skill_id": s.skill_id, "name": s.skill.name, "proficiency": s.proficiency}
                                             for s in StudentSkill.objects.filter(user=u).select_related("skill")]}


class StudentSkillIn(Schema):
    skill_id: int
    proficiency: int = 3


@router.put("/student-skills", auth=auth)
def set_student_skills(request, skills: list[StudentSkillIn], user_id: int | None = None):
    u = _target_user(request, user_id)
    if u.pk != request.user.pk and not has_perm(request.user, "skill_gap_all"):
        if not (has_perm(request.user, "skill_gap_assigned") or has_perm(request.user, "skill_gap_org")):
            raise HttpError(403, "permission denied")
    valid = set(Skill.objects.filter(id__in=[s.skill_id for s in skills]).values_list("id", flat=True))
    StudentSkill.objects.filter(user=u).delete()
    StudentSkill.objects.bulk_create([StudentSkill(user=u, skill_id=s.skill_id, proficiency=max(1, min(5, s.proficiency)))
                                      for s in {x.skill_id: x for x in skills}.values() if s.skill_id in valid])
    audit(request, "student_skills.update", u, {"count": len(valid)})
    return get_student_skills(request, u.pk)
