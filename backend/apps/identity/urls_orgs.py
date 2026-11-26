from django.urls import include, path
from rest_framework.routers import DefaultRouter
from apps.identity.views import AuditLogListView, InvitationViewSet, MembershipViewSet, OrganizationViewSet

router = DefaultRouter()
router.register(r"members", MembershipViewSet, basename="org-members")
router.register(r"invitations", InvitationViewSet, basename="org-invitations")
router.register(r"", OrganizationViewSet, basename="organizations")

urlpatterns = [
    path("audit-logs/", AuditLogListView.as_view(), name="org-audit-logs"),
    path("", include(router.urls)),
]
