import hashlib
import logging
import os
from datetime import datetime, timezone
from uuid import UUID, uuid4

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware

from src.academic.application.use_cases.add_subject_result import AddSubjectResult
from src.academic.application.use_cases.analyze_academic_risk import AnalyzeAcademicRisk
from src.academic.application.use_cases.analyze_student_academic_record import (
    AnalyzeStudentAcademicRecord,
)
from src.academic.application.use_cases.assign_subject_to_class import (
    AssignSubjectToClass,
)
from src.academic.application.use_cases.create_academic_record import (
    CreateAcademicRecord,
)
from src.academic.application.use_cases.list_students import ListStudents
from src.academic.application.use_cases.get_student import GetStudent
from src.identity.application.use_cases.enable_two_factor import EnableTwoFactor
from src.identity.application.use_cases.login_user import LoginUser
from src.identity.application.use_cases.login_with_google import LoginWithGoogle
from src.identity.application.use_cases.link_google_identity import LinkGoogleIdentity
from src.identity.application.use_cases.refresh_access_token import RefreshAccessToken
from src.identity.application.use_cases.register_user import RegisterUser
from src.identity.application.use_cases.verify_login_two_factor import (
    VerifyLoginTwoFactor,
)
from src.identity.application.use_cases.verify_two_factor import VerifyTwoFactor

from src.presentation.api.container import ApplicationContainer
from src.presentation.api.routes.assessments import router as assessments_router
from src.presentation.api.dependencies import (
    get_add_subject_result_use_case,
    get_analyze_academic_risk_use_case,
    get_analyze_student_academic_record_use_case,
    get_assign_subject_to_class_use_case,
    get_create_academic_record_use_case,
    get_validate_academic_record_use_case,
    get_correct_academic_record_use_case,
    get_student_academic_record_repository,
    get_enable_two_factor_use_case,
    get_jwt_service,
    get_membership_repository,
    get_tenant_repository,
    get_user_repository,
    get_login_user_use_case,
    get_login_with_google_use_case,
    get_link_google_identity_use_case,
    get_issue_google_nonce_use_case,
    get_list_students_use_case,
    get_student_repository,
    get_list_student_academic_periods_use_case,
    get_list_eligible_student_periods_use_case,
    get_list_eligible_student_subjects_use_case,
    get_list_subjects_use_case,
    get_create_subject_use_case,
    get_update_subject_use_case,
    get_list_academic_periods_use_case,
    get_create_academic_period_use_case,
    get_create_academic_calendar_use_case,
    get_list_academic_calendars_use_case,
    get_change_academic_period_status_use_case,
    get_list_academic_classes_use_case,
    get_create_academic_class_use_case,
    get_manage_academic_structure_use_case,
    get_manage_academic_policies_use_case,
    get_annual_review_service,
    get_create_academic_option_use_case,
    get_list_academic_options_use_case,
    get_assign_option_to_class_use_case,
    get_list_class_options_use_case,
    get_create_academic_year_use_case,
    get_list_academic_years_use_case,
    get_change_academic_year_status_use_case,
    get_create_student_assignment_use_case,
    get_list_student_assignments_use_case,
    get_change_student_assignment_status_use_case,
    get_record_attendance_use_case,
    get_get_attendance_roster_use_case,
    get_preview_student_import_use_case,
    get_commit_student_import_use_case,
    get_record_class_attendance_use_case,
    get_create_announcement_use_case,
    get_publish_announcement_use_case,
    get_archive_announcement_use_case,
    get_list_all_announcements_use_case,
    get_list_published_announcements_use_case,
    get_list_class_attendance_use_case,
    get_get_attendance_statistics_use_case,
    get_correct_attendance_use_case,
    get_analyze_student_academic_risk_use_case,
    get_list_student_attendance_use_case,
    get_billing_service,
    get_prepare_deliberation_use_case,
    get_student_deliberation_use_case,
    get_apply_student_promotion_use_case,
    get_validate_deliberation_use_case,
    get_get_student_use_case,
    get_create_student_use_case,
    get_update_student_use_case,
    get_direction_dashboard_use_case,
    get_logout_user_use_case,
    get_rate_limiter,
    get_refresh_access_token_use_case,
    get_register_user_use_case,
    get_register_establishment_use_case,
    get_select_tenant_context_use_case,
    get_verify_login_two_factor_use_case,
    get_verify_two_factor_use_case,
    get_link_student_account_use_case,
    get_student_portal_profile_use_case,
    get_manage_student_account_invitation_use_case,
    get_prepare_report_card_use_case,
    get_publish_report_card_use_case,
    get_submit_grade_dispute_use_case,
    get_review_grade_dispute_use_case,
    get_resolve_grade_dispute_use_case,
    get_list_grade_disputes_use_case,
    get_parent_student_link_repository,
    get_student_user_link_repository,
    get_link_parent_student_use_case,
    get_list_parent_children_use_case,
    get_teacher_assignment_repository,
    get_assessment_repository,
    get_assign_teacher_use_case,
    get_list_teacher_assignments_use_case,
    get_create_timetable_session_use_case,
    get_publish_timetable_session_use_case,
    get_list_timetable_sessions_use_case,
    get_list_timetable_class_options_use_case,
    get_revoke_teacher_assignment_use_case,
    get_generate_report_card_ai_feedback_use_case,
    get_generate_student_risk_ai_diagnosis_use_case,
    get_generate_parent_portal_ai_summary_use_case,
    get_list_student_report_cards_use_case,
    get_student_report_card_use_case,
    get_correct_report_card_use_case,
    get_report_card_repository,
    get_school_profile_use_case,
    update_school_profile_use_case,
    get_lifecycle_audit_repository,
    get_change_student_status_use_case,
    get_enroll_student_use_case,
    get_transfer_enrollment_use_case,
    get_change_enrollment_status_use_case,
    get_list_student_enrollments_use_case,
    get_reject_deliberation_use_case,
    get_assign_membership_role_use_case,
    get_list_tenant_memberships_use_case,
    get_change_membership_status_use_case,
    get_container,
    get_admissions_use_case,
    get_activate_student_account_invitation_use_case,
)

