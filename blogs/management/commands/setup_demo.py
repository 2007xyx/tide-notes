from secrets import token_urlsafe

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from blogs.demo import POSTS
from blogs.models import BlogPost


class Command(BaseCommand):
    help = "仅在空库生成演示账号及两篇示例博文。加 --users-only 可手动在后台发文。"

    def add_arguments(self, parser):
        parser.add_argument("--users-only", action="store_true", help="仅创建三个账号")

    @transaction.atomic
    def handle(self, *args, **options):
        User = get_user_model()
        if User.objects.exists() or BlogPost.objects.exists():
            raise CommandError("数据库已有内容，未做任何修改。请沿用已有账号或使用空库。")
        for username, is_admin in (("月照花玲皆似霰", True), ("青禾", False), ("阿岚", False)):
            password = token_urlsafe(12)
            user = User.objects.create_user(
                username, password=password, is_staff=is_admin, is_superuser=is_admin,
            )
            self.stdout.write(f"{'管理员' if is_admin else '普通用户'}  {username}  {password}")
            if is_admin and not options["users_only"]:
                for title, text in POSTS:
                    BlogPost.objects.create(title=title, text=text, owner=user)
        self.stdout.write("请妥善保存本次生成的随机口令，不要将口令提交到仓库。")
