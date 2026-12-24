from src.communications.application.use_cases.create_announcement import CreateAnnouncement
from src.communications.application.use_cases.lifecycle_announcement import (
    ArchiveAnnouncement,
    PublishAnnouncement,
)
from src.communications.application.use_cases.list_announcements import (
    ListAllAnnouncements,
    ListPublishedAnnouncements,
)
from src.identity.application.interfaces.rate_limiter import RateLimiter
from src.academic.application.use_cases.add_subject_result import AddSubjectResult
from src.academic.application.use_cases.create_academic_calendar import CreateAcademicCalendar
from src.academic.application.use_cases.list_academic_calendars import ListAcademicCalendars
from src.academic.application.use_cases.analyze_academic_risk import (
    AnalyzeAcademicRisk,
)
from src.academic.application.use_cases.analyze_student_academic_record import (
    AnalyzeStudentAcademicRecord,
)
from src.academic.application.use_cases.assign_subject_to_class import (
    AssignSubjectToClass,
)
from src.academic.application.use_cases.create_academic_record import (
    CreateAcademicRecord,
)
from src.academic.application.use_cases.validate_academic_record import (
    ValidateAcademicRecord,
)
from src.academic.application.use_cases.correct_academic_record import (
    CorrectAcademicRecord,
)
from src.academic.application.use_cases.list_students import ListStudents
from src.academic.application.use_cases.list_student_academic_periods import ListStudentAcademicPeriods
from src.academic.application.use_cases.get_student import GetStudent
from src.academic.application.use_cases.create_student import CreateStudent
from src.academic.application.use_cases.student_import import (
    CommitStudentImport,
    PreviewStudentImport,
)
from src.academic.application.use_cases.update_student import UpdateStudent
from src.academic.application.use_cases.get_direction_dashboard import GetDirectionDashboard
from src.academic.application.use_cases.list_subjects import ListSubjects
from src.academic.application.use_cases.create_subject import CreateSubject
from src.academic.application.use_cases.update_subject import UpdateSubject
from src.academic.application.use_cases.list_academic_periods import ListAcademicPeriods
from src.academic.application.use_cases.create_academic_period import CreateAcademicPeriod
from src.academic.application.use_cases.change_academic_period_status import ChangeAcademicPeriodStatus
from src.academic.application.use_cases.list_eligible_student_periods import ListEligibleStudentPeriods
from src.academic.application.use_cases.list_eligible_student_subjects import ListEligibleStudentSubjects
from src.academic.application.use_cases.manage_academic_structure import ManageAcademicStructure
from src.academic.application.use_cases.manage_academic_policies import ManageAcademicPolicies
from src.academic.application.use_cases.list_academic_classes import ListAcademicClasses
from src.academic.application.use_cases.create_academic_class import CreateAcademicClass
from src.academic.application.use_cases.create_academic_option import CreateAcademicOption
from src.academic.application.use_cases.list_academic_options import ListAcademicOptions
from src.academic.application.use_cases.assign_option_to_class import AssignOptionToClass
from src.academic.application.use_cases.list_class_options import ListClassOptions
from src.academic.application.use_cases.create_academic_year import CreateAcademicYear
from src.academic.application.use_cases.list_academic_years import ListAcademicYears
from src.academic.application.use_cases.change_academic_year_status import ChangeAcademicYearStatus
from src.academic.application.use_cases.create_student_assignment import CreateStudentAssignment
from src.academic.application.use_cases.list_student_assignments import ListStudentAssignments
from src.academic.application.use_cases.record_attendance import RecordAttendance
from src.academic.application.use_cases.record_class_attendance import (
    GetAttendanceRoster,
    RecordClassAttendance,
)
from src.academic.application.use_cases.list_class_attendance import ListClassAttendance
from src.academic.application.use_cases.get_attendance_statistics import GetAttendanceStatistics
from src.academic.application.use_cases.correct_attendance import CorrectAttendance
from src.academic.application.use_cases.analyze_student_academic_risk import AnalyzeStudentAcademicRisk
from src.academic.application.use_cases.list_student_attendance import ListStudentAttendance
from src.academic.application.use_cases.prepare_deliberation import PrepareDeliberation
from src.academic.application.use_cases.get_student_deliberation import GetStudentDeliberation
from src.academic.application.use_cases.apply_student_promotion import ApplyStudentPromotion
from src.academic.application.use_cases.validate_deliberation import ValidateDeliberation
from src.academic.application.use_cases.prepare_report_card import PrepareReportCard
from src.academic.application.use_cases.publish_report_card import PublishReportCard
from src.academic.application.use_cases.submit_grade_dispute import SubmitGradeDispute
from src.academic.application.use_cases.review_grade_dispute import ReviewGradeDispute
from src.academic.application.use_cases.resolve_grade_dispute import ResolveGradeDispute
from src.academic.application.use_cases.list_grade_disputes import ListGradeDisputes
from src.identity.application.interfaces.parent_student_link_repository import ParentStudentLinkRepository
from src.identity.application.interfaces.student_user_link_repository import StudentUserLinkRepository
from src.identity.application.use_cases.link_parent_student import LinkParentStudent
from src.identity.application.use_cases.list_parent_children import ListParentChildren
from src.academic.application.interfaces.teacher_assignment_repository import TeacherAssignmentRepository
from src.academic.application.use_cases.assign_teacher import AssignTeacher
from src.academic.application.use_cases.revoke_teacher_assignment import RevokeTeacherAssignment
from src.academic.application.use_cases.list_teacher_assignments import ListTeacherAssignments
from src.timetable.application.use_cases.create_timetable_session import CreateTimetableSession
from src.timetable.application.use_cases.publish_timetable_session import PublishTimetableSession
from src.timetable.application.use_cases.list_timetable_sessions import ListTimetableSessions
from src.timetable.application.use_cases.list_timetable_class_options import ListTimetableClassOptions
from src.academic.application.use_cases.generate_report_card_ai_feedback import (
    GenerateReportCardAIFeedback,
)
from src.academic.application.use_cases.generate_student_risk_ai_diagnosis import (
    GenerateStudentRiskAIDiagnosis,
)
from src.academic.application.use_cases.generate_parent_portal_ai_summary import (
    GenerateParentPortalAISummary,
)
from src.academic.application.use_cases.list_student_report_cards import ListStudentReportCards
from src.academic.application.use_cases.get_student_report_card import GetStudentReportCard
from src.academic.application.use_cases.correct_report_card import CorrectReportCard
from src.academic.application.interfaces.report_card_renderer import ReportCardRenderer
from src.infrastructure.rendering.pdf_report_card_renderer import PdfReportCardRenderer
from src.academic.application.use_cases.change_student_assignment_status import ChangeStudentAssignmentStatus
from src.identity.application.use_cases.enable_two_factor import (
    EnableTwoFactor,
)
from src.identity.application.use_cases.login_user import (
    LoginUser,
)
from src.identity.application.use_cases.login_with_google import LoginWithGoogle
from src.identity.application.use_cases.link_google_identity import LinkGoogleIdentity
from src.identity.application.use_cases.logout_user import LogoutUser
from src.identity.application.use_cases.refresh_access_token import (
    RefreshAccessToken,
)
from src.identity.application.use_cases.register_user import (
    RegisterUser,
)
from src.identity.application.use_cases.register_establishment import (
    RegisterEstablishment,
)
from src.identity.application.use_cases.select_tenant_context import (
    SelectTenantContext,
)
from src.identity.application.use_cases.verify_login_two_factor import (
    VerifyLoginTwoFactor,
)
from src.identity.application.use_cases.verify_two_factor import (
    VerifyTwoFactor,
)
from src.identity.application.use_cases.link_student_account import LinkStudentAccount
from src.identity.application.use_cases.activate_student_account_invitation import ActivateStudentAccountInvitation
from src.identity.application.use_cases.get_student_portal_profile import GetStudentPortalProfile
from src.identity.application.use_cases.manage_student_account_invitation import ManageStudentAccountInvitation
from src.identity.application.interfaces.user_repository import UserRepository
from src.tenancy.application.interfaces.tenant_repository import TenantRepository
from src.tenancy.application.interfaces.membership_repository import MembershipRepository
from src.presentation.api.container import ApplicationContainer
from src.billing.application.service import BillingService
from src.school.application.use_cases.get_school_profile import GetSchoolProfile
from src.school.application.use_cases.update_school_profile import UpdateSchoolProfile
from src.academic.application.use_cases.change_student_status import ChangeStudentStatus
from src.academic.application.use_cases.enroll_student import (
    ChangeEnrollmentStatus,
    EnrollStudent,
    ListStudentEnrollments,
    TransferEnrollment,
)
from src.academic.application.use_cases.reject_deliberation import RejectDeliberation
from src.admissions.application.use_cases.manage_admissions import ManageAdmissions
from src.infrastructure.repositories.sqlite_lifecycle_audit_repository import SQLiteLifecycleAuditRepository
from src.tenancy.application.use_cases.manage_membership_lifecycle import (
    AssignMembershipRole,
    ChangeMembershipStatus,
    ListTenantMemberships,
)


