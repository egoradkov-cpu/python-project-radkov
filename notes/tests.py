from datetime import timedelta

from django.contrib.auth.models import User
from django.core import mail
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from .models import Folder, Note

PASSWORD = "StrongPass123!"


class AuthTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="student", email="student@example.com", password=PASSWORD
        )

    def test_registration_page_opens(self):
        response = self.client.get(reverse("register"))
        self.assertEqual(response.status_code, 200)

    def test_user_can_register(self):
        response = self.client.post(
            reverse("register"),
            {
                "username": "new_user",
                "email": "new@example.com",
                "password1": "AnotherStrong123!",
                "password2": "AnotherStrong123!",
            },
        )
        self.assertRedirects(response, reverse("login"))
        self.assertTrue(User.objects.filter(username="new_user").exists())

    def test_registration_rejects_invalid_email(self):
        response = self.client.post(
            reverse("register"),
            {
                "username": "new_user",
                "email": "not-an-email",
                "password1": "AnotherStrong123!",
                "password2": "AnotherStrong123!",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Введите правильный адрес электронной почты.")
        self.assertFalse(User.objects.filter(username="new_user").exists())

    def test_registration_rejects_duplicate_email(self):
        response = self.client.post(
            reverse("register"),
            {
                "username": "new_user",
                "email": "student@example.com",
                "password1": "AnotherStrong123!",
                "password2": "AnotherStrong123!",
            },
        )
        self.assertContains(response, "Пользователь с таким email уже существует.")

    def test_user_can_log_in(self):
        response = self.client.post(
            reverse("login"), {"username": "student", "password": PASSWORD}
        )
        self.assertRedirects(response, reverse("note_list"))

    def test_user_can_log_out(self):
        self.client.login(username="student", password=PASSWORD)
        response = self.client.post(reverse("logout"))
        self.assertRedirects(response, reverse("login"))
        response = self.client.get(reverse("note_list"))
        self.assertEqual(response.status_code, 302)

    def test_user_can_change_password(self):
        self.client.login(username="student", password=PASSWORD)
        response = self.client.post(
            reverse("password_change"),
            {
                "old_password": PASSWORD,
                "new_password1": "ChangedStrong123!",
                "new_password2": "ChangedStrong123!",
            },
        )
        self.assertRedirects(response, reverse("password_change_done"))
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("ChangedStrong123!"))

    @override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
    def test_password_reset_sends_email(self):
        response = self.client.post(
            reverse("password_reset"), {"email": "student@example.com"}
        )
        self.assertRedirects(response, reverse("password_reset_done"))
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("Восстановление пароля", mail.outbox[0].subject)
        self.assertIn("http", mail.outbox[0].body)


class NoteViewTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="owner", email="owner@example.com", password=PASSWORD
        )
        self.other_user = User.objects.create_user(
            username="other", email="other@example.com", password=PASSWORD
        )
        self.note = Note.objects.create(
            owner=self.user, title="Учебный план", body="Повторить Django и тесты"
        )
        self.other_note = Note.objects.create(
            owner=self.other_user, title="Чужая запись", body="Секретный текст"
        )
        self.client.login(username="owner", password=PASSWORD)

    def test_note_list_requires_login(self):
        self.client.logout()
        response = self.client.get(reverse("note_list"))
        self.assertRedirects(
            response, f"{reverse('login')}?next={reverse('note_list')}"
        )

    def test_list_shows_only_own_notes(self):
        response = self.client.get(reverse("note_list"))
        self.assertContains(response, "Учебный план")
        self.assertNotContains(response, "Чужая запись")

    def test_user_can_create_note(self):
        response = self.client.post(
            reverse("note_create"), {"title": "Новая идея", "body": "Описание идеи"}
        )
        self.assertRedirects(response, reverse("note_list"))
        note = Note.objects.get(title="Новая идея")
        self.assertEqual(note.owner, self.user)

    def test_empty_note_is_rejected(self):
        response = self.client.post(reverse("note_create"), {"title": "", "body": ""})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Обязательное поле.")
        self.assertEqual(Note.objects.filter(owner=self.user).count(), 1)

    def test_user_can_read_own_note(self):
        response = self.client.get(reverse("note_detail", args=[self.note.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Повторить Django и тесты")

    def test_user_can_update_own_note(self):
        response = self.client.post(
            reverse("note_update", args=[self.note.pk]),
            {"title": "Обновлённый план", "body": "Новый текст"},
        )
        self.assertRedirects(response, reverse("note_list"))
        self.note.refresh_from_db()
        self.assertEqual(self.note.title, "Обновлённый план")
        self.assertEqual(self.note.body, "Новый текст")

    def test_user_can_delete_own_note(self):
        response = self.client.post(reverse("note_delete", args=[self.note.pk]))
        self.assertRedirects(response, reverse("note_list"))
        self.assertFalse(Note.objects.filter(pk=self.note.pk).exists())

    def test_user_cannot_open_foreign_note(self):
        response = self.client.get(reverse("note_detail", args=[self.other_note.pk]))
        self.assertEqual(response.status_code, 404)

    def test_user_cannot_update_foreign_note(self):
        response = self.client.post(
            reverse("note_update", args=[self.other_note.pk]),
            {"title": "Взлом", "body": "Изменено"},
        )
        self.assertEqual(response.status_code, 404)
        self.other_note.refresh_from_db()
        self.assertEqual(self.other_note.title, "Чужая запись")

    def test_user_cannot_delete_foreign_note(self):
        response = self.client.post(reverse("note_delete", args=[self.other_note.pk]))
        self.assertEqual(response.status_code, 404)
        self.assertTrue(Note.objects.filter(pk=self.other_note.pk).exists())

    def test_search_finds_note_by_title_and_body(self):
        Note.objects.create(owner=self.user, title="Покупки", body="Купить молоко")
        response = self.client.get(reverse("note_list"), {"q": "Django"})
        self.assertContains(response, "Учебный план")
        self.assertNotContains(response, "Покупки")
        response = self.client.get(reverse("note_list"), {"q": "молоко"})
        self.assertContains(response, "Покупки")
        self.assertNotContains(response, "Учебный план")

    def test_note_list_is_paginated(self):
        for index in range(5):
            Note.objects.create(
                owner=self.user, title=f"Заметка {index}", body="Текст"
            )
        first_page = self.client.get(reverse("note_list"), {"page": 1})
        second_page = self.client.get(reverse("note_list"), {"page": 2})
        self.assertEqual(len(first_page.context["notes"]), 5)
        self.assertEqual(len(second_page.context["notes"]), 1)
        self.assertContains(first_page, "Вперёд")


class FolderAndDeadlineTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="folder_owner", email="folders@example.com", password=PASSWORD
        )
        self.other_user = User.objects.create_user(
            username="folder_other", email="other-folders@example.com", password=PASSWORD
        )
        self.folder = Folder.objects.create(owner=self.user, name="Работа")
        self.other_folder = Folder.objects.create(owner=self.other_user, name="Чужая папка")
        self.note = Note.objects.create(
            owner=self.user,
            folder=self.folder,
            title="Отчёт",
            body="Подготовить отчёт по проекту",
            due_at=timezone.now() + timedelta(days=3),
        )
        self.unfiled_note = Note.objects.create(
            owner=self.user,
            title="Свободная запись",
            body="Заметка без папки",
        )
        self.client.login(username="folder_owner", password=PASSWORD)

    def test_user_can_create_folder(self):
        response = self.client.post(reverse("folder_create"), {"name": "Личное"})
        folder = Folder.objects.get(owner=self.user, name="Личное")
        self.assertRedirects(response, f"{reverse('note_list')}?folder={folder.pk}")

    def test_duplicate_folder_name_is_rejected_case_insensitively(self):
        response = self.client.post(reverse("folder_create"), {"name": "работа"})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "У вас уже есть папка с таким названием.")
        self.assertEqual(Folder.objects.filter(owner=self.user).count(), 1)

    def test_different_users_can_use_same_folder_name(self):
        Folder.objects.create(owner=self.other_user, name="Работа")
        response = self.client.post(reverse("folder_create"), {"name": "Работа"})
        self.assertContains(response, "У вас уже есть папка с таким названием.")
        self.assertEqual(Folder.objects.filter(name="Работа").count(), 2)

    def test_user_can_rename_own_folder(self):
        response = self.client.post(
            reverse("folder_update", args=[self.folder.pk]), {"name": "Проекты"}
        )
        self.assertRedirects(response, f"{reverse('note_list')}?folder={self.folder.pk}")
        self.folder.refresh_from_db()
        self.assertEqual(self.folder.name, "Проекты")

    def test_folder_filter_shows_only_notes_from_folder(self):
        response = self.client.get(reverse("note_list"), {"folder": self.folder.pk})
        self.assertContains(response, "Отчёт")
        self.assertNotContains(response, "Свободная запись")
        self.assertEqual(response.context["selected_folder"], self.folder)

    def test_unfiled_filter_shows_only_notes_without_folder(self):
        response = self.client.get(reverse("note_list"), {"folder": "none"})
        self.assertContains(response, "Свободная запись")
        self.assertNotContains(response, "Отчёт")

    def test_user_cannot_filter_by_foreign_folder(self):
        response = self.client.get(reverse("note_list"), {"folder": self.other_folder.pk})
        self.assertEqual(response.status_code, 404)

    def test_user_cannot_update_foreign_folder(self):
        response = self.client.post(
            reverse("folder_update", args=[self.other_folder.pk]), {"name": "Изменено"}
        )
        self.assertEqual(response.status_code, 404)
        self.other_folder.refresh_from_db()
        self.assertEqual(self.other_folder.name, "Чужая папка")

    def test_user_cannot_delete_foreign_folder(self):
        response = self.client.post(reverse("folder_delete", args=[self.other_folder.pk]))
        self.assertEqual(response.status_code, 404)
        self.assertTrue(Folder.objects.filter(pk=self.other_folder.pk).exists())

    def test_deleting_folder_preserves_notes(self):
        response = self.client.post(reverse("folder_delete", args=[self.folder.pk]))
        self.assertRedirects(response, reverse("note_list"))
        self.note.refresh_from_db()
        self.assertIsNone(self.note.folder)
        self.assertFalse(Folder.objects.filter(pk=self.folder.pk).exists())

    def test_note_can_be_created_with_folder_and_due_at(self):
        due_at = timezone.localtime(timezone.now() + timedelta(days=7)).replace(
            second=0,
            microsecond=0,
        )
        response = self.client.post(
            reverse("note_create"),
            {
                "title": "Новая задача",
                "body": "Проверить новые поля",
                "folder": self.folder.pk,
                "due_at": due_at.strftime("%Y-%m-%dT%H:%M"),
            },
        )
        self.assertRedirects(response, reverse("note_list"))
        note = Note.objects.get(title="Новая задача")
        self.assertEqual(note.folder, self.folder)
        self.assertEqual(note.due_at, due_at)

    def test_note_cannot_be_assigned_to_foreign_folder(self):
        response = self.client.post(
            reverse("note_create"),
            {
                "title": "Недопустимая привязка",
                "body": "Текст",
                "folder": self.other_folder.pk,
                "due_at": "",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Note.objects.filter(title="Недопустимая привязка").exists())

    def test_due_at_is_optional(self):
        response = self.client.post(
            reverse("note_create"),
            {"title": "Без срока", "body": "Текст", "folder": "", "due_at": ""},
        )
        self.assertRedirects(response, reverse("note_list"))
        self.assertIsNone(Note.objects.get(title="Без срока").due_at)

    def test_deadline_flags(self):
        overdue = Note.objects.create(
            owner=self.user,
            title="Вчера",
            body="Текст",
            due_at=timezone.now() - timedelta(days=1),
        )
        due_today = Note.objects.create(
            owner=self.user,
            title="Сегодня",
            body="Текст",
            due_at=timezone.localtime().replace(
                hour=23,
                minute=59,
                second=0,
                microsecond=0,
            ),
        )
        self.assertTrue(overdue.is_overdue)
        self.assertFalse(overdue.is_due_today)
        self.assertTrue(due_today.is_due_today)
        self.assertFalse(self.note.is_overdue)
        self.assertFalse(self.unfiled_note.is_overdue)


class CompletionTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="completion_owner", email="completion@example.com", password=PASSWORD
        )
        self.other_user = User.objects.create_user(
            username="completion_other", email="completion-other@example.com", password=PASSWORD
        )
        self.active_note = Note.objects.create(
            owner=self.user,
            title="Активная заметка",
            body="Нужно выполнить",
            due_at=timezone.now() + timedelta(hours=2),
        )
        self.completed_note = Note.objects.create(
            owner=self.user,
            title="Готовая заметка",
            body="Уже выполнена",
            is_completed=True,
            due_at=timezone.now() + timedelta(hours=1),
        )
        self.foreign_note = Note.objects.create(
            owner=self.other_user,
            title="Чужая заметка",
            body="Недоступна",
        )
        self.client.login(username="completion_owner", password=PASSWORD)

    def test_completed_notes_are_below_active_notes(self):
        response = self.client.get(reverse("note_list"))
        notes = list(response.context["notes"])
        self.assertFalse(notes[0].is_completed)
        self.assertTrue(notes[-1].is_completed)
        self.assertLess(notes.index(self.active_note), notes.index(self.completed_note))

    def test_toggle_completion_and_return_to_current_list(self):
        next_url = f"{reverse('note_list')}?folder=none"
        response = self.client.post(
            reverse("note_toggle_complete", args=[self.active_note.pk]),
            {"next": next_url},
        )
        self.assertRedirects(response, next_url)
        self.active_note.refresh_from_db()
        self.assertTrue(self.active_note.is_completed)

        response = self.client.post(reverse("note_toggle_complete", args=[self.active_note.pk]))
        self.assertRedirects(response, reverse("note_list"))
        self.active_note.refresh_from_db()
        self.assertFalse(self.active_note.is_completed)

    def test_user_cannot_toggle_foreign_note(self):
        response = self.client.post(reverse("note_toggle_complete", args=[self.foreign_note.pk]))
        self.assertEqual(response.status_code, 404)
        self.foreign_note.refresh_from_db()
        self.assertFalse(self.foreign_note.is_completed)

    def test_completion_preserves_note_and_adds_strikethrough_style(self):
        self.client.post(reverse("note_toggle_complete", args=[self.active_note.pk]))
        self.active_note.refresh_from_db()
        self.assertTrue(Note.objects.filter(pk=self.active_note.pk).exists())
        response = self.client.get(reverse("note_list"))
        self.assertContains(response, "is-completed")
        self.assertContains(response, 'aria-pressed="true"')

    def test_create_note_has_no_success_flash(self):
        response = self.client.post(
            reverse("note_create"),
            {"title": "Без уведомления", "body": "Текст", "folder": "", "due_at": ""},
            follow=True,
        )
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, "Заметка создана")
        self.assertEqual(len(list(response.context["messages"])), 0)

    def test_reminders_exclude_completed_notes(self):
        response = self.client.get(reverse("note_list"))
        reminder_ids = {item["id"] for item in response.context["due_reminders"]}
        self.assertIn(self.active_note.pk, reminder_ids)
        self.assertNotIn(self.completed_note.pk, reminder_ids)
