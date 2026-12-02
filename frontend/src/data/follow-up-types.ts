/** 待跟进处置：后台字段、办理动作与回执。 */

export type FollowUpMaterial = {
  id: number
  区段: string
  版本: number
  量测: string
  经手人: string
  照片?: string[]
  来源?: string
  收到?: string
  收到时间?: string
  采用状态?: string
  更正?: boolean
  前版?: number | null
  说明?: string
  封控证据?: boolean
  复核证据?: boolean
}

export type FollowUpSegment = {
  id: string
  名称: string
  范围?: string
  封控?: string
  复核?: string
  临时警示?: string
  临时凭据?: string
  临时凭据材料?: number | null
  警示凭据?: Record<string, unknown> | null
  需复核?: boolean
  复核材料?: number | null
}

export type FollowUpAdoption = {
  id: number
  评估: number
  事件?: string
  处置单?: string
  区段?: string
  区段名称?: string
  材料: number
  版本?: number
  量测?: string
  经手人?: string
  照片?: string[]
  采用方式?: string
  采用时间?: string
}

export type FollowUpOrder = {
  id: string
  处置单号: string
  事件?: number
  区段?: string
  状态?: string
  提交状态?: string
  临时凭据?: string
  临时凭据材料?: number | null
  评估提交?: string
  剩余封控?: string
  经手人?: string
  创建时间?: string
  结束时间?: string
}

export type FollowUpEvent = {
  id: number
  事件编号: string
  现场?: string
  路线名称: string
  区段?: string
  巡护人员?: string
  巡护记录?: number
  威胁评估?: number
  状态?: string
  status?: string
  pending?: boolean
  abnormal?: boolean
  发现情况?: string
  量测摘要?: string
  封控说明?: string
  现场照片?: string[]
  历史办结?: boolean
  处置单?: FollowUpOrder[]
  区段明细?: FollowUpSegment[]
  现场材料?: FollowUpMaterial[]
  评估采用?: FollowUpAdoption[]
  办结记录?: Record<string, unknown> | null
  报告已更新?: boolean
  可继续办理?: boolean
  待补证事项?: string[]
  办结事实?: {
    巡护人员?: string
    采用材料?: FollowUpAdoption[]
    现场照片?: string[]
    办结记录?: Record<string, unknown> | null
  }
  待跟进区段?: string
  区段数?: number
  材料数?: number
  事件?: string
  处置单号?: string
  已收到材料?: number
  待采用材料?: number
}

export type FollowUpListResult = {
  items: FollowUpEvent[]
  total: number
  page: number
  size: number
}

export type FollowUpDetailResult = {
  found: boolean
  event: FollowUpEvent | null
}

export type FollowUpReviewResult = {
  found: boolean
  detail: {
    record?: Record<string, unknown>
    assessment?: Record<string, unknown>
    event?: FollowUpEvent | null
    封控事实?: FollowUpSegment[]
    待补证事项?: string[]
    采用材料?: FollowUpAdoption[]
    采用记录?: FollowUpAdoption[]
    报告已更新?: boolean
    巡护人员?: string
  } | null
}

export type FollowUpActionResult = {
  ok: boolean
  message: string
  entry?: FollowUpEvent | null
}
