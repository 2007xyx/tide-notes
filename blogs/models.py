from django.conf import settings
from django.db import models
from django.urls import reverse


class BlogPost(models.Model):
    title = models.CharField("标题", max_length=120)
    text = models.TextField("正文")
    date_added = models.DateTimeField("发布时间", auto_now_add=True, db_index=True)
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name="作者",
        on_delete=models.PROTECT, related_name="blog_posts",
    )

    class Meta:
        verbose_name = "博文"
        verbose_name_plural = "博文"
        ordering = ["-date_added", "-pk"]

    def __str__(self):
        return self.title

    def get_absolute_url(self):
        return reverse("blogs:detail", args=[self.pk])
