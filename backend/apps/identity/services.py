from datetime import timedelta
import hashlib
import secrets
from django.db import transaction
from django.utils import timezone
from django.utils.text import slugify
from rest_framework.exceptions import ValidationError
from apps.core.models import AuditLog
from apps.identity.models import Invitation, Membership, Organization, Role, User


DEFAULT_SYSTEM_ROLES = {
    Role.SystemCode.OWNER: {
        "name": "Proprietário",
        "permissions": ["*"],
    },
    Role.SystemCode.ADMIN: {
        "name": "Administrador",
        "permissions": [
            "org.manage",
            "members.manage",
            "data_hub.write",
            "data_hub.read",
            "analytics.read",
            "reports.export",
            "ai.use",
        ],
    },
    Role.SystemCode.ANALYST: {
        "name": "Analista",
        "permissions": [
            "data_hub.write",
            "data_hub.read",
            "analytics.read",
            "reports.export",
            "ai.use",
        ],
    },
    Role.SystemCode.VIEWER: {
        "name": "Visualizador",
        "permissions": [
            "data_hub.read",
            "analytics.read",
        ],
    },
}


def ensure_system_roles() -> dict[str, Role]:
    roles = {}
    for code, spec in DEFAULT_SYSTEM_ROLES.items():
        role, _ = Role.objects.get_or_create(
            organization=None,
            code=code,
            defaults={
                "name": spec["name"],
                "permissions": spec["permissions"],
                "is_system": True,
            },
        )
        roles[code] = role
    return roles


def record_audit_log(
    *,
    action: str,
    resource_type: str,
    resource_id: str = "",
    organization: Organization | None = None,
    actor: User | None = None,
    metadata: dict | None = None,
    ip_address: str | None = None,
) -> AuditLog:
    return AuditLog.objects.create(
        organization=organization,
        actor=actor,
        action=action,
        resource_type=resource_type,
        resource_id=str(resource_id),
        metadata=metadata or {},
        ip_address=ip_address,
    )


def _generate_unique_slug(base_name: str) -> str:
    base_slug = slugify(base_name)[:140] or "org"
    candidate = base_slug
    counter = 1
    while Organization.objects.filter(slug=candidate).exists():
        counter += 1
        candidate = f"{base_slug}-{counter}"
    return candidate


@transaction.atomic
def create_organization_with_owner(
    *,
    owner: User,
    name: str,
    segment: str = "",
    currency: str = "BRL",
    timezone_name: str = "America/Sao_Paulo",
    ip_address: str | None = None,
) -> tuple[Organization, Membership]:
    roles = ensure_system_roles()
    has_other_orgs = Membership.objects.filter(user=owner).exists()

    org = Organization.objects.create(
        name=name.strip(),
        slug=_generate_unique_slug(name),
        segment=segment.strip(),
        currency=currency.upper(),
        timezone=timezone_name,
    )
    membership = Membership.objects.create(
        user=owner,
        organization=org,
        role=roles[Role.SystemCode.OWNER],
        status=Membership.Status.ACTIVE,
        is_default=not has_other_orgs,
    )
    record_audit_log(
        action="organization.created",
        resource_type="Organization",
        resource_id=str(org.id),
        organization=org,
        actor=owner,
        metadata={"name": org.name, "slug": org.slug},
        ip_address=ip_address,
    )
    return org, membership


def _hash_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


@transaction.atomic
def create_invitation(
    *,
    organization: Organization,
    email: str,
    role_code: str,
    invited_by: User,
    expires_in_days: int = 7,
    ip_address: str | None = None,
) -> tuple[Invitation, str]:
    normalized_email = email.strip().lower()
    if Membership.objects.filter(
        organization=organization,
        user__email=normalized_email,
        status=Membership.Status.ACTIVE,
    ).exists():
        raise ValidationError({"email": "Este usuário já é membro ativo desta organização."})

    roles = ensure_system_roles()
    role = (
        Role.objects.filter(organization=organization, code=role_code).first()
        or roles.get(role_code)
    )
    if role is None:
        raise ValidationError({"role_code": "Papel (role) inválido."})

    raw_token = secrets.token_urlsafe(32)
    invitation = Invitation.objects.create(
        organization=organization,
        email=normalized_email,
        role=role,
        invited_by=invited_by,
        token_hash=_hash_token(raw_token),
        expires_at=timezone.now() + timedelta(days=expires_in_days),
    )
    record_audit_log(
        action="member.invited",
        resource_type="Invitation",
        resource_id=str(invitation.id),
        organization=organization,
        actor=invited_by,
        metadata={"invited_email": normalized_email, "role": role.code},
        ip_address=ip_address,
    )
    return invitation, raw_token


@transaction.atomic
def accept_invitation(
    *,
    raw_token: str,
    user: User,
    ip_address: str | None = None,
) -> Membership:
    token_hash = _hash_token(raw_token.strip())
    invitation = (
        Invitation.objects.select_related("organization", "role")
        .filter(token_hash=token_hash)
        .first()
    )
    if invitation is None or not invitation.is_valid:
        raise ValidationError({"token": "Convite inválido ou expirado."})

    if invitation.email.lower() != user.email.lower():
        raise ValidationError({"token": "Este convite pertence a outro endereço de e-mail."})

    has_other_orgs = Membership.objects.filter(user=user).exists()
    membership, _ = Membership.objects.update_or_create(
        user=user,
        organization=invitation.organization,
        defaults={
            "role": invitation.role,
            "status": Membership.Status.ACTIVE,
            "is_default": not has_other_orgs,
        },
    )
    invitation.status = Invitation.Status.ACCEPTED
    invitation.accepted_at = timezone.now()
    invitation.save(update_fields=["status", "accepted_at", "updated_at"])

    record_audit_log(
        action="member.joined",
        resource_type="Membership",
        resource_id=str(membership.id),
        organization=invitation.organization,
        actor=user,
        metadata={"role": invitation.role.code},
        ip_address=ip_address,
    )
    return membership
