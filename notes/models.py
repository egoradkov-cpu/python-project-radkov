from django.conf import settings
from django.db import models
from django.urls import reverse
from django.utils import timezone


class Folder(models.Model):
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="note_folders",
        verbose_name="Владелец",
    )
    name = models.CharField("Название папки", max_length=80)
    created_at = models.DateTimeField("Создана", auto_now_add=True)

    class Meta:
        ordering = ["name"]
        verbose_name = "Папка"
        verbose_name_plural = "Папки"
        constraints = [
            models.UniqueConstraint(
                fields=("owner", "name"),
                name="unique_note_folder_name_per_owner",
            )
        ]

    def __str__(self):
        return self.name

    def get_absolute_url(self):
        return f"{reverse('note_list')}?folder={self.pk}"


class Note(models.Model):
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notes",
        verbose_name="Владелец",
    )
    folder = models.ForeignKey(
        Folder,
        on_delete=models.SET_NULL,
        related_name="notes",
        verbose_name="Папка",
        null=True,
        blank=True,
    )
    title = models.CharField("Заголовок", max_length=200)
    body = models.TextField("Текст заметки")
    is_completed = models.BooleanField("Выполнена", default=False)
    due_at = models.DateTimeField("Срок выполнения", null=True, blank=True)
    created_at = models.DateTimeField("Создана", auto_now_add=True)
    updated_at = models.DateTimeField("Обновлена", auto_now=True)

    class Meta:
        ordering = ["is_completed", "-updated_at"]
        verbose_name = "Заметка"
        verbose_name_plural = "Заметки"

    def __str__(self):
        return self.title

    def get_absolute_url(self):
        return reverse("note_detail", kwargs={"pk": self.pk})

    @property
    def is_overdue(self):
        return bool(
            self.due_at
            and not self.is_completed
            and self.due_at < timezone.now()
        )

    @property
    def is_due_today(self):
        return bool(
            self.due_at
            and not self.is_completed
            and timezone.localtime(self.due_at).date() == timezone.localdate()
        )
