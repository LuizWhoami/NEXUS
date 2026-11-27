from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
from apps.core.views import HealthCheckView

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/v1/health/", HealthCheckView.as_view(), name="health-check"),
    path("api/v1/schema/", SpectacularAPIView.as_view(), name="api-schema"),
    path("api/v1/docs/", SpectacularSwaggerView.as_view(url_name="api-schema"), name="api-docs"),
    path("api/v1/auth/", include("apps.identity.urls_auth")),
    path("api/v1/organizations/", include("apps.identity.urls_orgs")),
    path("api/v1/data-sources/", include("apps.data_hub.urls_sources")),
    path("api/v1/imports/", include("apps.data_hub.urls_imports")),
    path("api/v1/analytics/", include("apps.analytics.urls_analytics")),
    path("api/v1/financial/", include("apps.analytics.urls_financial")),
    path("api/v1/customers/", include("apps.analytics.urls_customers")),
    path("api/v1/performance/", include("apps.analytics.urls_performance")),
]
