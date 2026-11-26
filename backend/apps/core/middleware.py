import uuid
from django.db import connection
from django.http import JsonResponse
from rest_framework.exceptions import AuthenticationFailed
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.exceptions import InvalidToken, TokenError
from apps.core.context import reset_tenant_context, set_tenant_context


class TenantContextMiddleware:
    """
    Resolve o usuário autenticado (sessão ou Bearer JWT) e o cabeçalho X-Organization-ID.
    Valida membership ativa, injeta o contexto no contextvars e aplica SET LOCAL no PostgreSQL
    para ativar políticas de Row-Level Security (RLS).
    """

    def __init__(self, get_response):
        self.get_response = get_response
        self.jwt_auth = JWTAuthentication()

    def _resolve_user(self, request):
        if getattr(request, "user", None) and request.user.is_authenticated:
            return request.user
        auth_header = request.headers.get("Authorization", "")
        if auth_header.startswith("Bearer "):
            try:
                auth_result = self.jwt_auth.authenticate(request)
                if auth_result is not None:
                    user, _ = auth_result
                    return user
            except (AuthenticationFailed, InvalidToken, TokenError):
                return None
        return None

    def _apply_postgres_rls(self, org_id: uuid.UUID):
        if connection.vendor == "postgresql":
            with connection.cursor() as cursor:
                cursor.execute("SELECT set_config('app.current_org_id', %s, true);", [str(org_id)])

    def __call__(self, request):
        user = self._resolve_user(request)
        raw_org_header = request.headers.get("X-Organization-ID", "").strip()

        org_id = None
        membership = None

        if user is not None and user.is_authenticated and raw_org_header:
            try:
                parsed_org_id = uuid.UUID(raw_org_header)
            except ValueError:
                return JsonResponse(
                    {
                        "error": {
                            "code": "invalid_organization_header",
                            "message": "Cabeçalho X-Organization-ID inválido.",
                            "status_code": 400,
                        }
                    },
                    status=400,
                )

            from apps.identity.models import Membership

            membership = (
                Membership.objects.select_related("organization", "role")
                .filter(
                    user=user,
                    organization_id=parsed_org_id,
                    status=Membership.Status.ACTIVE,
                    organization__is_active=True,
                )
                .first()
            )
            if membership is None:
                return JsonResponse(
                    {
                        "error": {
                            "code": "tenant_access_denied",
                            "message": "Você não possui acesso ativo à organização informada.",
                            "status_code": 403,
                        }
                    },
                    status=403,
                )
            org_id = membership.organization_id

        request.tenant_org = membership.organization if membership else None
        request.tenant_membership = membership

        tokens = set_tenant_context(
            org_id=org_id,
            user_id=user.id if (user and user.is_authenticated) else None,
        )
        try:
            if org_id is not None:
                self._apply_postgres_rls(org_id)
            return self.get_response(request)
        finally:
            reset_tenant_context(tokens)
