from datetime import datetime, timedelta

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.auth.models import User
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse_lazy
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.generic import CreateView, DeleteView, DetailView, ListView, UpdateView, View

from .forms import FolderForm, NoteForm, RegisterForm
from .models import Folder, Note


class RegisterView(CreateView):
    model = User
    form_class = RegisterForm
    template_name = "registration/register.html"
    success_url = reverse_lazy("login")

    def form_valid(self, form):
        messages.success(self.request, "Аккаунт создан. Теперь можно войти.")
        return super().form_valid(form)


class NoteListView(LoginRequiredMixin, ListView):
    model = Note
    template_name = "notes/note_list.html"
    context_object_name = "notes"
    paginate_by = 5

    def get_queryset(self):
        queryset = Note.objects.filter(owner=self.request.user).select_related("folder")
        self.query = self.request.GET.get("q", "").strip()
        self.folder_key = self.request.GET.get("folder", "").strip()
        self.selected_folder = None

        if self.query:
            queryset = queryset.filter(
                Q(title__icontains=self.query) | Q(body__icontains=self.query)
            )
        if self.folder_key == "none":
            queryset = queryset.filter(folder__isnull=True)
        elif self.folder_key.isdigit():
            self.selected_folder = get_object_or_404(
                Folder,
                pk=self.folder_key,
                owner=self.request.user,
            )
            queryset = queryset.filter(folder=self.selected_folder)
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        user_notes = Note.objects.filter(owner=self.request.user)
        now = timezone.now()
        today = timezone.localdate()
        day_start = timezone.make_aware(datetime.combine(today, datetime.min.time()))
        day_end = day_start + timedelta(days=1)
        params = self.request.GET.copy()
        params.pop("page", None)
        reminders = user_notes.filter(
            is_completed=False,
            due_at__isnull=False,
        ).order_by("due_at")

        context.update(
            query=self.query,
            query_string=params.urlencode(),
            folder_key=self.folder_key,
            selected_folder=self.selected_folder,
            folders=Folder.objects.filter(owner=self.request.user).annotate(
                note_count=Count("notes")
            ),
            all_notes_count=user_notes.count(),
            unfiled_count=user_notes.filter(folder__isnull=True).count(),
            overdue_count=user_notes.filter(
                is_completed=False,
                due_at__lt=now,
            ).count(),
            today_count=user_notes.filter(
                is_completed=False,
                due_at__gte=day_start,
                due_at__lt=day_end,
            ).count(),
            due_reminders=[
                {
                    "id": note.pk,
                    "title": note.title,
                    "url": note.get_absolute_url(),
                    "due_at": note.due_at.isoformat(),
                }
                for note in reminders
            ],
        )
        if self.selected_folder:
            context["page_heading"] = self.selected_folder.name
        elif self.folder_key == "none":
            context["page_heading"] = "Без папки"
        elif self.query:
            context["page_heading"] = "Результаты поиска"
        else:
            context["page_heading"] = "Все заметки"
        return context


class OwnerNoteMixin(LoginRequiredMixin):
    model = Note

    def get_queryset(self):
        return Note.objects.filter(owner=self.request.user).select_related("folder")


class UserNoteFormMixin:
    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["user"] = self.request.user
        return kwargs


class NoteDetailView(OwnerNoteMixin, DetailView):
    template_name = "notes/note_detail.html"
    context_object_name = "note"


class NoteCreateView(LoginRequiredMixin, UserNoteFormMixin, CreateView):
    model = Note
    form_class = NoteForm
    template_name = "notes/note_form.html"
    success_url = reverse_lazy("note_list")

    def form_valid(self, form):
        form.instance.owner = self.request.user
        return super().form_valid(form)


class NoteUpdateView(OwnerNoteMixin, UserNoteFormMixin, UpdateView):
    form_class = NoteForm
    template_name = "notes/note_form.html"
    success_url = reverse_lazy("note_list")

    def form_valid(self, form):
        messages.success(self.request, "Изменения сохранены")
        return super().form_valid(form)


class NoteDeleteView(OwnerNoteMixin, DeleteView):
    template_name = "notes/note_confirm_delete.html"
    success_url = reverse_lazy("note_list")
    context_object_name = "note"

    def form_valid(self, form):
        messages.success(self.request, "Заметка удалена")
        return super().form_valid(form)


class NoteToggleCompleteView(LoginRequiredMixin, View):
    def post(self, request, pk):
        note = get_object_or_404(Note, pk=pk, owner=request.user)
        note.is_completed = not note.is_completed
        note.save(update_fields=["is_completed", "updated_at"])

        next_url = request.POST.get("next", "")
        if next_url and url_has_allowed_host_and_scheme(
            next_url,
            allowed_hosts={request.get_host()},
            require_https=request.is_secure(),
        ):
            return redirect(next_url)
        return redirect("note_list")


class OwnerFolderMixin(LoginRequiredMixin):
    model = Folder

    def get_queryset(self):
        return Folder.objects.filter(owner=self.request.user)


class FolderCreateView(LoginRequiredMixin, CreateView):
    model = Folder
    form_class = FolderForm
    template_name = "notes/folder_form.html"

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["user"] = self.request.user
        return kwargs

    def form_valid(self, form):
        form.instance.owner = self.request.user
        messages.success(self.request, "Папка создана")
        return super().form_valid(form)

    def get_success_url(self):
        return self.object.get_absolute_url()


class FolderUpdateView(OwnerFolderMixin, UpdateView):
    form_class = FolderForm
    template_name = "notes/folder_form.html"
    context_object_name = "folder"

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["user"] = self.request.user
        return kwargs

    def form_valid(self, form):
        messages.success(self.request, "Название папки изменено")
        return super().form_valid(form)

    def get_success_url(self):
        return self.object.get_absolute_url()


class FolderDeleteView(OwnerFolderMixin, DeleteView):
    template_name = "notes/folder_confirm_delete.html"
    success_url = reverse_lazy("note_list")
    context_object_name = "folder"

    def form_valid(self, form):
        messages.success(self.request, "Папка удалена. Заметки сохранены в разделе «Без папки»")
        return super().form_valid(form)
