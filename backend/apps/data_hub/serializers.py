from rest_framework import serializers
from apps.data_hub.models import DataQualityReport, DataSource, ImportJob, ImportMapping, RawRecord


class ImportMappingSerializer(serializers.ModelSerializer):
    class Meta:
        model = ImportMapping
        fields = ("id", "name", "target_domain", "column_map", "transforms", "is_default", "updated_at")
        read_only_fields = ("id", "updated_at")


class DataSourceSerializer(serializers.ModelSerializer):
    mappings = ImportMappingSerializer(many=True, read_only=True)
    imports_count = serializers.IntegerField(source="import_jobs.count", read_only=True)

    class Meta:
        model = DataSource
        fields = (
            "id",
            "name",
            "source_type",
            "target_domain",
            "description",
            "config",
            "is_active",
            "imports_count",
            "mappings",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "imports_count", "mappings", "created_at", "updated_at")

    def validate_name(self, value):
        cleaned = value.strip()
        org = self.context["request"].tenant_org
        qs = DataSource.objects.filter(organization=org, name__iexact=cleaned)
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError("Já existe uma fonte de dados com este nome nesta organização.")
        return cleaned


class DataQualityReportSerializer(serializers.ModelSerializer):
    class Meta:
        model = DataQualityReport
        fields = (
            "id",
            "overall_score",
            "completeness_score",
            "validity_score",
            "uniqueness_score",
            "consistency_score",
            "methodology_version",
            "weights",
            "missing_fields_breakdown",
            "validation_issues_breakdown",
            "recommendations",
            "created_at",
        )
        read_only_fields = fields


class ImportJobSerializer(serializers.ModelSerializer):
    data_source_name = serializers.CharField(source="data_source.name", read_only=True)
    uploaded_by_email = serializers.EmailField(source="uploaded_by.email", read_only=True, default=None)
    quality_report = DataQualityReportSerializer(read_only=True)

    class Meta:
        model = ImportJob
        fields = (
            "id",
            "data_source",
            "data_source_name",
            "uploaded_by_email",
            "target_domain",
            "original_filename",
            "file_format",
            "file_hash",
            "file_size_bytes",
            "status",
            "detected_columns",
            "column_stats",
            "preview_rows",
            "applied_mapping",
            "total_rows",
            "valid_rows",
            "invalid_rows",
            "duplicate_rows",
            "imported_rows",
            "error_summary",
            "quality_report",
            "started_at",
            "finished_at",
            "created_at",
        )
        read_only_fields = fields


class RawRecordSerializer(serializers.ModelSerializer):
    class Meta:
        model = RawRecord
        fields = (
            "id",
            "row_number",
            "external_id",
            "raw_payload",
            "normalized_payload",
            "validation_errors",
            "is_valid",
            "is_duplicate",
            "duplicate_reason",
            "is_committed",
        )
        read_only_fields = fields


class UploadImportSerializer(serializers.Serializer):
    data_source_id = serializers.UUIDField()
    file = serializers.FileField()
    target_domain = serializers.ChoiceField(
        choices=DataSource.TargetDomain.choices,
        required=False,
    )


class MapAndValidateSerializer(serializers.Serializer):
    column_map = serializers.DictField(child=serializers.CharField(allow_blank=True))
    save_as_default = serializers.BooleanField(default=False)


class ConfirmImportSerializer(serializers.Serializer):
    commit_valid_only = serializers.BooleanField(default=False)


class StructuredIngestSerializer(serializers.Serializer):
    records = serializers.ListField(
        child=serializers.DictField(),
        min_length=1,
        max_length=5000,
    )
    commit_valid_only = serializers.BooleanField(default=True)
