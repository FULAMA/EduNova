import { apiRequest } from '../../shared/api/client'

export type AcademicStructureNode = {
  id: string
  tenant_id: string
  profile_id: string
  parent_node_id: string | null
  node_type: 'CYCLE' | 'PATHWAY' | 'GRADE'
  code: string
  name: string
  sort_order: number
  duration_years: number | null
  official_reference: string | null
  reference_status: 'OFFICIAL' | 'ORIENTATION' | 'EXAMPLE' | 'CUSTOM'
  metadata: Record<string, unknown>
}

export type AcademicStructure = {
  id: string
  tenant_id: string
  name: string
  version: number
  status: 'DRAFT' | 'ACTIVE' | 'ARCHIVED'
  template_key: string | null
  template_version: string | null
  created_at: string
  updated_at: string
  nodes: AcademicStructureNode[]
}

export type AcademicStructureNodeInput = {
  node_type: AcademicStructureNode['node_type']
  code: string
  name: string
  parent_node_id: string | null
  sort_order: number
  duration_years: number | null
  reference_status: AcademicStructureNode['reference_status']
}

export type ClassStructureAssignment = {
  academic_class_id: string
  class_name: string
  grade_node_id: string
  grade_name: string
  assigned_at: string
}

export function listAcademicStructures(): Promise<AcademicStructure[]> {
  return apiRequest('/academic-structures', { authenticated: true })
}

export function createAcademicStructure(
  name: string,
  templateKey: 'RDC_2026' | null,
): Promise<AcademicStructure> {
  return apiRequest('/academic-structures', {
    method: 'POST',
    authenticated: true,
    body: JSON.stringify({ name, template_key: templateKey }),
  })
}

export function addAcademicStructureNode(
  profileId: string,
  node: AcademicStructureNodeInput,
): Promise<AcademicStructureNode> {
  return apiRequest(`/academic-structures/${profileId}/nodes`, {
    method: 'POST',
    authenticated: true,
    body: JSON.stringify(node),
  })
}

export function updateAcademicStructureNode(
  profileId: string,
  nodeId: string,
  node: AcademicStructureNodeInput,
): Promise<AcademicStructureNode> {
  return apiRequest(`/academic-structures/${profileId}/nodes/${nodeId}`, {
    method: 'PUT',
    authenticated: true,
    body: JSON.stringify(node),
  })
}

export function deleteAcademicStructureNode(profileId: string, nodeId: string): Promise<void> {
  return apiRequest(`/academic-structures/${profileId}/nodes/${nodeId}`, {
    method: 'DELETE',
    authenticated: true,
  })
}

export function activateAcademicStructure(profileId: string): Promise<AcademicStructure> {
  return apiRequest(`/academic-structures/${profileId}/activate`, {
    method: 'POST',
    authenticated: true,
  })
}

export function assignClassToAcademicGrade(
  classId: string,
  profileId: string,
  gradeNodeId: string,
): Promise<{ academic_class_id: string; grade_name: string }> {
  return apiRequest(`/academic-structures/classes/${classId}/assignment`, {
    method: 'POST',
    authenticated: true,
    body: JSON.stringify({ profile_id: profileId, grade_node_id: gradeNodeId }),
  })
}

export function listAcademicClassStructureAssignments(
  profileId: string,
): Promise<ClassStructureAssignment[]> {
  return apiRequest(`/academic-structures/${profileId}/class-assignments`, {
    authenticated: true,
  })
}
