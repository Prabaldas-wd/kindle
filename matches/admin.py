from django.contrib import admin

from .models import Match, Swipe


@admin.register(Swipe)
class SwipeAdmin(admin.ModelAdmin):
    list_display = ["swiper", "target", "direction", "created_at"]
    list_filter = ["direction"]


@admin.register(Match)
class MatchAdmin(admin.ModelAdmin):
    list_display = ["user_a", "user_b", "created_at"]