_container: ApplicationContainer | None = None


def get_container() -> ApplicationContainer:
    global _container

    if _container is None:
        _container = ApplicationContainer()

    return _container


def get_billing_service() -> BillingService:
    return get_container().billing_service()


def get_jwt_service():
    return get_container()._jwt_service()

def get_user_repository() -> UserRepository:
    return get_container()._user_repository()


def get_tenant_repository() -> TenantRepository:
    return get_container()._tenant_repository()


def get_membership_repository() -> MembershipRepository:
    return get_container()._membership_repository()


def get_link_student_account_use_case() -> LinkStudentAccount:
    return get_container().link_student_account()


def get_manage_student_account_invitation_use_case() -> ManageStudentAccountInvitation:
    return get_container().manage_student_account_invitation()


def get_activate_student_account_invitation_use_case() -> ActivateStudentAccountInvitation:
    return get_container().activate_student_account_invitation()


def get_student_portal_profile_use_case() -> GetStudentPortalProfile:
    return get_container().get_student_portal_profile()


def get_analyze_student_academic_record_use_case(
) -> AnalyzeStudentAcademicRecord:
    return get_container().analyze_student_academic_record()


def get_add_subject_result_use_case() -> AddSubjectResult:
    return get_container().add_subject_result()


def get_create_academic_record_use_case() -> CreateAcademicRecord:
    return get_container().create_academic_record()


