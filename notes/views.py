from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.auth.models import User
from django.db.models import Q
from django.urls import reverse_lazy
from django.views.generic import CreateView, DeleteView, DetailView, ListView, UpdateView

from .forms import NoteForm, RegisterForm
from .models import Note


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
        queryset = Note.objects.filter(owner=self.request.user)
        query = self.request.GET.get("q", "").strip()
        if query:
            queryset = queryset.filter(Q(title__icontains=query) | Q(body__icontains=query))
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["query"] = self.request.GET.get("q", "").strip()
        return context


class OwnerNoteMixin(LoginRequiredMixin):
    model = Note

    def get_queryset(self):
        return Note.objects.filter(owner=self.request.user)


class NoteDetailView(OwnerNoteMixin, DetailView):
    template_name = "notes/note_detail.html"
    context_object_name = "note"


class NoteCreateView(LoginRequiredMixin, CreateView):
    model = Note
    form_class = NoteForm
    template_name = "notes/note_form.html"
    success_url = reverse_lazy("note_list")

    def form_valid(self, form):
        form.instance.owner = self.request.user
        messages.success(self.request, "Заметка создана.")
        return super().form_valid(form)


class NoteUpdateView(OwnerNoteMixin, UpdateView):
    form_class = NoteForm
    template_name = "notes/note_form.html"
    success_url = reverse_lazy("note_list")

    def form_valid(self, form):
        messages.success(self.request, "Изменения сохранены.")
        return super().form_valid(form)


class NoteDeleteView(OwnerNoteMixin, DeleteView):
    template_name = "notes/note_confirm_delete.html"
    success_url = reverse_lazy("note_list")
    context_object_name = "note"

    def form_valid(self, form):
        messages.success(self.request, "Заметка удалена.")
        return super().form_valid(form)
