from django.contrib import admin
from django.utils.html import format_html

from .models import Interest, Photo, Profile


@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = ["first_name", "user", "gender", "looking_for", "city", "created_at"]
    list_filter = ["gender", "interested_in", "looking_for"]
    search_fields = ["first_name", "user__email", "user__phone", "city"]
    filter_horizontal = ["interests"]
    readonly_fields = ["created_at", "updated_at"]


@admin.register(Interest)
class InterestAdmin(admin.ModelAdmin):
    list_display = ["name", "emoji"]
    search_fields = ["name"]


@admin.register(Photo)
class PhotoAdmin(admin.ModelAdmin):
    list_display = ["user", "position", "preview", "created_at"]
    readonly_fields = ["preview", "created_at"]

    def preview(self, photo):
        return format_html('<img src="{}" style="height:60px;border-radius:6px">', photo.image.url) if photo.image else ""