def get_validate_academic_record_use_case() -> ValidateAcademicRecord:
    return get_container().validate_academic_record()


def get_correct_academic_record_use_case() -> CorrectAcademicRecord:
    return get_container().correct_academic_record()


def get_student_repository():
    return get_container()._student_repository()


def get_student_academic_record_repository():
    return get_container()._student_academic_record_repository()


def get_list_students_use_case() -> ListStudents:
    return get_container().list_students()


def get_get_student_use_case() -> GetStudent:
    return get_container().get_student()


def get_create_student_use_case() -> CreateStudent:
    return get_container().create_student()


def get_update_student_use_case() -> UpdateStudent:
    return get_container().update_student()


def get_direction_dashboard_use_case() -> GetDirectionDashboard:
    return get_container().get_direction_dashboard()


def get_list_student_academic_periods_use_case() -> ListStudentAcademicPeriods:
    return get_container().list_student_academic_periods()


def get_list_subjects_use_case() -> ListSubjects:
    return get_container().list_subjects()


def get_create_subject_use_case() -> CreateSubject:
    return get_container().create_subject()


def get_update_subject_use_case() -> UpdateSubject:
    return get_container().update_subject()


def get_list_academic_periods_use_case() -> ListAcademicPeriods:
    return get_container().list_academic_periods()


def get_create_academic_period_use_case() -> CreateAcademicPeriod:
    return get_container().create_academic_period()

def get_change_academic_period_status_use_case() -> ChangeAcademicPeriodStatus:
    return get_container().change_academic_period_status()


def get_create_academic_calendar_use_case() -> CreateAcademicCalendar:
    return get_container().create_academic_calendar()


def get_list_academic_calendars_use_case() -> ListAcademicCalendars:
    return get_container().list_academic_calendars()


def get_school_profile_use_case() -> GetSchoolProfile:
    return get_container().get_school_profile()


def update_school_profile_use_case() -> UpdateSchoolProfile:
    return get_container().update_school_profile()


def get_list_eligible_student_periods_use_case() -> ListEligibleStudentPeriods:
    return get_container().list_eligible_student_periods()


def get_list_eligible_student_subjects_use_case() -> ListEligibleStudentSubjects:
    return get_container().list_eligible_student_subjects()


def get_manage_academic_structure_use_case() -> ManageAcademicStructure:
    return get_container().manage_academic_structure()


def get_manage_academic_policies_use_case() -> ManageAcademicPolicies:
    return get_container().manage_academic_policies()


def get_list_academic_classes_use_case() -> ListAcademicClasses:
    return get_container().list_academic_classes()

def get_create_academic_class_use_case() -> CreateAcademicClass:
    return get_container().create_academic_class()


def get_create_academic_option_use_case() -> CreateAcademicOption:
    return get_container().create_academic_option()


