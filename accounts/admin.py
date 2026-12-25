from django.contrib import admin
from .models import User

# Register your models here.
@admin.register(User)
class UserAdmin(admin.ModelAdmin):
    list_display = ["email", "phone", "is_active", "date_joined", "date_of_birth"]
    search_fields = ["email", "phone"]
