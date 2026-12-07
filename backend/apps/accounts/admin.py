from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import Organization, Role, StudentSkill, User


@admin.register(User)
class JMIUserAdmin(UserAdmin):
    list_display = ("username", "email", "role", "organization", "is_active", "last_login")
    list_filter = ("role", "organization", "is_active")
    fieldsets = UserAdmin.fieldsets + (("JMI", {"fields": ("role", "organization", "counselors")}),)
    filter_horizontal = ("counselors", "groups", "user_permissions")


@admin.register(Role)
class RoleAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "is_system")


admin.site.register(Organization)
admin.site.register(StudentSkill)
