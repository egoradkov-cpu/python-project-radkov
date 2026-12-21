from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User

from .models import Folder, Note


class RegisterForm(UserCreationForm):
    email = forms.EmailField(
        label="Email",
        required=True,
        widget=forms.EmailInput(attrs={"placeholder": "name@example.com"}),
    )

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("username", "email")

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("Пользователь с таким email уже существует.")
        return email


class FolderForm(forms.ModelForm):
    class Meta:
        model = Folder
        fields = ("name",)
        widgets = {
            "name": forms.TextInput(attrs={"placeholder": "Например, Учёба"}),
        }

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user

    def clean_name(self):
        name = self.cleaned_data["name"].strip()
        if not name:
            raise forms.ValidationError("Название папки не может состоять только из пробелов.")
        folders = Folder.objects.filter(owner=self.user)
        if self.instance.pk:
            folders = folders.exclude(pk=self.instance.pk)
        if any(folder.name.casefold() == name.casefold() for folder in folders):
            raise forms.ValidationError("У вас уже есть папка с таким названием.")
        return name


class NoteForm(forms.ModelForm):
    due_at = forms.DateTimeField(
        label="Срок выполнения",
        required=False,
        input_formats=["%Y-%m-%dT%H:%M", "%Y-%m-%dT%H:%M:%S"],
        widget=forms.DateTimeInput(
            attrs={"type": "datetime-local", "step": "60"},
            format="%Y-%m-%dT%H:%M",
        ),
    )

    class Meta:
        model = Note
        fields = ("title", "folder", "due_at", "body")
        widgets = {
            "title": forms.TextInput(attrs={"placeholder": "Название заметки"}),
            "body": forms.Textarea(
                attrs={"rows": 12, "placeholder": "Текст заметки"}
            ),
        }

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["folder"].queryset = Folder.objects.filter(owner=user)
        self.fields["folder"].empty_label = "Без папки"

    def clean_title(self):
        title = self.cleaned_data["title"].strip()
        if not title:
            raise forms.ValidationError("Заголовок не может состоять только из пробелов.")
        return title
