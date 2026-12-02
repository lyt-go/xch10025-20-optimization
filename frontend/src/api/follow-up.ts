/** 待跟进处置接口封装：列表按路线名称检索，办理一律按事件定位。 */
import { request } from './client'
import type {
  FollowUpActionResult,
  FollowUpDetailResult,
  FollowUpEvent,
  FollowUpListResult,
  FollowUpReviewResult,
} from '@/data/follow-up-types'

const BASE = '/api/follow_up'

export async function listFollowUps(keyword = ''): Promise<FollowUpListResult> {
  const query = new URLSearchParams({ size: '200' })
  if (keyword.trim()) query.set('keyword', keyword.trim())
  const response = await request(`${BASE}?${query}`)
  if (!response.ok) throw new Error('待跟进列表读取失败')
  return (await response.json()) as FollowUpListResult
}

export async function loadFollowUp(eventRef: string | number): Promise<FollowUpEvent> {
  const response = await request(`${BASE}/events/${encodeURIComponent(String(eventRef))}`)
  if (!response.ok) throw new Error('待跟进事件读取失败')
  const result = (await response.json()) as FollowUpDetailResult
  if (!result.found || !result.event) throw new Error(`事件 ${eventRef} 不存在`)
  return result.event
}

export type FollowUpActionPayload = {
  action: string
  segment?: string
  material_id?: number
  assessment_id?: number
  order_id?: string
  量测?: string
  经手人?: string
  照片?: string[]
  说明?: string
}

export async function actOnFollowUp(
  eventRef: string | number,
  payload: FollowUpActionPayload,
): Promise<FollowUpActionResult> {
  const response = await request(`${BASE}/events/${encodeURIComponent(String(eventRef))}/actions`, {
    method: 'POST',
    body: JSON.stringify(payload),
  })
  return (await response.json()) as FollowUpActionResult
}

export async function loadPatrolReview(recordId: number): Promise<FollowUpReviewResult> {
  const response = await request(`/api/patrol_record/${recordId}/review`)
  if (!response.ok) throw new Error('巡护回查失败')
  return (await response.json()) as FollowUpReviewResult
}

export async function loadAssessmentReview(assessmentId: number): Promise<FollowUpReviewResult> {
  const response = await request(`/api/threat_assessment/${assessmentId}/review`)
  if (!response.ok) throw new Error('评估回查失败')
  return (await response.json()) as FollowUpReviewResult
}

export async function confirmWarningFromAssessment(
  assessmentId: number,
  segment: string,
  eventRef: string | number,
): Promise<FollowUpActionResult> {
  const response = await request(
    `${BASE}/assessment/${assessmentId}/actions?event_ref=${encodeURIComponent(String(eventRef))}`,
    {
      method: 'POST',
      body: JSON.stringify({ action: '确认临时警示', segment }),
    },
  )
  return (await response.json()) as FollowUpActionResult
}
