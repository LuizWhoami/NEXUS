from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers
from apps.core.models import AuditLog
from apps.identity.models import Invitation, Membership, Organization, Role, User


class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ("id", "email", "full_name", "created_at")
        read_only_fields = fields


class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, min_length=10)
    organization_name = serializers.CharField(write_only=True, required=False, allow_blank=True)

    class Meta:
        model = User
        fields = ("id", "email", "full_name", "password", "organization_name")
        read_only_fields = ("id",)

    def validate_email(self, value):
        normalized = value.strip().lower()
        if User.objects.filter(email=normalized).exists():
            raise serializers.ValidationError("Já existe uma conta cadastrada com este e-mail.")
        return normalized

    def validate_password(self, value):
        validate_password(value)
        return value

    def create(self, validated_data):
        validated_data.pop("organization_name", None)
        return User.objects.create_user(**validated_data)


class RoleSerializer(serializers.ModelSerializer):
    class Meta:
        model = Role
        fields = ("id", "code", "name", "permissions", "is_system")
        read_only_fields = fields


class OrganizationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Organization
        fields = ("id", "name", "slug", "segment", "currency", "timezone", "is_active", "created_at")
        read_only_fields = ("id", "slug", "is_active", "created_at")


class CreateOrganizationSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=150)
    segment = serializers.CharField(max_length=80, required=False, allow_blank=True, default="")
    currency = serializers.CharField(max_length=3, required=False, default="BRL")
    timezone = serializers.CharField(max_length=64, required=False, default="America/Sao_Paulo")


class MembershipSerializer(serializers.ModelSerializer):
    user = UserSerializer(read_only=True)
    organization = OrganizationSerializer(read_only=True)
    role = RoleSerializer(read_only=True)

    class Meta:
        model = Membership
        fields = ("id", "user", "organization", "role", "status", "is_default", "created_at")
        read_only_fields = fields


class UpdateMembershipRoleSerializer(serializers.Serializer):
    role_code = serializers.ChoiceField(choices=Role.SystemCode.choices)


class CreateInvitationSerializer(serializers.Serializer):
    email = serializers.EmailField()
    role_code = serializers.ChoiceField(
        choices=Role.SystemCode.choices,
        default=Role.SystemCode.ANALYST,
    )


class InvitationSerializer(serializers.ModelSerializer):
    role = RoleSerializer(read_only=True)

    class Meta:
        model = Invitation
        fields = ("id", "email", "role", "status", "expires_at", "created_at")
        read_only_fields = fields


class AcceptInvitationSerializer(serializers.Serializer):
    token = serializers.CharField()


class AuditLogSerializer(serializers.ModelSerializer):
    actor_email = serializers.EmailField(source="actor.email", read_only=True, default=None)

    class Meta:
        model = AuditLog
        fields = ("id", "actor_email", "action", "resource_type", "resource_id", "metadata", "created_at")
        read_only_fields = fields
