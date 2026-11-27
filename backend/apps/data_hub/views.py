from django.shortcuts import get_object_or_404
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from apps.core.permissions import HasOrganizationPermission, IsOrganizationMember
from apps.data_hub.models import DataSource, ImportJob, RawRecord
from apps.data_hub.serializers import (
    ConfirmImportSerializer,
    DataSourceSerializer,
    ImportJobSerializer,
    MapAndValidateSerializer,
    RawRecordSerializer,
    StructuredIngestSerializer,
    UploadImportSerializer,
)
from apps.data_hub.services.importer import (
    commit_import_job,
    create_import_from_upload,
    ingest_structured_records,
    map_and_validate_import_job,
)
from apps.data_hub.services.schemas import DOMAIN_SCHEMAS, get_schema_definition
from apps.identity.views import _get_client_ip


class DataSourceViewSet(viewsets.ModelViewSet):
    serializer_class = DataSourceSerializer
    permission_classes = [IsAuthenticated, IsOrganizationMember, HasOrganizationPermission]
    filterset_fields = ["source_type", "target_domain", "is_active"]
    search_fields = ["name", "description"]

    def get_permissions(self):
        if self.action in ("list", "retrieve", "schemas"):
            self.required_org_permission = "data_hub.read"
        else:
            self.required_org_permission = "data_hub.write"
        return super().get_permissions()

    def get_queryset(self):
        return DataSource.objects.filter(organization=self.request.tenant_org).order_by("-created_at")

    def perform_create(self, serializer):
        serializer.save(organization=self.request.tenant_org)

    def perform_destroy(self, instance):
        instance.soft_delete()

    @action(detail=False, methods=["get"], url_path="schemas")
    def schemas(self, request):
        return Response(
            {
                domain: get_schema_definition(domain)
                for domain in DOMAIN_SCHEMAS
            }
        )

    @action(detail=True, methods=["post"], url_path="ingest")
    def ingest(self, request, pk=None):
        data_source = self.get_object()
        serializer = StructuredIngestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        job = ingest_structured_records(
            organization=request.tenant_org,
            user=request.user,
            data_source=data_source,
            records=serializer.validated_data["records"],
            commit_valid_only=serializer.validated_data["commit_valid_only"],
            ip_address=_get_client_ip(request),
        )
        return Response(ImportJobSerializer(job).data, status=status.HTTP_201_CREATED)


class ImportJobViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = ImportJobSerializer
    permission_classes = [IsAuthenticated, IsOrganizationMember, HasOrganizationPermission]
    parser_classes = [MultiPartParser, FormParser, JSONParser]
    filterset_fields = ["status", "target_domain", "data_source"]
    search_fields = ["original_filename"]

    def get_permissions(self):
        if self.action in ("list", "retrieve", "records"):
            self.required_org_permission = "data_hub.read"
        else:
            self.required_org_permission = "data_hub.write"
        return super().get_permissions()

    def get_queryset(self):
        return (
            ImportJob.objects.select_related("data_source", "uploaded_by", "quality_report")
            .filter(organization=self.request.tenant_org)
            .order_by("-created_at")
        )

    @action(detail=False, methods=["post"], url_path="upload")
    def upload(self, request):
        serializer = UploadImportSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        data_source = get_object_or_404(
            DataSource,
            id=serializer.validated_data["data_source_id"],
            organization=request.tenant_org,
        )

        job, suggested_mapping = create_import_from_upload(
            organization=request.tenant_org,
            user=request.user,
            data_source=data_source,
            uploaded_file=serializer.validated_data["file"],
            target_domain=serializer.validated_data.get("target_domain"),
            ip_address=_get_client_ip(request),
        )
        return Response(
            {
                "import_job": ImportJobSerializer(job).data,
                "suggested_mapping": suggested_mapping,
            },
            status=status.HTTP_201_CREATED,
        )

    @action(detail=True, methods=["post"], url_path="map-and-validate")
    def map_and_validate(self, request, pk=None):
        job = self.get_object()
        serializer = MapAndValidateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        updated_job = map_and_validate_import_job(
            job=job,
            column_map=serializer.validated_data["column_map"],
            save_as_default=serializer.validated_data["save_as_default"],
            user=request.user,
        )
        return Response(ImportJobSerializer(updated_job).data, status=status.HTTP_200_OK)

    @action(detail=True, methods=["post"], url_path="confirm")
    def confirm(self, request, pk=None):
        job = self.get_object()
        serializer = ConfirmImportSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        completed_job = commit_import_job(
            job=job,
            commit_valid_only=serializer.validated_data["commit_valid_only"],
            user=request.user,
            ip_address=_get_client_ip(request),
        )
        return Response(ImportJobSerializer(completed_job).data, status=status.HTTP_200_OK)

    @action(detail=True, methods=["get"], url_path="records")
    def records(self, request, pk=None):
        job = self.get_object()
        qs = RawRecord.objects.filter(import_job=job).order_by("row_number")

        only_errors = request.query_params.get("only_errors", "").lower() in ("true", "1")
        if only_errors:
            qs = qs.filter(is_valid=False) | qs.filter(is_duplicate=True)

        page = self.paginate_queryset(qs)
        if page is not None:
            return self.get_paginated_response(RawRecordSerializer(page, many=True).data)
        return Response(RawRecordSerializer(qs, many=True).data)
