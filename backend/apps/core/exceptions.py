from rest_framework import status
from rest_framework.exceptions import APIException
from rest_framework.response import Response
from rest_framework.views import exception_handler


class TenantContextMissingError(APIException):
    status_code = status.HTTP_400_BAD_REQUEST
    default_detail = "Contexto de organização ausente. Informe o cabeçalho X-Organization-ID."
    default_code = "tenant_context_missing"


class TenantAccessDeniedError(APIException):
    status_code = status.HTTP_403_FORBIDDEN
    default_detail = "Acesso negado à organização solicitada."
    default_code = "tenant_access_denied"


def nexus_exception_handler(exc, context):
    response = exception_handler(exc, context)
    if response is None:
        return None

    code = getattr(exc, "default_code", "error")
    if hasattr(exc, "get_codes"):
        codes = exc.get_codes()
        if isinstance(codes, str):
            code = codes

    detail = response.data
    message = "Erro ao processar a solicitação."
    if isinstance(detail, dict) and "detail" in detail:
        message = str(detail["detail"])
    elif isinstance(detail, list) and detail:
        message = str(detail[0])

    response.data = {
        "error": {
            "code": code,
            "message": message,
            "details": detail,
            "status_code": response.status_code,
        }
    }
    return response
