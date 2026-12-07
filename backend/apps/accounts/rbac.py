"""Role-based access control. Permissions are plain strings stored per Role (editable by admins)."""
from __future__ import annotations

PERMISSIONS = {
    "view_analytics": "View dashboards and analytics",
    "view_jobs": "Search and view jobs",
    "import_data": "Upload and import job files",
    "edit_jobs": "Correct job extractions and categories",
    "manage_taxonomy": "Manage skills, aliases, categories, qualifications",
    "generate_reports": "Generate PDF/CSV reports",
    "skill_gap_self": "Run skill gap analysis for yourself",
    "skill_gap_assigned": "Skill gap for assigned students",
    "skill_gap_org": "Skill gap for students in own organization",
    "skill_gap_all": "Skill gap for any student",
    "manage_settings": "Change application settings",
    "manage_online": "Configure and enable online mode/providers",
    "run_collection": "Run online job collection",
    "manage_users": "Manage users and roles",
    "view_org_users": "View users in own organization",
    "view_audit": "View audit log",
    "run_nlp": "Run NLP processing and evaluation",
    "manage_backups": "Create and restore backups",
}

ALL = set(PERMISSIONS)

DEFAULT_ROLES = {
    "admin": {"name": "Administrator", "permissions": sorted(ALL)},
    "counselor": {"name": "Career Counselor", "permissions": sorted({
        "view_analytics", "view_jobs", "import_data", "generate_reports",
        "skill_gap_self", "skill_gap_assigned"})},
    "university": {"name": "University", "permissions": sorted({
        "view_analytics", "view_jobs", "import_data", "generate_reports",
        "skill_gap_self", "skill_gap_org", "view_org_users"})},
    "student": {"name": "Student", "permissions": sorted({
        "view_analytics", "view_jobs", "skill_gap_self", "generate_reports"})},
}


def user_permissions(user) -> set[str]:
    if not user or not user.is_authenticated or not user.is_active:
        return set()
    if user.is_superuser:
        return set(ALL)
    role = getattr(user, "role", None)
    return set(role.permissions or []) & ALL if role else set()


def has_perm(user, perm: str) -> bool:
    return perm in user_permissions(user)


def can_view_student(viewer, student) -> bool:
    if viewer.pk == student.pk:
        return has_perm(viewer, "skill_gap_self")
    perms = user_permissions(viewer)
    if "skill_gap_all" in perms:
        return True
    if "skill_gap_org" in perms and viewer.organization_id and viewer.organization_id == student.organization_id:
        return True
    if "skill_gap_assigned" in perms and student.counselors.filter(pk=viewer.pk).exists():
        return True
    return False
