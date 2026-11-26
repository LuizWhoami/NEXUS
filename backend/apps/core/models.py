import uuid
from django.conf import settings
from django.db import models
from django.utils import timezone
from apps.core.context import get_current_org_id
from apps.core.exceptions import TenantContextMissingError


class UUIDModel(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    class Meta:
        abstract = True


class TimestampedModel(UUIDModel):
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class SoftDeleteQuerySet(models.QuerySet):
    def alive(self):
        return self.filter(deleted_at__isnull=True)

    def deleted(self):
        return self.filter(deleted_at__isnull=False)


class SoftDeleteModel(TimestampedModel):
    deleted_at = models.DateTimeField(null=True, blank=True, db_index=True)

    class Meta:
        abstract = True

    def soft_delete(self):
        self.deleted_at = timezone.now()
        self.save(update_fields=["deleted_at", "updated_at"])


class TenantQuerySet(SoftDeleteQuerySet):
    pass


class TenantManager(models.Manager):
    def get_queryset(self):
        org_id = get_current_org_id()
        if org_id is None:
            raise TenantContextMissingError(
                "Operação bloqueada: nenhuma organização ativa definida no contexto."
            )
        return TenantQuerySet(self.model, using=self._db).filter(
            organization_id=org_id,
            deleted_at__isnull=True,
        )


class TenantAwareModel(SoftDeleteModel):
    organization = models.ForeignKey(
        "identity.Organization",
        on_delete=models.CASCADE,
        related_name="%(app_label)s_%(class)s_set",
        db_index=True,
    )

    objects = TenantManager()
    unscoped = models.Manager()

    class Meta:
        abstract = True

    def save(self, *args, **kwargs):
        if not self.organization_id:
            org_id = get_current_org_id()
            if org_id is None:
                raise TenantContextMissingError(
                    "Não é possível persistir registro sem organização definida."
                )
            self.organization_id = org_id
        super().save(*args, **kwargs)


class AuditLog(TimestampedModel):
    organization = models.ForeignKey(
        "identity.Organization",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="audit_logs",
    )
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="audit_logs",
    )
    action = models.CharField(max_length=100, db_index=True)
    resource_type = models.CharField(max_length=80, db_index=True)
    resource_id = models.CharField(max_length=64, blank=True, default="")
    metadata = models.JSONField(default=dict, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["organization", "-created_at"]),
            models.Index(fields=["organization", "action"]),
        ]

    def __str__(self):
        return f"{self.action} ({self.resource_type}:{self.resource_id})"