def get_list_academic_options_use_case() -> ListAcademicOptions:
    return get_container().list_academic_options()


def get_assign_option_to_class_use_case() -> AssignOptionToClass:
    return get_container().assign_option_to_class()


def get_list_class_options_use_case() -> ListClassOptions:
    return get_container().list_class_options()

def get_create_academic_year_use_case() -> CreateAcademicYear:
    return get_container().create_academic_year()


def get_list_academic_years_use_case() -> ListAcademicYears:
    return get_container().list_academic_years()


def get_change_academic_year_status_use_case() -> ChangeAcademicYearStatus:
    return get_container().change_academic_year_status()


def get_create_student_assignment_use_case() -> CreateStudentAssignment:
    return get_container().create_student_assignment()


def get_list_student_assignments_use_case() -> ListStudentAssignments:
    return get_container().list_student_assignments()


def get_change_student_assignment_status_use_case() -> ChangeStudentAssignmentStatus:
    return get_container().change_student_assignment_status()


def get_record_attendance_use_case() -> RecordAttendance:
    return get_container().record_attendance()


def get_list_class_attendance_use_case() -> ListClassAttendance:
    return get_container().list_class_attendance()


def get_get_attendance_statistics_use_case() -> GetAttendanceStatistics:
    return get_container().get_attendance_statistics()


def get_correct_attendance_use_case() -> CorrectAttendance:
    return get_container().correct_attendance()


def get_analyze_student_academic_risk_use_case() -> AnalyzeStudentAcademicRisk:
    return get_container().analyze_student_academic_risk()


def get_list_student_attendance_use_case() -> ListStudentAttendance:
    return get_container().list_student_attendance()


def get_annual_review_service():
    return get_container().annual_review_service()


def get_prepare_deliberation_use_case() -> PrepareDeliberation:
    return get_container().prepare_deliberation()


def get_student_deliberation_use_case() -> GetStudentDeliberation:
    return get_container().get_student_deliberation()


def get_apply_student_promotion_use_case() -> ApplyStudentPromotion:
    return get_container().apply_student_promotion()


def get_validate_deliberation_use_case() -> ValidateDeliberation:
    return get_container().validate_deliberation()


def get_prepare_report_card_use_case() -> PrepareReportCard:
    return get_container().prepare_report_card()


def get_publish_report_card_use_case() -> PublishReportCard:
    return get_container().publish_report_card()


def get_list_student_report_cards_use_case() -> ListStudentReportCards:
    return get_container().list_student_report_cards()


def get_student_report_card_use_case() -> GetStudentReportCard:
    return get_container().get_student_report_card()


def get_correct_report_card_use_case() -> CorrectReportCard:
    return get_container().correct_report_card()


def get_report_card_repository():
    return get_container()._report_card_repository()


def get_report_card_renderer() -> ReportCardRenderer:
    return PdfReportCardRenderer()


def get_assign_subject_to_class_use_case() -> AssignSubjectToClass:
    return get_container().assign_subject_to_class()


def get_analyze_academic_risk_use_case() -> AnalyzeAcademicRisk:
    return get_container().analyze_academic_risk()


def get_enable_two_factor_use_case() -> EnableTwoFactor:
    return get_container().enable_two_factor()


def get_login_user_use_case() -> LoginUser:
    return get_container().login_user()


def get_login_with_google_use_case() -> LoginWithGoogle:
    return get_container().login_with_google()


def get_link_google_identity_use_case() -> LinkGoogleIdentity:
    return get_container().link_google_identity()


def get_issue_google_nonce_use_case():
    return get_container().issue_google_nonce()


def get_refresh_access_token_use_case() -> RefreshAccessToken:
    return get_container().refresh_access_token()


def get_logout_user_use_case() -> LogoutUser:
    return get_container().logout_user()


def get_register_user_use_case() -> RegisterUser:
    return get_container().register_user()


def get_register_establishment_use_case() -> RegisterEstablishment:
    return get_container().register_establishment()


def get_select_tenant_context_use_case() -> SelectTenantContext:
    return get_container().select_tenant_context()


def get_verify_login_two_factor_use_case() -> VerifyLoginTwoFactor:
    return get_container().verify_login_two_factor()


def get_verify_two_factor_use_case() -> VerifyTwoFactor:
    return get_container().verify_two_factor()


def get_rate_limiter() -> RateLimiter:
    return get_container().rate_limiter()


def get_submit_grade_dispute_use_case() -> SubmitGradeDispute:
    return get_container().submit_grade_dispute()