from src.presentation.api.routes.academic_records import (
    router as academic_records_router,
)
from src.presentation.api.routes.academic_catalogues import router as academic_catalogues_router
from src.presentation.api.routes.academic_structures import router as academic_structures_router
from src.presentation.api.routes.academic_policies import router as academic_policies_router
from src.presentation.api.routes.annual_reviews import router as annual_reviews_router
from src.presentation.api.routes.academic_risk import (
    router as academic_risk_router,
)
from src.presentation.api.routes.auth import router as auth_router
from src.presentation.api.routes.communications import router as communications_router
from src.presentation.api.routes.classes import router as classes_router
from src.presentation.api.routes.students import router as students_router
from src.presentation.api.routes.student_guardians import router as student_guardians_router
from src.presentation.api.routes.student_documents import router as student_documents_router
from src.presentation.api.routes.issued_school_documents import router as issued_school_documents_router
from src.presentation.api.routes.school_document_requests import router as school_document_requests_router
from src.presentation.api.routes.academic_years import router as academic_years_router
from src.presentation.api.routes.academic_calendars import router as academic_calendars_router
from src.presentation.api.routes.student_assignments import router as student_assignments_router
from src.presentation.api.routes.attendance import router as attendance_router
from src.presentation.api.routes.billing import router as billing_router
from src.presentation.api.routes.dashboard import router as dashboard_router
from src.presentation.api.routes.student_portal import router as student_portal_router
from src.presentation.api.routes.report_cards import router as report_cards_router
from src.presentation.api.routes.school_profile import router as school_profile_router
from src.presentation.api.routes.audit import router as audit_router
from src.presentation.api.routes.enrollments import router as enrollments_router
from src.presentation.api.routes.admissions import router as admissions_router
from src.presentation.api.routes.memberships import router as memberships_router
from src.presentation.api.routes.hr import router as hr_router
from src.presentation.api.routes.payroll import router as payroll_router
from src.presentation.api.routes.permissions import router as permissions_router
from src.presentation.api.routes.direction_copilot import router as direction_copilot_router
from src.presentation.api.routes.secretariat import router as secretariat_router
from src.presentation.api.routes.financial_intelligence import router as financial_intelligence_router
from src.presentation.api.routes.student_support import router as student_support_router
from src.presentation.api.routes.grade_disputes import router as grade_disputes_router
from src.presentation.api.routes.parent_portal import router as parent_portal_router
from src.presentation.api.routes.teacher_assignments import router as teacher_assignments_router
from src.presentation.api.routes.timetable import router as timetable_router, class_options_router as timetable_class_options_router
from src.presentation.api.routes.ai_pedagogical import router as ai_pedagogical_router
from src.presentation.api.routes.platform_control import router as platform_control_router
from src.presentation.api.routes.intelligence import router as intelligence_router
from src.presentation.api.routes.custom_modules import router as custom_modules_router


