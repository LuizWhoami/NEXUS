from rest_framework import generics, status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken
from apps.core.models import AuditLog
from apps.core.permissions import HasOrganizationPermission, IsOrganizationMember
from apps.identity.models import Invitation, Membership, Organization, Role
from apps.identity.serializers import (
    AcceptInvitationSerializer,
    AuditLogSerializer,
    CreateInvitationSerializer,
    CreateOrganizationSerializer,
    InvitationSerializer,
    MembershipSerializer,
    OrganizationSerializer,
    RegisterSerializer,
    UpdateMembershipRoleSerializer,
    UserSerializer,
)
from apps.identity.services import (
    accept_invitation,
    create_invitation,
    create_organization_with_owner,
    ensure_system_roles,
    record_audit_log,
)


def _get_client_ip(request) -> str | None:
    xff = request.META.get("HTTP_X_FORWARDED_FOR")
    if xff:
        return xff.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR")


class RegisterView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        org_name = serializer.validated_data.get("organization_name", "").strip()
        user = serializer.save()

        org_data = None
        if org_name:
            org, _ = create_organization_with_owner(
                owner=user,
                name=org_name,
                ip_address=_get_client_ip(request),
            )
            org_data = OrganizationSerializer(org).data

        refresh = RefreshToken.for_user(user)
        return Response(
            {
                "user": UserSerializer(user).data,
                "organization": org_data,
                "tokens": {
                    "access": str(refresh.access_token),
                    "refresh": str(refresh),
                },
            },
            status=status.HTTP_201_CREATED,
        )


class MeView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        memberships = (
            Membership.objects.select_related("organization", "role")
            .filter(user=request.user, status=Membership.Status.ACTIVE, organization__is_active=True)
            .order_by("-is_default", "organization__name")
        )
        return Response(
            {
                "user": UserSerializer(request.user).data,
                "memberships": MembershipSerializer(memberships, many=True).data,
                "active_organization": (
                    OrganizationSerializer(request.tenant_org).data
                    if getattr(request, "tenant_org", None)
                    else None
                ),
            }
        )


class LogoutView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        refresh_token = request.data.get("refresh")
        if refresh_token:
            try:
                token = RefreshToken(refresh_token)
                token.blacklist()
            except Exception:
                pass
        return Response(status=status.HTTP_204_NO_CONTENT)


class OrganizationViewSet(viewsets.ModelViewSet):
    serializer_class = OrganizationSerializer
    permission_classes = [IsAuthenticated]
    http_method_names = ["get", "post", "patch", "head", "options"]

    def get_queryset(self):
        return Organization.objects.filter(
            memberships__user=self.request.user,
            memberships__status=Membership.Status.ACTIVE,
            is_active=True,
        ).distinct()

    def create(self, request, *args, **kwargs):
        serializer = CreateOrganizationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        org, membership = create_organization_with_owner(
            owner=request.user,
            name=serializer.validated_data["name"],
            segment=serializer.validated_data.get("segment", ""),
            currency=serializer.validated_data.get("currency", "BRL"),
            timezone_name=serializer.validated_data.get("timezone", "America/Sao_Paulo"),
            ip_address=_get_client_ip(request),
        )
        return Response(
            {
                "organization": OrganizationSerializer(org).data,
                "membership": MembershipSerializer(membership).data,
            },
            status=status.HTTP_201_CREATED,
        )

    @action(detail=True, methods=["post"], url_path="set-default")
    def set_default(self, request, pk=None):
        org = self.get_object()
        Membership.objects.filter(user=request.user).update(is_default=False)
        Membership.objects.filter(user=request.user, organization=org).update(is_default=True)
        return Response({"default_organization_id": str(org.id)})


class MembershipViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = MembershipSerializer
    permission_classes = [IsAuthenticated, IsOrganizationMember]

    def get_queryset(self):
        return (
            Membership.objects.select_related("user", "organization", "role")
            .filter(organization=self.request.tenant_org)
            .order_by("created_at")
        )

    @action(
        detail=True,
        methods=["patch"],
        url_path="role",
        permission_classes=[IsAuthenticated, IsOrganizationMember, HasOrganizationPermission],
    )
    def update_role(self, request, pk=None):
        self.required_org_permission = "members.manage"
        self.check_permissions(request)
        membership = self.get_object()

        serializer = UpdateMembershipRoleSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        roles = ensure_system_roles()
        new_role = roles[serializer.validated_data["role_code"]]

        membership.role = new_role
        membership.save(update_fields=["role", "updated_at"])
        record_audit_log(
            action="member.role_updated",
            resource_type="Membership",
            resource_id=str(membership.id),
            organization=request.tenant_org,
            actor=request.user,
            metadata={"target_user": membership.user.email, "new_role": new_role.code},
            ip_address=_get_client_ip(request),
        )
        return Response(MembershipSerializer(membership).data)


class InvitationViewSet(viewsets.ModelViewSet):
    serializer_class = InvitationSerializer
    permission_classes = [IsAuthenticated, IsOrganizationMember, HasOrganizationPermission]
    required_org_permission = "members.manage"
    http_method_names = ["get", "post", "delete", "head", "options"]

    def get_queryset(self):
        return Invitation.objects.select_related("role").filter(
            organization=self.request.tenant_org
        )

    def create(self, request, *args, **kwargs):
        serializer = CreateInvitationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        invitation, raw_token = create_invitation(
            organization=request.tenant_org,
            email=serializer.validated_data["email"],
            role_code=serializer.validated_data["role_code"],
            invited_by=request.user,
            ip_address=_get_client_ip(request),
        )
        return Response(
            {
                "invitation": InvitationSerializer(invitation).data,
                "invite_token": raw_token,
            },
            status=status.HTTP_201_CREATED,
        )


class AcceptInvitationView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = AcceptInvitationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        membership = accept_invitation(
            raw_token=serializer.validated_data["token"],
            user=request.user,
            ip_address=_get_client_ip(request),
        )
        return Response(MembershipSerializer(membership).data, status=status.HTTP_200_OK)


class AuditLogListView(generics.ListAPIView):
    serializer_class = AuditLogSerializer
    permission_classes = [IsAuthenticated, IsOrganizationMember, HasOrganizationPermission]
    required_org_permission = "org.manage"

    def get_queryset(self):
        return AuditLog.objects.select_related("actor").filter(
            organization=self.request.tenant_org
        )