def get_review_grade_dispute_use_case() -> ReviewGradeDispute:
    return get_container().review_grade_dispute()


def get_resolve_grade_dispute_use_case() -> ResolveGradeDispute:
    return get_container().resolve_grade_dispute()


def get_list_grade_disputes_use_case() -> ListGradeDisputes:
    return get_container().list_grade_disputes()


def get_parent_student_link_repository() -> ParentStudentLinkRepository:
    return get_container()._parent_student_link_repository()


def get_student_user_link_repository() -> StudentUserLinkRepository:
    return get_container()._student_user_link_repository()


def get_link_parent_student_use_case() -> LinkParentStudent:
    return get_container().link_parent_student()


def get_list_parent_children_use_case() -> ListParentChildren:
    return get_container().list_parent_children()


def get_teacher_assignment_repository() -> TeacherAssignmentRepository:
    return get_container()._teacher_assignment_repository()


def get_assessment_repository():
    return get_container()._assessment_repository()


def get_assign_teacher_use_case() -> AssignTeacher:
    return get_container().assign_teacher()


def get_revoke_teacher_assignment_use_case() -> RevokeTeacherAssignment:
    return get_container().revoke_teacher_assignment()


def get_list_teacher_assignments_use_case() -> ListTeacherAssignments:
    return get_container().list_teacher_assignments()


def get_create_timetable_session_use_case() -> CreateTimetableSession:
    return get_container().create_timetable_session()


def get_publish_timetable_session_use_case() -> PublishTimetableSession:
    return get_container().publish_timetable_session()


def get_list_timetable_sessions_use_case() -> ListTimetableSessions:
    return get_container().list_timetable_sessions()


def get_list_timetable_class_options_use_case() -> ListTimetableClassOptions:
    return get_container().list_timetable_class_options()


def get_generate_report_card_ai_feedback_use_case() -> GenerateReportCardAIFeedback:
    return get_container().generate_report_card_ai_feedback()


def get_generate_student_risk_ai_diagnosis_use_case() -> GenerateStudentRiskAIDiagnosis:
    return get_container().generate_student_risk_ai_diagnosis()


def get_generate_parent_portal_ai_summary_use_case() -> GenerateParentPortalAISummary:
    return get_container().generate_parent_portal_ai_summary()


def get_lifecycle_audit_repository() -> SQLiteLifecycleAuditRepository:
    return get_container()._lifecycle_audit_repository()


def get_change_student_status_use_case() -> ChangeStudentStatus:
    return get_container().change_student_status()


def get_enroll_student_use_case() -> EnrollStudent:
    return get_container().enroll_student()


def get_admissions_use_case() -> ManageAdmissions:
    return get_container().manage_admissions()


def get_transfer_enrollment_use_case() -> TransferEnrollment:
    return get_container().transfer_enrollment()


def get_change_enrollment_status_use_case() -> ChangeEnrollmentStatus:
    return get_container().change_enrollment_status()


def get_list_student_enrollments_use_case() -> ListStudentEnrollments:
    return get_container().list_student_enrollments()


def get_reject_deliberation_use_case() -> RejectDeliberation:
    return get_container().reject_deliberation()


def get_list_tenant_memberships_use_case() -> ListTenantMemberships:
    return get_container().list_tenant_memberships()


def get_change_membership_status_use_case() -> ChangeMembershipStatus:
    return get_container().change_membership_status()


def get_assign_membership_role_use_case() -> AssignMembershipRole:
    return get_container().assign_membership_role()


def get_create_announcement_use_case() -> CreateAnnouncement:
    return get_container().create_announcement()


def get_publish_announcement_use_case() -> PublishAnnouncement:
    return get_container().publish_announcement()


def get_archive_announcement_use_case() -> ArchiveAnnouncement:
    return get_container().archive_announcement()


def get_list_all_announcements_use_case() -> ListAllAnnouncements:
    return get_container().list_all_announcements()


def get_list_published_announcements_use_case() -> ListPublishedAnnouncements:
    return get_container().list_published_announcements()


def get_get_attendance_roster_use_case() -> GetAttendanceRoster:
    return get_container().get_attendance_roster()


def get_record_class_attendance_use_case() -> RecordClassAttendance:
    return get_container().record_class_attendance()


def get_preview_student_import_use_case() -> PreviewStudentImport:
    return get_container().preview_student_import()


def get_commit_student_import_use_case() -> CommitStudentImport:
    return get_container().commit_student_import()
