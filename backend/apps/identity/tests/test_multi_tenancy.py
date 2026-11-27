import pytest
from rest_framework.test import APIClient
from apps.identity.models import User
from apps.identity.services import create_organization_with_owner


@pytest.mark.django_db
class TestMultiTenancyAndAuth:
    def setup_method(self):
        self.client = APIClient()

    def test_user_registration_and_organization_creation(self):
        response = self.client.post(
            "/api/v1/auth/register/",
            {
                "email": "founder@alpha.io",
                "full_name": "Alice Founder",
                "password": "StrongPassword#2026",
                "organization_name": "Alpha Corp",
            },
            format="json",
        )
        assert response.status_code == 201
        assert response.data["user"]["email"] == "founder@alpha.io"
        assert response.data["organization"]["name"] == "Alpha Corp"
        assert "access" in response.data["tokens"]

    def test_cross_tenant_isolation_blocks_unauthorized_org_access(self):
        user_a = User.objects.create_user(
            email="alice@orga.com",
            full_name="Alice A",
            password="StrongPassword#2026",
        )
        org_a, _ = create_organization_with_owner(owner=user_a, name="Org Alpha")

        user_b = User.objects.create_user(
            email="bob@orgb.com",
            full_name="Bob B",
            password="StrongPassword#2026",
        )
        org_b, _ = create_organization_with_owner(owner=user_b, name="Org Beta")

        # Autentica como User A
        login_res = self.client.post(
            "/api/v1/auth/login/",
            {"email": "alice@orga.com", "password": "StrongPassword#2026"},
            format="json",
        )
        assert login_res.status_code == 200
        access_token = login_res.data["access"]

        # User A acessa sua própria Org A -> 200 OK
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Bearer {access_token}",
            HTTP_X_ORGANIZATION_ID=str(org_a.id),
        )
        ok_res = self.client.get("/api/v1/organizations/members/")
        assert ok_res.status_code == 200
        assert ok_res.data["count"] == 1

        # User A tenta acessar Org B (IDOR/BOLA) -> 403 Forbidden
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Bearer {access_token}",
            HTTP_X_ORGANIZATION_ID=str(org_b.id),
        )
        blocked_res = self.client.get("/api/v1/organizations/members/")
        assert blocked_res.status_code == 403
        assert blocked_res.json()["error"]["code"] == "tenant_access_denied"

    def test_invitation_flow_and_rbac_enforcement(self):
        owner = User.objects.create_user(
            email="owner@nexus.com",
            full_name="Owner User",
            password="StrongPassword#2026",
        )
        org, _ = create_organization_with_owner(owner=owner, name="Nexus Ops")

        viewer = User.objects.create_user(
            email="viewer@nexus.com",
            full_name="Viewer User",
            password="StrongPassword#2026",
        )

        # Owner convida Viewer
        owner_login = self.client.post(
            "/api/v1/auth/login/",
            {"email": "owner@nexus.com", "password": "StrongPassword#2026"},
            format="json",
        )
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Bearer {owner_login.data['access']}",
            HTTP_X_ORGANIZATION_ID=str(org.id),
        )
        invite_res = self.client.post(
            "/api/v1/organizations/invitations/",
            {"email": "viewer@nexus.com", "role_code": "VIEWER"},
            format="json",
        )
        assert invite_res.status_code == 201
        raw_token = invite_res.data["invite_token"]

        # Viewer aceita o convite
        viewer_login = self.client.post(
            "/api/v1/auth/login/",
            {"email": "viewer@nexus.com", "password": "StrongPassword#2026"},
            format="json",
        )
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Bearer {viewer_login.data['access']}",
        )
        accept_res = self.client.post(
            "/api/v1/auth/invitations/accept/",
            {"token": raw_token},
            format="json",
        )
        assert accept_res.status_code == 200
        assert accept_res.data["role"]["code"] == "VIEWER"

        # Viewer tenta convidar outro usuário (sem permissão members.manage) -> 403
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Bearer {viewer_login.data['access']}",
            HTTP_X_ORGANIZATION_ID=str(org.id),
        )
        forbidden_invite = self.client.post(
            "/api/v1/organizations/invitations/",
            {"email": "intruder@nexus.com", "role_code": "ADMIN"},
            format="json",
        )
        assert forbidden_invite.status_code == 403
