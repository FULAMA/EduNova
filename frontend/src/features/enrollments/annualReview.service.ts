import { apiRequest } from '../../shared/api/client'

export type AnnualDecision = 'ADMITTED' | 'CONDITIONAL' | 'FAILED'
export type AnnualReview = {
  id: string
  student_id: string
  academic_year_id: string
  academic_calendar_id: string
  revision: number
  decision: AnnualDecision
  reason: string
  source_records: [string, number][]
  status: 'PREPARED' | 'VALIDATED'
}

export type AnnualReviewOptions = {
  year_closed: boolean
  calendars: { id: string; name: string }[]
  review: AnnualReview | null
}

export function getAnnualReview(studentId: string, yearId: string) {
  const query = new URLSearchParams({ student_id: studentId, academic_year_id: yearId })
  return apiRequest<AnnualReviewOptions>(`/annual-reviews?${query}`, { authenticated: true })
}

export function prepareAnnualReview(payload: {
  student_id: string
  academic_year_id: string
  academic_calendar_id: string
  decision: AnnualDecision
  reason: string
}) {
  return apiRequest<AnnualReview>('/annual-reviews', {
    method: 'POST', authenticated: true, body: JSON.stringify(payload),
  })
}

export function validateAnnualReview(id: string) {
  return apiRequest<AnnualReview>(`/annual-reviews/${encodeURIComponent(id)}/validate`, {
    method: 'POST', authenticated: true,
  })
}
