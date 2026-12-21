from django.urls import path

from .views import (
    FolderCreateView,
    FolderDeleteView,
    FolderUpdateView,
    NoteCreateView,
    NoteDeleteView,
    NoteDetailView,
    NoteListView,
    NoteToggleCompleteView,
    NoteUpdateView,
)

urlpatterns = [
    path("", NoteListView.as_view(), name="note_list"),
    path("notes/new/", NoteCreateView.as_view(), name="note_create"),
    path("notes/<int:pk>/", NoteDetailView.as_view(), name="note_detail"),
    path("notes/<int:pk>/edit/", NoteUpdateView.as_view(), name="note_update"),
    path("notes/<int:pk>/delete/", NoteDeleteView.as_view(), name="note_delete"),
    path(
        "notes/<int:pk>/toggle-complete/",
        NoteToggleCompleteView.as_view(),
        name="note_toggle_complete",
    ),
    path("folders/new/", FolderCreateView.as_view(), name="folder_create"),
    path("folders/<int:pk>/edit/", FolderUpdateView.as_view(), name="folder_update"),
    path("folders/<int:pk>/delete/", FolderDeleteView.as_view(), name="folder_delete"),
]