def create_app(
    container: ApplicationContainer | None = None,
    database_path: str = ":memory:",
    analyze_student_academic_record_use_case: AnalyzeStudentAcademicRecord | None = None,
    add_subject_result_use_case: AddSubjectResult | None = None,
    create_academic_record_use_case: CreateAcademicRecord | None = None,
    assign_subject_to_class_use_case: AssignSubjectToClass | None = None,
    analyze_academic_risk_use_case: AnalyzeAcademicRisk | None = None,
    enable_two_factor_use_case: EnableTwoFactor | None = None,
    verify_two_factor_use_case: VerifyTwoFactor | None = None,
    verify_login_two_factor_use_case: VerifyLoginTwoFactor | None = None,
    register_user_use_case: RegisterUser | None = None,
    login_user_use_case: LoginUser | None = None,
    login_with_google_use_case: LoginWithGoogle | None = None,
    link_google_identity_use_case: LinkGoogleIdentity | None = None,
    refresh_access_token_use_case: RefreshAccessToken | None = None,
    list_students_use_case: ListStudents | None = None,
    get_student_use_case: GetStudent | None = None,
) -> FastAPI:

    if container is None:
        if database_path == ":memory:":
            database_path = os.getenv(
                "EDUNOVA_DATABASE_PATH",
                database_path,
            )
        container = ApplicationContainer(database_path=database_path)

    app = FastAPI(
        title="EduNova API",
        description="API REST du systeme academique EduNova",
        version="1.0.0",
        docs_url=None if container._settings.environment == "production" else "/docs",
        redoc_url=None if container._settings.environment == "production" else "/redoc",
        openapi_url=None if container._settings.environment == "production" else "/openapi.json",
    )

    @app.exception_handler(Exception)
    async def capture_unhandled_exception(request: Request, exc: Exception):
        route = request.scope.get("route")
        route_path = getattr(route, "path", "unmatched")
        tenant_id = None
        authorization = request.headers.get("authorization", "")
        if authorization.lower().startswith("bearer "):
            try:
                claims = container._jwt_service().decode_token(authorization[7:].strip())
                if claims.get("type") == "access" and claims.get("tenant_id"):
                    candidate = UUID(claims["tenant_id"])
                    with container._database.connect() as connection:
                        exists = connection.execute(
                            "SELECT 1 FROM tenants WHERE id=?", (str(candidate),)
                        ).fetchone()
                    if exists:
                        tenant_id = str(candidate)
            except (ValueError, TypeError, KeyError):
                tenant_id = None

        fingerprint = hashlib.sha256(
            (type(exc).__name__ + "|" + request.method + "|" + route_path).encode("utf-8")
        ).hexdigest()
        incident_id = str(uuid4())
        now = datetime.now(timezone.utc).isoformat()
        try:
            with container._database.connect() as connection:
                existing = connection.execute(
                    "SELECT id FROM platform_incidents WHERE tenant_id IS ? AND fingerprint=? "
                    "AND status IN ('OPEN','ACKNOWLEDGED')",
                    (tenant_id, fingerprint),
                ).fetchone()
                if existing:
                    incident_id = existing["id"]
                    connection.execute(
                        "UPDATE platform_incidents SET occurrence_count=occurrence_count+1,last_seen_at=? WHERE id=?",
                        (now, incident_id),
                    )
                else:
                    connection.execute(
                        "INSERT INTO platform_incidents "
                        "(id,tenant_id,source,severity,title,fingerprint,status,occurrence_count,first_seen_at,last_seen_at) "
                        "VALUES(?,?, 'API','HIGH', ?,?,'OPEN',1,?,?)",
                        (
                            incident_id, tenant_id,
                            "Unhandled API exception: " + type(exc).__name__,
                            fingerprint, now, now,
                        ),
                    )
        except Exception:
            # Incident telemetry must never mask the original application failure.
            logging.getLogger(__name__).exception(
                "Failed to persist API incident telemetry."
            )

        return JSONResponse(
            status_code=500,
            content={
                "detail": "Une erreur interne est survenue.",
                "incident_id": incident_id,
            },
        )
    app.dependency_overrides[get_container] = lambda: container
    app.dependency_overrides[get_admissions_use_case] = container.manage_admissions
    app.dependency_overrides[get_jwt_service] = container._jwt_service
    app.dependency_overrides[get_user_repository] = container._user_repository

    close_database = getattr(container._database, "close", None)
    if callable(close_database):
        app.router.add_event_handler("shutdown", close_database)
    app.dependency_overrides[get_issue_google_nonce_use_case] = container.issue_google_nonce
    app.dependency_overrides[get_tenant_repository] = container._tenant_repository
    app.dependency_overrides[get_membership_repository] = container._membership_repository
    app.dependency_overrides[get_link_student_account_use_case] = container.link_student_account
    app.dependency_overrides[get_student_portal_profile_use_case] = container.get_student_portal_profile
    app.dependency_overrides[get_manage_student_account_invitation_use_case] = container.manage_student_account_invitation
    app.dependency_overrides[get_activate_student_account_invitation_use_case] = container.activate_student_account_invitation
    app.dependency_overrides[get_prepare_report_card_use_case] = container.prepare_report_card
    app.dependency_overrides[get_publish_report_card_use_case] = container.publish_report_card
    app.dependency_overrides[get_list_student_report_cards_use_case] = container.list_student_report_cards
    app.dependency_overrides[get_student_report_card_use_case] = container.get_student_report_card
    app.dependency_overrides[get_correct_report_card_use_case] = container.correct_report_card
    app.dependency_overrides[get_report_card_repository] = container._report_card_repository

    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(container._settings.cors_allowed_origins),
        allow_origin_regex=(
            r"http://127\.0\.0\.1:\d+"
            if container._settings.environment in {"development", "test"}
            else None
        ),
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "Origin"],
    )

    @app.middleware("http")
    async def add_security_headers(
        request: Request,
        call_next,
    ):
        response = await call_next(request)

        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Permissions-Policy"] = (
            "geolocation=(), microphone=(), camera=()"
        )
        content_type = response.headers.get("content-type", "")
        if not content_type.startswith("text/html"):
            response.headers.setdefault(
                "Content-Security-Policy",
                "default-src 'none'; frame-ancestors 'none'",
            )
            response.headers.setdefault("Cache-Control", "no-store")

        if container._settings.environment == "production":
            response.headers["Strict-Transport-Security"] = (
                "max-age=31536000; includeSubDomains"
            )

        return response
    @app.get("/health")
    def health_check() -> dict[str, str]:
        return {
            "status": "ok",
            "application": "EduNova",
        }

    if analyze_student_academic_record_use_case is not None:
        app.dependency_overrides[
            get_analyze_student_academic_record_use_case
        ] = lambda: analyze_student_academic_record_use_case
    else:
        app.dependency_overrides[
            get_analyze_student_academic_record_use_case
        ] = container.analyze_student_academic_record

    if add_subject_result_use_case is not None:
        app.dependency_overrides[
            get_add_subject_result_use_case
        ] = lambda: add_subject_result_use_case
    else:
        app.dependency_overrides[
            get_add_subject_result_use_case
        ] = container.add_subject_result

    if create_academic_record_use_case is not None:
        app.dependency_overrides[
            get_create_academic_record_use_case
        ] = lambda: create_academic_record_use_case
    else:
        app.dependency_overrides[
            get_create_academic_record_use_case
        ] = container.create_academic_record

    app.dependency_overrides[
        get_validate_academic_record_use_case
    ] = container.validate_academic_record
    app.dependency_overrides[
        get_correct_academic_record_use_case
    ] = container.correct_academic_record

    if list_students_use_case is not None:
        app.dependency_overrides[
            get_list_students_use_case
        ] = lambda: list_students_use_case
    else:
        app.dependency_overrides[
            get_list_students_use_case
        ] = container.list_students

    app.dependency_overrides[
        get_list_student_academic_periods_use_case
    ] = container.list_student_academic_periods
    app.dependency_overrides[get_list_eligible_student_periods_use_case] = container.list_eligible_student_periods
    app.dependency_overrides[get_list_eligible_student_subjects_use_case] = container.list_eligible_student_subjects
    app.dependency_overrides[get_list_subjects_use_case] = container.list_subjects
    app.dependency_overrides[get_create_subject_use_case] = container.create_subject
    app.dependency_overrides[get_update_subject_use_case] = container.update_subject
    app.dependency_overrides[get_list_academic_periods_use_case] = container.list_academic_periods
    app.dependency_overrides[get_create_academic_period_use_case] = container.create_academic_period
    app.dependency_overrides[get_create_academic_calendar_use_case] = container.create_academic_calendar
    app.dependency_overrides[get_list_academic_calendars_use_case] = container.list_academic_calendars
    app.dependency_overrides[get_change_academic_period_status_use_case] = container.change_academic_period_status
    app.dependency_overrides[get_list_academic_classes_use_case] = container.list_academic_classes
    app.dependency_overrides[get_create_academic_class_use_case] = container.create_academic_class
    app.dependency_overrides[get_manage_academic_structure_use_case] = container.manage_academic_structure
    app.dependency_overrides[get_manage_academic_policies_use_case] = container.manage_academic_policies
    app.dependency_overrides[get_annual_review_service] = container.annual_review_service
    app.dependency_overrides[get_create_academic_option_use_case] = container.create_academic_option
    app.dependency_overrides[get_list_academic_options_use_case] = container.list_academic_options
    app.dependency_overrides[get_assign_option_to_class_use_case] = container.assign_option_to_class
    app.dependency_overrides[get_list_class_options_use_case] = container.list_class_options
    app.dependency_overrides[get_create_academic_year_use_case] = container.create_academic_year
    app.dependency_overrides[get_list_academic_years_use_case] = container.list_academic_years
    app.dependency_overrides[get_change_academic_year_status_use_case] = container.change_academic_year_status
    app.dependency_overrides[get_create_student_assignment_use_case] = container.create_student_assignment
    app.dependency_overrides[get_list_student_assignments_use_case] = container.list_student_assignments
    app.dependency_overrides[get_change_student_assignment_status_use_case] = container.change_student_assignment_status
    app.dependency_overrides[get_student_academic_record_repository] = container._student_academic_record_repository

    if get_student_use_case is not None:
        app.dependency_overrides[
            get_get_student_use_case
        ] = lambda: get_student_use_case
    else:
        app.dependency_overrides[
            get_get_student_use_case
        ] = container.get_student

    app.dependency_overrides[get_create_student_use_case] = container.create_student
    app.dependency_overrides[get_update_student_use_case] = container.update_student
    app.dependency_overrides[get_direction_dashboard_use_case] = (
        container.get_direction_dashboard
    )

    if assign_subject_to_class_use_case is not None:
        app.dependency_overrides[
            get_assign_subject_to_class_use_case
        ] = lambda: assign_subject_to_class_use_case
    else:
        app.dependency_overrides[
            get_assign_subject_to_class_use_case
        ] = container.assign_subject_to_class

    if analyze_academic_risk_use_case is not None:
        app.dependency_overrides[
            get_analyze_academic_risk_use_case
        ] = lambda: analyze_academic_risk_use_case
    else:
        app.dependency_overrides[
            get_analyze_academic_risk_use_case
        ] = container.analyze_academic_risk

    if enable_two_factor_use_case is not None:
        app.dependency_overrides[
            get_enable_two_factor_use_case
        ] = lambda: enable_two_factor_use_case
    else:
        app.dependency_overrides[
            get_enable_two_factor_use_case
        ] = container.enable_two_factor

    if verify_two_factor_use_case is not None:
        app.dependency_overrides[
            get_verify_two_factor_use_case
        ] = lambda: verify_two_factor_use_case
    else:
        app.dependency_overrides[
            get_verify_two_factor_use_case
        ] = container.verify_two_factor

    if verify_login_two_factor_use_case is not None:
        app.dependency_overrides[
            get_verify_login_two_factor_use_case
        ] = lambda: verify_login_two_factor_use_case
    else:
        app.dependency_overrides[
            get_verify_login_two_factor_use_case
        ] = container.verify_login_two_factor

    if register_user_use_case is not None:
        app.dependency_overrides[
            get_register_user_use_case
        ] = lambda: register_user_use_case
    else:
        app.dependency_overrides[
            get_register_user_use_case
        ] = container.register_user

    if login_user_use_case is not None:
        app.dependency_overrides[
            get_login_user_use_case
        ] = lambda: login_user_use_case
    else:
        app.dependency_overrides[
            get_login_user_use_case
        ] = container.login_user

    if login_with_google_use_case is not None:
        app.dependency_overrides[
            get_login_with_google_use_case
        ] = lambda: login_with_google_use_case
    else:
        app.dependency_overrides[
            get_login_with_google_use_case
        ] = container.login_with_google

    if link_google_identity_use_case is not None:
        app.dependency_overrides[
            get_link_google_identity_use_case
        ] = lambda: link_google_identity_use_case
    else:
        app.dependency_overrides[
            get_link_google_identity_use_case
        ] = container.link_google_identity

    if refresh_access_token_use_case is not None:
        app.dependency_overrides[
            get_refresh_access_token_use_case
        ] = lambda: refresh_access_token_use_case
    else:
        app.dependency_overrides[
            get_refresh_access_token_use_case
        ] = container.refresh_access_token

    app.dependency_overrides[get_logout_user_use_case] = container.logout_user
    app.dependency_overrides[get_rate_limiter] = container.rate_limiter
    app.dependency_overrides[get_register_establishment_use_case] = container.register_establishment
    app.dependency_overrides[get_select_tenant_context_use_case] = container.select_tenant_context

    app.include_router(academic_records_router)
    app.include_router(academic_catalogues_router)
    app.include_router(academic_structures_router)
    app.include_router(academic_policies_router)
    app.include_router(annual_reviews_router)
    app.include_router(classes_router)
    app.include_router(academic_risk_router)
    app.include_router(auth_router)
    app.include_router(communications_router)
    app.include_router(students_router)
    app.include_router(student_guardians_router)
    app.include_router(student_documents_router)
    app.include_router(issued_school_documents_router)
    app.include_router(school_document_requests_router)
    app.include_router(academic_years_router)
    app.include_router(academic_calendars_router)
    app.include_router(student_assignments_router)
    app.dependency_overrides[get_create_announcement_use_case] = container.create_announcement
    app.dependency_overrides[get_publish_announcement_use_case] = container.publish_announcement
    app.dependency_overrides[get_archive_announcement_use_case] = container.archive_announcement
    app.dependency_overrides[get_list_all_announcements_use_case] = container.list_all_announcements
    app.dependency_overrides[get_list_published_announcements_use_case] = container.list_published_announcements
    app.dependency_overrides[get_record_attendance_use_case] = container.record_attendance
    app.dependency_overrides[get_preview_student_import_use_case] = container.preview_student_import
    app.dependency_overrides[get_commit_student_import_use_case] = container.commit_student_import
    app.dependency_overrides[get_get_attendance_roster_use_case] = container.get_attendance_roster
    app.dependency_overrides[get_record_class_attendance_use_case] = container.record_class_attendance
    app.dependency_overrides[get_billing_service] = container.billing_service
    app.dependency_overrides[get_list_class_attendance_use_case] = container.list_class_attendance
    app.dependency_overrides[get_get_attendance_statistics_use_case] = container.get_attendance_statistics
    app.dependency_overrides[get_correct_attendance_use_case] = container.correct_attendance
    app.dependency_overrides[get_analyze_student_academic_risk_use_case] = container.analyze_student_academic_risk
    app.dependency_overrides[get_list_student_attendance_use_case] = container.list_student_attendance
    app.dependency_overrides[get_prepare_deliberation_use_case] = container.prepare_deliberation
    app.dependency_overrides[get_student_deliberation_use_case] = container.get_student_deliberation
    app.dependency_overrides[get_apply_student_promotion_use_case] = container.apply_student_promotion
    app.dependency_overrides[get_validate_deliberation_use_case] = container.validate_deliberation
    app.dependency_overrides[get_submit_grade_dispute_use_case] = container.submit_grade_dispute
    app.dependency_overrides[get_review_grade_dispute_use_case] = container.review_grade_dispute
    app.dependency_overrides[get_resolve_grade_dispute_use_case] = container.resolve_grade_dispute
    app.dependency_overrides[get_list_grade_disputes_use_case] = container.list_grade_disputes
    app.dependency_overrides[get_parent_student_link_repository] = container._parent_student_link_repository
    app.dependency_overrides[get_student_user_link_repository] = container._student_user_link_repository
    app.dependency_overrides[get_student_repository] = container._student_repository
    app.dependency_overrides[get_link_parent_student_use_case] = container.link_parent_student
    app.dependency_overrides[get_list_parent_children_use_case] = container.list_parent_children
    app.dependency_overrides[get_teacher_assignment_repository] = container._teacher_assignment_repository
    app.dependency_overrides[get_assessment_repository] = container._assessment_repository
    app.dependency_overrides[get_assign_teacher_use_case] = container.assign_teacher
    app.dependency_overrides[get_list_teacher_assignments_use_case] = container.list_teacher_assignments
    app.dependency_overrides[get_revoke_teacher_assignment_use_case] = container.revoke_teacher_assignment
    app.dependency_overrides[get_create_timetable_session_use_case] = container.create_timetable_session
    app.dependency_overrides[get_publish_timetable_session_use_case] = container.publish_timetable_session
    app.dependency_overrides[get_list_timetable_sessions_use_case] = container.list_timetable_sessions
    app.dependency_overrides[get_list_timetable_class_options_use_case] = container.list_timetable_class_options
    app.dependency_overrides[get_generate_report_card_ai_feedback_use_case] = container.generate_report_card_ai_feedback
    app.dependency_overrides[get_generate_student_risk_ai_diagnosis_use_case] = container.generate_student_risk_ai_diagnosis
    app.dependency_overrides[get_generate_parent_portal_ai_summary_use_case] = container.generate_parent_portal_ai_summary
    app.include_router(attendance_router)
    app.include_router(billing_router)
    app.include_router(dashboard_router)
    app.include_router(student_portal_router)
    app.include_router(report_cards_router)
    app.include_router(grade_disputes_router)
    app.include_router(parent_portal_router)
    app.include_router(teacher_assignments_router)
    app.include_router(assessments_router)
    app.include_router(timetable_router)
    app.include_router(timetable_class_options_router)
    app.include_router(ai_pedagogical_router)
    app.dependency_overrides[get_school_profile_use_case] = container.get_school_profile
    app.dependency_overrides[update_school_profile_use_case] = container.update_school_profile
    app.dependency_overrides[get_lifecycle_audit_repository] = container._lifecycle_audit_repository
    app.dependency_overrides[get_change_student_status_use_case] = container.change_student_status
    app.dependency_overrides[get_enroll_student_use_case] = container.enroll_student
    app.dependency_overrides[get_transfer_enrollment_use_case] = container.transfer_enrollment
    app.dependency_overrides[get_change_enrollment_status_use_case] = container.change_enrollment_status
    app.dependency_overrides[get_list_student_enrollments_use_case] = container.list_student_enrollments
    app.dependency_overrides[get_reject_deliberation_use_case] = container.reject_deliberation
    app.dependency_overrides[get_list_tenant_memberships_use_case] = container.list_tenant_memberships
    app.dependency_overrides[get_change_membership_status_use_case] = container.change_membership_status
    app.dependency_overrides[get_assign_membership_role_use_case] = container.assign_membership_role
    app.include_router(school_profile_router)
    app.include_router(audit_router)
    app.include_router(enrollments_router)
    app.include_router(admissions_router)
    app.include_router(memberships_router)
    app.include_router(hr_router)
    app.include_router(payroll_router)
    app.include_router(permissions_router)
    app.include_router(direction_copilot_router)
    app.include_router(secretariat_router)
    app.include_router(financial_intelligence_router)
    app.include_router(student_support_router)
    app.include_router(platform_control_router)
    app.include_router(intelligence_router)
    app.include_router(custom_modules_router)

    return app
