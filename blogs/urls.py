from django.urls import path

from . import views

app_name = "blogs"
urlpatterns = [
    path("", views.home, name="home"),
    path("archive/", views.archive, name="archive"),
    path("posts/new/", views.new_post, name="new_post"),
    path("posts/<int:pk>/", views.detail, name="detail"),
    path("posts/<int:pk>/edit/", views.edit_post, name="edit_post"),
]
