import { apiRequest } from '../../shared/api/client'

export type FieldType = 'text' | 'number' | 'date' | 'boolean' | 'relation'
export type ModuleField = { key: string; label: string; type: FieldType; required: boolean; target: string | null }
export type Definition = { name: string; description: string; fields: ModuleField[]; related_modules: string[] }
export type CustomModule = Definition & { id: string; created_at: string }
export type CatalogueItem = { id: string; name: string; path: string; record_source: boolean }
export type Reference = { id: string; label: string }
export type RecordValue = string | number | boolean | null
export type ModuleRecord = { id: string; values: Record<string, RecordValue>; updated_at: string;
  links: Array<{ field: string; target: string; id: string; label: string }> }
export type LinkedRecord = { module_id: string; module_name: string; record_id: string; label: string }

const base = '/api/v1/custom-modules'
const get = <T,>(path: string) => apiRequest<T>(base + path, { authenticated: true })
const send = <T,>(path: string, body: unknown, method = 'POST') => apiRequest<T>(base + path, {
  authenticated: true, method, body: JSON.stringify(body),
})

export const customModules = {
  list: () => get<{ items: CustomModule[] }>(''),
  catalogue: () => get<{ items: CatalogueItem[] }>('/catalogue'),
  propose: (request: string) => send<Definition & { proposal_source?: 'ai' | 'local' }>('/propose', { request }),
  create: (definition: Definition) => send<CustomModule>('', definition),
  get: (id: string) => get<CustomModule>('/' + encodeURIComponent(id)),
  records: (id: string) => get<{ items: ModuleRecord[] }>('/' + encodeURIComponent(id) + '/records'),
  save: (id: string, values: Record<string, RecordValue>, recordId?: string) =>
    send<ModuleRecord>('/' + encodeURIComponent(id) + '/records' +
      (recordId ? '/' + encodeURIComponent(recordId) : ''), { values }, recordId ? 'PUT' : 'POST'),
  references: (target: string, q = '') =>
    get<{ items: Reference[] }>('/references?' + new URLSearchParams({ target, q })),
  links: (target: string, recordId: string) =>
    get<{ items: LinkedRecord[] }>('/links?' + new URLSearchParams({ target, record_id: recordId })),
}

export function moduleFieldKey(label: string): string {
  const key = label.normalize('NFKD').replace(/[\u0300-\u036f]/g, '').toLowerCase()
    .replace(/[^a-z0-9]+/g, '_').replace(/^_+|_+$/g, '').slice(0, 48)
  return /^[a-z]/.test(key) ? key : 'champ_' + (key || 'valeur')
}

export function notifyModulesChanged() {
  window.dispatchEvent(new Event('edunova:custom-modules-changed'))
}
