from rest_framework.permissions import BasePermission


class IsOrganizationMember(BasePermission):
    message = "É necessário selecionar uma organização ativa via cabeçalho X-Organization-ID."

    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and getattr(request, "tenant_membership", None) is not None
        )


class HasOrganizationPermission(BasePermission):
    """
    Verifica se o papel (Role) do membro na organização ativa contém a permissão exigida
    pelo atributo `required_org_permission` da view (ou wildcard '*').
    """

    message = "Você não possui permissão nesta organização para executar esta ação."

    def has_permission(self, request, view):
        membership = getattr(request, "tenant_membership", None)
        if not (request.user and request.user.is_authenticated and membership):
            return False

        required = getattr(view, "required_org_permission", None)
        if not required:
            return True

        granted = membership.role.permissions or []
        return "*" in granted or required in granted
