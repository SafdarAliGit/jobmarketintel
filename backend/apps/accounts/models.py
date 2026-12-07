from django.contrib.auth.models import AbstractUser
from django.db import models


class Organization(models.Model):
    KIND = [("university", "University"), ("company", "Company"), ("other", "Other")]
    name = models.CharField(max_length=200, unique=True)
    kind = models.CharField(max_length=20, choices=KIND, default="university")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.name


class Role(models.Model):
    code = models.SlugField(max_length=40, unique=True)
    name = models.CharField(max_length=100)
    description = models.TextField(blank=True)
    permissions = models.JSONField(default=list, blank=True)
    is_system = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.name


class User(AbstractUser):
    role = models.ForeignKey(Role, null=True, blank=True, on_delete=models.PROTECT, related_name="users")
    organization = models.ForeignKey(Organization, null=True, blank=True, on_delete=models.SET_NULL,
                                     related_name="members")
    counselors = models.ManyToManyField("self", symmetrical=False, blank=True, related_name="assigned_students")
    failed_logins = models.PositiveSmallIntegerField(default=0)
    locked_until = models.DateTimeField(null=True, blank=True)

    @property
    def role_code(self):
        return "admin" if self.is_superuser and not self.role_id else (self.role.code if self.role_id else "")


class StudentSkill(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="student_skills")
    skill = models.ForeignKey("jobs.Skill", on_delete=models.CASCADE, related_name="student_skills")
    proficiency = models.PositiveSmallIntegerField(default=3)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["user", "skill"], name="uniq_student_skill"),
                       models.CheckConstraint(condition=models.Q(proficiency__gte=1, proficiency__lte=5),
                                              name="proficiency_1_5")]
