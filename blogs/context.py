from django.conf import settings


def profile(request):
    return {"profile": settings.BLOG_PROFILE}
