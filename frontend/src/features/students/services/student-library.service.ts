import { apiRequest } from '../../../shared/api/client'

export type StudentBook = {
  provider_id: string
  title: string
  authors: string[]
  first_publish_year: number | null
  cover_url: string | null
  languages: string[]
  has_fulltext: boolean
  source_url: string
}

export type StudentBookSearch = { provider: string; items: StudentBook[] }

export function searchStudentBooks(query: string): Promise<StudentBookSearch> {
  const params = new URLSearchParams({ q: query, limit: '10' })
  return apiRequest<StudentBookSearch>(`/me/student/library/books?${params.toString()}`, { authenticated: true })
}
