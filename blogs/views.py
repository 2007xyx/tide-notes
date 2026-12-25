from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods, require_safe

from .forms import EditPostForm, NewPostForm
from .models import BlogPost


def all_posts():
    return BlogPost.objects.select_related("owner")


@require_safe
def home(request):
    return render(request, "blogs/home.html", {"posts": all_posts()})


@require_safe
def archive(request):
    return render(request, "blogs/archive.html", {"posts": all_posts()})


@require_safe
def detail(request, pk):
    post = get_object_or_404(all_posts(), pk=pk)
    return render(request, "blogs/detail.html", {"post": post})


@login_required
@require_http_methods(["GET", "POST"])
def new_post(request):
    form = NewPostForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        post = form.save(commit=False)
        post.owner = request.user
        post.save()
        messages.success(request, "文章已发布")
        return redirect(post)
    return render(request, "blogs/editor.html", {"form": form})


@login_required
@require_http_methods(["GET", "POST"])
def edit_post(request, pk):
    post = get_object_or_404(all_posts(), pk=pk)
    # 先检查所有权，再读取输入并构造表单，GET 与 POST 走同一条权限分支。
    if post.owner_id != request.user.pk:
        return render(request, "blogs/denied.html", {"post": post}, status=403)
    data = request.POST if request.method == "POST" else None
    form = EditPostForm(data, instance=post)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "修改已保存")
        return redirect(post)
    return render(request, "blogs/editor.html", {"form": form, "post": post})
