from datetime import timedelta
from io import StringIO
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from .forms import EditPostForm, NewPostForm
from .models import BlogPost

User = get_user_model()


class BlogTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.author = User.objects.create_user("青禾")
        cls.other = User.objects.create_user("阿岚")
        cls.post = BlogPost.objects.create(title="原始标题", text="原始正文", owner=cls.author)
        cls.new = reverse("blogs:new_post")
        cls.edit = reverse("blogs:edit_post", args=[cls.post.pk])
        cls.detail = cls.post.get_absolute_url()

    @override_settings(BLOG_PROFILE={"name": "测试作者", "intro": "写生活故事"})
    def test_guest_can_find_profile_title_date_and_full_text(self):
        page = self.client.get("/")
        self.assertContains(page, "测试作者")
        self.assertContains(page, "写生活故事")
        self.assertContains(page, self.post.title)
        self.assertContains(page, timezone.localtime(self.post.date_added).strftime("%Y 年 %m 月 %d 日"))
        self.assertContains(page, self.detail)
        self.assertContains(self.client.get(self.detail), self.post.text)

    def test_date_order_across_owners_and_tie_break(self):
        second = BlogPost.objects.create(owner=self.other, title="同一时刻", text="乙")
        third = BlogPost.objects.create(owner=self.author, title="更早发布", text="丙")
        BlogPost.objects.filter(pk=second.pk).update(date_added=self.post.date_added)
        BlogPost.objects.filter(pk=third.pk).update(date_added=self.post.date_added - timedelta(days=1))
        for path in ["/", "/archive/"]:
            self.assertEqual(list(self.client.get(path).context["posts"]), [second, self.post, third])

    def test_guest_writes_require_login_and_keep_next(self):
        for path in [self.new, self.edit]:
            for method in [self.client.get, self.client.post]:
                response = method(path)
                self.assertRedirects(response, f"/accounts/login/?next={path}")
        self.assertEqual(BlogPost.objects.count(), 1)

    def test_new_form_is_empty_and_limits_fields(self):
        self.client.force_login(self.author)
        form = self.client.get(self.new).context["form"]
        self.assertIsInstance(form, NewPostForm)
        self.assertFalse(form.is_bound)
        self.assertIsNone(form.instance.pk)
        self.assertEqual(list(form.fields), ["title", "text"])

    def test_new_post_uses_session_owner_despite_extra_input(self):
        self.client.force_login(self.author)
        response = self.client.post(self.new, {
            "title": "新文", "text": "正文", "owner": self.other.pk, "date_added": "2001-01-01",
        })
        saved = BlogPost.objects.get(title="新文")
        self.assertRedirects(response, saved.get_absolute_url())
        self.assertEqual(saved.owner, self.author)
        self.assertNotEqual(saved.date_added.year, 2001)
        self.assertEqual(BlogPost.objects.count(), 2)

    def test_invalid_creation_never_writes(self):
        self.client.force_login(self.author)
        for payload in [{}, {"title": "  ", "text": "正文"}, {"title": "超" * 121, "text": "内容"}]:
            response = self.client.post(self.new, payload)
            self.assertTrue(response.context["form"].errors)
        self.assertEqual(BlogPost.objects.count(), 1)

    def test_editor_loads_existing_values(self):
        self.client.force_login(self.author)
        form = self.client.get(self.edit).context["form"]
        self.assertIsInstance(form, EditPostForm)
        self.assertEqual(form.initial, {"title": self.post.title, "text": self.post.text})
        self.assertEqual(form.instance.pk, self.post.pk)
        self.assertContains(self.client.get(self.detail), self.edit)

    def test_update_preserves_primary_key_author_date_and_count(self):
        original_date = self.post.date_added
        self.client.force_login(self.author)
        result = self.client.post(self.edit, {
            "title": "更新后", "text": "甲\r\n\r\n乙", "owner": self.other.pk,
        }, follow=True)
        self.assertContains(result, "修改已保存")
        self.post.refresh_from_db()
        self.assertEqual(self.post.title, "更新后")
        self.assertEqual(self.post.text, "甲\n\n乙")
        self.assertEqual(self.post.date_added, original_date)
        self.assertEqual(self.post.owner, self.author)
        self.assertEqual(BlogPost.objects.count(), 1)

    def test_invalid_edit_keeps_original(self):
        self.client.force_login(self.author)
        response = self.client.post(self.edit, {"title": "更新后", "text": " "})
        self.assertIn("text", response.context["form"].errors)
        self.post.refresh_from_db()
        self.assertEqual(self.post.title, "原始标题")

    def test_other_account_reads_without_edit_control(self):
        self.client.force_login(self.other)
        page = self.client.get(self.detail)
        self.assertContains(page, self.post.text)
        self.assertNotContains(page, self.edit)

    @patch("blogs.views.EditPostForm")
    def test_foreign_get_and_post_rejected_before_binding_form(self, form):
        self.client.force_login(self.other)
        for response in (self.client.get(self.edit),
                         self.client.post(self.edit, {"title": "修改", "text": "替换"})):
            self.assertContains(response, "只有作者可以编辑", status_code=403)
        form.assert_not_called()
        self.post.refresh_from_db()
        self.assertEqual((self.post.title, self.post.text), ("原始标题", "原始正文"))

    def test_duplicate_titles_stay_independent(self):
        other = BlogPost.objects.create(title=self.post.title, text="另一篇", owner=self.author)
        self.client.force_login(self.author)
        self.client.post(self.edit, {"title": "不同标题", "text": "替换"})
        other.refresh_from_db()
        self.assertEqual(other.title, "原始标题")
        self.assertEqual(BlogPost.objects.count(), 2)

    def test_missing_article_returns_404(self):
        self.client.force_login(self.author)
        for path in ("/posts/9876/", "/posts/9876/edit/"):
            self.assertEqual(self.client.get(path).status_code, 404)

    def test_csrf_is_required(self):
        browser = Client(enforce_csrf_checks=True)
        browser.force_login(self.author)
        for path in [self.new, self.edit]:
            self.assertEqual(browser.post(path, {"title": "新文", "text": "正文"}).status_code, 403)

    def test_text_is_escaped(self):
        self.post.text = "<script>alert(1)</script>"
        self.post.save()
        self.assertContains(self.client.get(self.detail), "&lt;script&gt;")
        self.assertNotContains(self.client.get("/"), "<script>alert(1)</script>")

    def test_admin_sets_owner_and_protects_other_posts(self):
        staff = User.objects.create_superuser("管理员")
        self.client.force_login(staff)
        add = reverse("admin:blogs_blogpost_add")
        self.client.post(add, {"title": "后台新文", "text": "正文", "_save": "保存"})
        self.assertEqual(BlogPost.objects.get(title="后台新文").owner, staff)
        edit = reverse("admin:blogs_blogpost_change", args=[self.post.pk])
        self.assertEqual(self.client.post(edit, {"title": "替换", "text": "替换"}).status_code, 403)


class DemoTests(TestCase):
    def test_setup_protects_existing_content(self):
        call_command("setup_demo", stdout=StringIO())
        self.assertEqual(User.objects.filter(is_superuser=True).count(), 1)
        self.assertEqual(User.objects.filter(is_staff=False).count(), 2)
        with self.assertRaises(CommandError):
            call_command("setup_demo", stdout=StringIO())
        self.assertEqual(BlogPost.objects.count(), 2)
