import { apiRequest } from '../../shared/api/client'

export type AnnouncementAudience = 'ALL' | 'PARENTS' | 'TEACHERS' | 'STUDENTS'
export type AnnouncementStatus = 'DRAFT' | 'PUBLISHED' | 'ARCHIVED'

export type Announcement = {
  id: string
  tenant_id: string
  title: string
  body: string
  audience: AnnouncementAudience
  status: AnnouncementStatus
  created_at: string
  published_at: string | null
  archived_at: string | null
}

export function listAnnouncements(): Promise<Announcement[]> {
  return apiRequest('/announcements', { authenticated: true })
}

export function listPublishedAnnouncements(): Promise<Announcement[]> {
  return apiRequest('/announcements/published', { authenticated: true })
}

export function createAnnouncement(input: Pick<Announcement, 'title' | 'body' | 'audience'>): Promise<Announcement> {
  return apiRequest('/announcements', {
    method: 'POST',
    authenticated: true,
    body: JSON.stringify(input),
  })
}

export function publishAnnouncement(id: string): Promise<Announcement> {
  return apiRequest(`/announcements/${encodeURIComponent(id)}/publish`, {
    method: 'POST',
    authenticated: true,
  })
}

export function archiveAnnouncement(id: string): Promise<Announcement> {
  return apiRequest(`/announcements/${encodeURIComponent(id)}/archive`, {
    method: 'POST',
    authenticated: true,
  })
}
