import sqlite3
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status

from src.academic.application.dto.assign_subject_to_class_request import (
    AssignSubjectToClassRequest,
)
from src.academic.application.use_cases.assign_option_to_class import (
    AssignOptionToClass,
)
from src.academic.application.use_cases.list_class_options import ListClassOptions
from src.academic.application.use_cases.list_academic_classes import ListAcademicClasses
from src.presentation.api.dependencies import (
    get_assign_option_to_class_use_case,
    get_assign_subject_to_class_use_case,
    get_create_academic_class_use_case,
    get_list_academic_classes_use_case,
    get_list_class_options_use_case,
)
from src.presentation.api.dependencies.auth import get_tenant_context, require_role
from src.presentation.api.schemas.academic_class import AcademicClassResponse
from src.presentation.api.schemas.academic_class_input import AcademicClassInput
from src.presentation.api.schemas.assign_subject_to_class import (
    AssignSubjectToClassRequestSchema,
)
from src.presentation.api.schemas.assign_subject_to_class_response import (
    AssignSubjectToClassResponseSchema,
)
from src.presentation.api.schemas.class_option import (
    ClassOptionInput,
    ClassOptionResponse,
)
from src.shared.application.context.tenant_context import TenantContext

router = APIRouter(prefix="/classes", tags=["Classes"])


@router.get(
    "",
    response_model=list[AcademicClassResponse],
    dependencies=[Depends(require_role("ADMIN", "DIRECTION"))],
)
def list_academic_classes(
    use_case: ListAcademicClasses = Depends(get_list_academic_classes_use_case),
    tenant_context: TenantContext = Depends(get_tenant_context),
) -> list[AcademicClassResponse]:
    return [
        AcademicClassResponse(
            id=academic_class.id,
            name=academic_class.name,
            active=academic_class.active,
        )
        for academic_class in use_case.execute(tenant_context.tenant_id)
    ]


@router.post(
    "",
    response_model=AcademicClassResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_role("ADMIN"))],
)
def create_academic_class(
    data: AcademicClassInput,
    use_case=Depends(get_create_academic_class_use_case),
    tenant_context: TenantContext = Depends(get_tenant_context),
) -> AcademicClassResponse:
    try:
        academic_class = use_case.execute(tenant_context.tenant_id, data.name)
    except sqlite3.IntegrityError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Une classe portant ce nom existe déjà dans cet établissement.",
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc
    return AcademicClassResponse(
        id=academic_class.id,
        name=academic_class.name,
        active=academic_class.active,
    )


@router.get(
    "/{class_id}/options",
    response_model=list[ClassOptionResponse],
    dependencies=[Depends(require_role("ADMIN", "DIRECTION"))],
)
def list_class_options(
    class_id: UUID,
    use_case: ListClassOptions = Depends(get_list_class_options_use_case),
    tenant_context: TenantContext = Depends(get_tenant_context),
) -> list[ClassOptionResponse]:
    try:
        items = use_case.execute(class_id, tenant_context.tenant_id)
    except LookupError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    return [
        ClassOptionResponse(
            id=item.id,
            academic_class_id=item.academic_class_id,
            academic_option_id=item.academic_option_id,
            active=item.active,
        )
        for item in items
    ]


@router.post(
    "/{class_id}/options",
    response_model=ClassOptionResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_role("ADMIN"))],
)
def assign_option_to_class(
    class_id: UUID,
    data: ClassOptionInput,
    use_case: AssignOptionToClass = Depends(get_assign_option_to_class_use_case),
    tenant_context: TenantContext = Depends(get_tenant_context),
) -> ClassOptionResponse:
    try:
        item = use_case.execute(
            tenant_context.tenant_id,
            class_id,
            data.academic_option_id,
        )
    except LookupError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except sqlite3.IntegrityError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cette option est déjà associée à cette classe.",
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    return ClassOptionResponse(
        id=item.id,
        academic_class_id=item.academic_class_id,
        academic_option_id=item.academic_option_id,
        active=item.active,
    )


@router.post(
    "/{class_id}/subjects",
    response_model=AssignSubjectToClassResponseSchema,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_role("ADMIN"))],
)
def assign_subject_to_class(
    class_id: UUID,
    data: AssignSubjectToClassRequestSchema,
    use_case=Depends(get_assign_subject_to_class_use_case),
    tenant_context: TenantContext = Depends(get_tenant_context),
) -> AssignSubjectToClassResponseSchema:
    try:
        result = use_case.execute(
            AssignSubjectToClassRequest(
                tenant_id=tenant_context.tenant_id,
                academic_class_id=class_id,
                subject_id=data.subject_id,
                coefficient=data.coefficient,
                academic_option_id=data.academic_option_id,
            )
        )
    except ValueError as exc:
        message = str(exc)
        if message in {
            "La classe académique n'existe pas",
            "La matière n'existe pas",
            "L'option académique n'appartient pas à cette classe",
        }:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=message,
            ) from exc
        if "déjà assignée" in message:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=message,
            ) from exc
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=message,
        ) from exc

    return AssignSubjectToClassResponseSchema(
        id=result.id,
        academic_class_id=result.academic_class_id,
        subject_id=result.subject_id,
        coefficient=result.coefficient,
        academic_option_id=result.academic_option_id,
        active=result.active,
    )
