from django.urls import path

from .views import (
    NoteCreateView,
    NoteDeleteView,
    NoteDetailView,
    NoteListView,
    NoteUpdateView,
)

urlpatterns = [
    path("", NoteListView.as_view(), name="note_list"),
    path("notes/new/", NoteCreateView.as_view(), name="note_create"),
    path("notes/<int:pk>/", NoteDetailView.as_view(), name="note_detail"),
    path("notes/<int:pk>/edit/", NoteUpdateView.as_view(), name="note_update"),
    path("notes/<int:pk>/delete/", NoteDeleteView.as_view(), name="note_delete"),
]
