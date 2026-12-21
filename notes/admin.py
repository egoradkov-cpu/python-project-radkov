from django.contrib import admin

from .models import Folder, Note


@admin.register(Folder)
class FolderAdmin(admin.ModelAdmin):
    list_display = ("name", "owner", "created_at")
    list_filter = ("owner",)
    search_fields = ("name", "owner__username")


@admin.register(Note)
class NoteAdmin(admin.ModelAdmin):
    list_display = ("title", "owner", "folder", "is_completed", "due_at", "updated_at")
    list_filter = ("owner", "folder", "is_completed", "due_at")
    search_fields = ("title", "body")
