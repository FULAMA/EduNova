from src.academic.domain.entities.deliberation import (
    Deliberation,
    DeliberationDecision,
)
from src.academic.domain.policies.academic_policy import AcademicPolicy


class DeliberationEngine:

    def __init__(self, policy: AcademicPolicy):
        self.policy = policy

    def deliberate(
        self,
        student_id,
        average: float,
        failed_subjects: int,
    ) -> Deliberation:

        if failed_subjects > self.policy.max_failed_subjects:
            decision = DeliberationDecision.FAILED
        elif self.policy.has_passing_average(average):
            decision = DeliberationDecision.ADMITTED
        else:
            decision = DeliberationDecision.CONDITIONAL

        return Deliberation(
            student_id=student_id,
            average=average,
            failed_subjects=failed_subjects,
            decision=decision,
            grading_scale=self.policy.grading_scale,
        )