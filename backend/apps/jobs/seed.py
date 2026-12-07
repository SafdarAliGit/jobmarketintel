"""Idempotent seeding of reference vocabularies (never job data)."""
from django.db import transaction
from django.utils.text import slugify

from database.seeds import load_categories, load_qualifications, load_taxonomy

from ..accounts.models import Role
from ..accounts.rbac import DEFAULT_ROLES
from ..core.models import AppSettings
from .models import Category, Qualification, Skill, SkillAlias, Source


@transaction.atomic
def seed_reference(update_permissions: bool = False) -> dict:
    stats = {"roles": 0, "categories": 0, "skills": 0, "aliases": 0, "qualifications": 0}
    for code, d in DEFAULT_ROLES.items():
        role, created = Role.objects.get_or_create(code=code, defaults={
            "name": d["name"], "permissions": d["permissions"], "is_system": True})
        if created:
            stats["roles"] += 1
        elif update_permissions:
            role.permissions = d["permissions"]
            role.save(update_fields=["permissions"])
    AppSettings.get()
    Source.objects.get_or_create(name="Manual entry", defaults={"kind": "manual"})

    cats = {}
    for c in load_categories():
        obj, created = Category.objects.get_or_create(slug=c["slug"], defaults={
            "name": c["name"], "is_target": c.get("is_target", False), "keywords": c.get("keywords", []),
            "title_keywords": c.get("title_keywords", [])})
        stats["categories"] += int(created)
        cats[c["slug"]] = obj

    existing_alias = set(SkillAlias.objects.values_list("alias_key", flat=True))
    for item in load_taxonomy():
        skill, created = Skill.objects.get_or_create(name=item["name"], defaults={
            "slug": slugify(item["name"].replace("+", "plus").replace("#", "sharp").replace(".", "dot"))
            or slugify(item["name"]) or item["name"].lower(),
            "kind": item["kind"], "category": cats.get(item["category"])})
        stats["skills"] += int(created)
        for a in item["aliases"]:
            key = a["alias"].casefold().strip()
            if key in existing_alias:
                continue
            SkillAlias.objects.create(skill=skill, alias=a["alias"], case_sensitive=a["case_sensitive"],
                                      ambiguous=a["ambiguous"])
            existing_alias.add(key)
            stats["aliases"] += 1

    q = load_qualifications()
    for d in q.get("degrees", []):
        _, c = Qualification.objects.get_or_create(name=d["name"], defaults={
            "kind": "degree", "level": d.get("level", "n/a"), "aliases": d.get("aliases", [])})
        stats["qualifications"] += int(c)
    for d in q.get("certifications", []):
        _, c = Qualification.objects.get_or_create(name=d["name"], defaults={
            "kind": "certification", "aliases": d.get("aliases", [])})
        stats["qualifications"] += int(c)
    return stats
