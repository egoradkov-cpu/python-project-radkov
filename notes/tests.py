from django.contrib.auth.models import User
from django.core import mail
from django.test import TestCase, override_settings
from django.urls import reverse

from .models import Note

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
