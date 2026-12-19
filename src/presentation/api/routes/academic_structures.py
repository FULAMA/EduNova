import sqlite3
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status

from src.academic.application.use_cases.manage_academic_structure import (
    ManageAcademicStructure,
)
from src.presentation.api.dependencies import get_manage_academic_structure_use_case
from src.presentation.api.dependencies.auth import get_tenant_context, require_role
from src.presentation.api.schemas.academic_structure import (
    AcademicClassStructureAssignmentInput,
    AcademicClassStructureAssignmentResponse,
    AcademicStructureCreateInput,
    AcademicStructureNodeInput,
    AcademicStructureNodeResponse,
    AcademicStructureResponse,
)
from src.shared.application.context.tenant_context import TenantContext


router = APIRouter(prefix="/academic-structures", tags=["Academic Structures"])


@router.get("", response_model=list[AcademicStructureResponse],
            dependencies=[Depends(require_role("ADMIN", "DIRECTION"))])
def list_structures(
    use_case: ManageAcademicStructure = Depends(get_manage_academic_structure_use_case),
    tenant: TenantContext = Depends(get_tenant_context),
):
    return use_case.list_profiles(tenant.tenant_id)


@router.post("", response_model=AcademicStructureResponse, status_code=status.HTTP_201_CREATED,
             dependencies=[Depends(require_role("ADMIN"))])
def create_structure(
    data: AcademicStructureCreateInput,
    use_case: ManageAcademicStructure = Depends(get_manage_academic_structure_use_case),
    tenant: TenantContext = Depends(get_tenant_context),
):
    try:
        return use_case.create_profile(tenant.tenant_id, data.name, data.template_key)
    except sqlite3.IntegrityError as exc:
        raise HTTPException(status_code=409, detail="Une structure de ce nom et de cette version existe déjà.") from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get("/{profile_id}", response_model=AcademicStructureResponse,
            dependencies=[Depends(require_role("ADMIN", "DIRECTION"))])
def get_structure(
    profile_id: UUID,
    use_case: ManageAcademicStructure = Depends(get_manage_academic_structure_use_case),
    tenant: TenantContext = Depends(get_tenant_context),
):
    try:
        return use_case.get_profile(tenant.tenant_id, profile_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/{profile_id}/nodes", response_model=AcademicStructureNodeResponse,
             status_code=status.HTTP_201_CREATED, dependencies=[Depends(require_role("ADMIN"))])
def add_structure_node(
    profile_id: UUID,
    data: AcademicStructureNodeInput,
    use_case: ManageAcademicStructure = Depends(get_manage_academic_structure_use_case),
    tenant: TenantContext = Depends(get_tenant_context),
):
    try:
        return use_case.add_node(
            tenant.tenant_id, profile_id, data.model_dump()
        )
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except sqlite3.IntegrityError as exc:
        raise HTTPException(status_code=409, detail="Ce code existe déjà ou la structure n'accepte plus de modifications.") from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.put("/{profile_id}/nodes/{node_id}", response_model=AcademicStructureNodeResponse,
            dependencies=[Depends(require_role("ADMIN"))])
def update_structure_node(
    profile_id: UUID,
    node_id: UUID,
    data: AcademicStructureNodeInput,
    use_case: ManageAcademicStructure = Depends(get_manage_academic_structure_use_case),
    tenant: TenantContext = Depends(get_tenant_context),
):
    try:
        return use_case.update_node(
            tenant.tenant_id, profile_id, node_id, data.model_dump()
        )
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except sqlite3.IntegrityError as exc:
        raise HTTPException(status_code=409, detail="Code déjà utilisé ou élément encore référencé.") from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.delete("/{profile_id}/nodes/{node_id}", status_code=status.HTTP_204_NO_CONTENT,
               dependencies=[Depends(require_role("ADMIN"))])
def delete_structure_node(
    profile_id: UUID,
    node_id: UUID,
    use_case: ManageAcademicStructure = Depends(get_manage_academic_structure_use_case),
    tenant: TenantContext = Depends(get_tenant_context),
):
    try:
        use_case.delete_node(tenant.tenant_id, profile_id, node_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except sqlite3.IntegrityError as exc:
        raise HTTPException(status_code=409, detail="Cet élément possède des sous-éléments ou des rattachements.") from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/{profile_id}/activate", response_model=AcademicStructureResponse,
             dependencies=[Depends(require_role("ADMIN"))])
def activate_structure(
    profile_id: UUID,
    use_case: ManageAcademicStructure = Depends(get_manage_academic_structure_use_case),
    tenant: TenantContext = Depends(get_tenant_context),
):
    try:
        return use_case.activate(tenant.tenant_id, profile_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except sqlite3.IntegrityError as exc:
        raise HTTPException(status_code=409, detail="Une autre structure est déjà active pour cet établissement.") from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/{profile_id}/archive", response_model=AcademicStructureResponse,
             dependencies=[Depends(require_role("ADMIN"))])
def archive_structure(
    profile_id: UUID,
    use_case: ManageAcademicStructure = Depends(get_manage_academic_structure_use_case),
    tenant: TenantContext = Depends(get_tenant_context),
):
    try:
        return use_case.archive(tenant.tenant_id, profile_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/classes/{class_id}/assignment",
             response_model=AcademicClassStructureAssignmentResponse,
             status_code=status.HTTP_201_CREATED,
             dependencies=[Depends(require_role("ADMIN", "DIRECTION"))])
def assign_class_to_grade(
    class_id: UUID,
    data: AcademicClassStructureAssignmentInput,
    use_case: ManageAcademicStructure = Depends(get_manage_academic_structure_use_case),
    tenant: TenantContext = Depends(get_tenant_context),
):
    try:
        return use_case.assign_class(
            tenant.tenant_id, data.profile_id, class_id, data.grade_node_id
        )
    except sqlite3.IntegrityError as exc:
        raise HTTPException(status_code=409, detail="Cette classe est déjà rattachée à ce niveau.") from exc
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get("/{profile_id}/class-assignments",
            response_model=list[dict],
            dependencies=[Depends(require_role("ADMIN", "DIRECTION"))])
def list_class_assignments(
    profile_id: UUID,
    use_case: ManageAcademicStructure = Depends(get_manage_academic_structure_use_case),
    tenant: TenantContext = Depends(get_tenant_context),
):
    try:
        return use_case.list_class_assignments(tenant.tenant_id, profile_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
