"""独立端到端验收。使用临时 SQLite 文件和浏览器会话，不触碰本地演示库。"""
import argparse
import json
import os
import sys
import tempfile
import threading
from concurrent.futures import ThreadPoolExecutor
from importlib.metadata import version
from pathlib import Path
from secrets import token_urlsafe

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent


def run(channel, output, db):
    os.environ["DJANGO_SETTINGS_MODULE"] = "Blog.settings"
    os.environ["BLOG_DB"] = str(db)
    os.environ["DJANGO_DEBUG"] = "1"
    import django

    django.setup()
    from django.conf import settings
    from django.contrib.auth import get_user_model
    from django.contrib.staticfiles.handlers import StaticFilesHandler
    from django.core.management import call_command
    from django.core.servers.basehttp import ThreadedWSGIServer, WSGIRequestHandler
    from django.core.wsgi import get_wsgi_application
    from django.db import connections
    from django.utils import timezone
    from blogs.demo import AUTHOR_POST, POSTS, UPDATED_TITLE
    from blogs.models import BlogPost

    def read_db(query):
        # Playwright 有自己的事件循环。同步 ORM 查询使用独立的短连接。
        def worker():
            try:
                return query()
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=1) as pool:
            return pool.submit(worker).result()

    call_command("migrate", verbosity=0, interactive=False)
    admin_name = settings.BLOG_PROFILE["name"]
    passwords = {name: token_urlsafe(18) for name in (admin_name, "青禾", "阿岚")}
    User = get_user_model()
    User.objects.create_superuser(admin_name, password=passwords[admin_name])
    for name in ("青禾", "阿岚"):
        User.objects.create_user(name, password=passwords[name])

    server = ThreadedWSGIServer(("127.0.0.1", 0), WSGIRequestHandler)
    server.set_app(StaticFilesHandler(get_wsgi_application()))
    base = f"http://127.0.0.1:{server.server_port}"
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    output.mkdir(exist_ok=True, parents=True)
    log = dict(django=django.get_version(), python=sys.version.split()[0],
               playwright=version("playwright"), date=str(timezone.localdate()))
    try:
        with sync_playwright() as engine:
            browser = engine.chromium.launch(channel=channel, headless=True, timeout=30000)
            log["browser"] = browser.version

            def new_page():
                page = browser.new_page(
                    viewport={"width": 1180, "height": 780},
                    device_scale_factor=1.5, locale="zh-CN",
                )
                page.set_default_timeout(7000)
                return page

            def sign_in(page, name, login="/accounts/login/"):
                page.goto(base + login)
                page.fill("#id_username", name)
                page.fill("#id_password", passwords[name])
                page.locator("form").filter(has=page.locator("#id_password")).locator(
                    "button, input[type=submit]"
                ).first.click()
                page.wait_for_load_state("load")
                assert page.locator("#id_password").count() == 0

            def snap(page, name, height=780, width=1180, full=False):
                page.set_viewport_size({"width": width, "height": height})
                page.wait_for_function("Array.from(document.images).every(i=>i.complete && i.naturalWidth)")
                page.evaluate("document.fonts.ready")
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                page.screenshot(path=output / f"{name}.png", full_page=full, animations="disabled")
                page.set_viewport_size({"width": 1180, "height": 780})

            # 两篇初始文章均走后台的新增表单。
            staff = new_page()
            sign_in(staff, admin_name, "/admin/login/?next=/admin/")
            for title, body in POSTS:
                staff.goto(base + "/admin/blogs/blogpost/add/")
                staff.fill("#id_title", title)
                staff.fill("#id_text", body)
                staff.click('input[name="_save"]')
                staff.wait_for_url(base + "/admin/blogs/blogpost/")
            assert read_db(lambda: BlogPost.objects.filter(owner__username=admin_name).count()) == 2
            snap(staff, "admin", 437)
            staff.close()

            guest = new_page()
            assert guest.goto(base + "/").status == 200
            assert guest.locator(".story h3").all_text_contents() == [p[0] for p in POSTS[::-1]]
            assert guest.locator("time").count() == 2
            snap(guest, "home", 820, full=True)
            snap(guest, "mobile", 844, 390, full=True)
            guest.locator(".story").first.click()
            assert POSTS[1][1].split("\n")[0] in guest.inner_text(".body-copy")
            assert guest.locator(".tools .btn").count() == 0
            guest.get_by_role("link", name="归档").click()
            assert guest.locator(".archive .row").count() == 2
            for path in ("/posts/new/", "/posts/1/edit/"):
                response = guest.goto(base + path)
                assert "/accounts/login/?next=" + path in guest.url
                assert response.request.redirected_from.response().status == 302
            snap(guest, "signin", 705, 1000)
            guest.close()
            log["before_create"] = read_db(BlogPost.objects.count)

            author = new_page()
            sign_in(author, "青禾")
            author.get_by_role("link", name="写文章").click()
            assert not author.input_value("#id_title") and not author.input_value("#id_text")
            author.fill("#id_title", AUTHOR_POST[0])
            author.fill("#id_text", AUTHOR_POST[1])
            snap(author, "new", 805, 1000)
            author.get_by_role("button", name="发布文章").click()
            assert author.locator(".success").inner_text() == "文章已发布"
            original = read_db(lambda: BlogPost.objects.get(owner__username="青禾"))
            assert original.text == AUTHOR_POST[1]
            log.update(pk=original.pk, before=original.title, after_create=read_db(BlogPost.objects.count))
            assert log["after_create"] == 3
            detail = base + original.get_absolute_url()
            assert author.url == detail
            author.get_by_role("link", name="编辑文章").click()
            edit = author.url
            assert author.input_value("#id_title") == original.title
            assert author.input_value("#id_text") == original.text
            snap(author, "edit", 750, 1000)
            author.fill("#id_title", UPDATED_TITLE)
            author.get_by_role("button", name="保存修改").click()
            assert author.locator(".success").inner_text() == "修改已保存"
            assert author.url == detail
            snap(author, "saved", 618, 1040)
            author.reload()
            assert author.inner_text("h1") == UPDATED_TITLE
            assert not author.locator(".success").count()
            author.goto(base + "/")
            assert author.locator(".story h3").first.inner_text() == UPDATED_TITLE
            log["after_edit"] = author.locator(".story").count()
            assert log["after_edit"] == 3
            snap(author, "updated_home", 940, full=True)
            author.get_by_role("button", name="退出").click()
            assert author.locator(".account .line").inner_text() == "登录"
            author.close()

            other = new_page()
            sign_in(other, "阿岚")
            assert other.goto(detail).status == 200
            assert other.locator(".tools .btn").count() == 0
            log["foreign_get"] = other.goto(edit).status
            assert log["foreign_get"] == 403
            assert not other.locator("#id_title").count()
            snap(other, "denied", 580, 970)
            # 从退出表单取得当前会话的 CSRF 令牌，验证服务端所有权检查。
            csrf = other.locator(".account input[name=csrfmiddlewaretoken]").input_value()
            response = other.request.post(edit, form={
                "title": "不应写入", "text": "不应写入", "csrfmiddlewaretoken": csrf,
            })
            log["foreign_post"] = response.status
            assert response.status == 403 and "只有作者可以编辑" in response.text()
            other.get_by_role("link", name="返回文章").click()
            assert other.inner_text("h1") == UPDATED_TITLE
            snap(other, "read_again", 675, 1040)
            browser.close()
        connections.close_all()
        saved = BlogPost.objects.get(pk=original.pk)
        assert (saved.owner_id, saved.date_added, saved.text, saved.title) == (
            original.owner_id, original.date_added, original.text, UPDATED_TITLE,
        )
        assert BlogPost.objects.count() == 3
        log.update(after=saved.title, owner=saved.owner.username, after_reopen=BlogPost.objects.count())
        report = json.dumps(log, ensure_ascii=False, indent=2)
        (output / "verification.json").write_text(report, encoding="utf-8")
        print(report)
    finally:
        server.shutdown()
        server.server_close()
        thread.join()
        connections.close_all()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--channel", default="msedge", help="msedge / chrome / chromium")
    parser.add_argument("--output", type=Path, default=ROOT / "evidence")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="blog-check-") as folder:
        run(args.channel, args.output, Path(folder) / "test.sqlite3")
