from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.http import HttpResponse
from django.urls import include, path
from django.views.decorators.csrf import csrf_exempt
from graphene_django.views import GraphQLView


def healthz(request):
    return HttpResponse("ok", content_type="text/plain")


urlpatterns = [
    path("healthz/", healthz, name="healthz"),
    path("admin/", admin.site.urls),
    path("youths/", include("apps.youths.urls")),
    path("events/", include("apps.events.urls")),
    path("branches/", include("apps.branches.urls")),
    path("departments/", include("apps.departments.urls")),
    path("", include("apps.accounts.urls")),
    path("analytics/", include("apps.analytics.urls")),
    path("api/v1/", include(("apps.api.urls", "api"), namespace="api")),
    path("graphql/", csrf_exempt(GraphQLView.as_view(graphiql=settings.DEBUG))),
    path("ai/", include("apps.ai.urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
