from django.contrib import admin
from apps.data_hub.models import DataQualityReport, DataSource, ImportJob, ImportMapping, RawRecord


@admin.register(DataSource)
class DataSourceAdmin(admin.ModelAdmin):
    list_display = ("name", "source_type", "target_domain", "is_active", "organization")


@admin.register(ImportMapping)
class ImportMappingAdmin(admin.ModelAdmin):
    list_display = ("name", "data_source", "target_domain", "is_default", "organization")


@admin.register(ImportJob)
class ImportJobAdmin(admin.ModelAdmin):
    list_display = (
        "original_filename",
        "target_domain",
        "status",
        "total_rows",
        "valid_rows",
        "invalid_rows",
        "duplicate_rows",
        "organization",
    )


@admin.register(RawRecord)
class RawRecordAdmin(admin.ModelAdmin):
    list_display = ("import_job", "row_number", "external_id", "is_valid", "is_duplicate", "is_committed")


@admin.register(DataQualityReport)
class DataQualityReportAdmin(admin.ModelAdmin):
    list_display = (
        "import_job",
        "overall_score",
        "completeness_score",
        "validity_score",
        "uniqueness_score",
        "consistency_score",
    )
