<template>
  <section class="ref-panel" data-testid="followup-panel" :data-event="event.事件编号">
    <header class="panel-head">
      <div>
        <h4>
          事件 {{ event.事件编号 }} · {{ event.现场 }} · {{ event.区段 }}
          <span v-if="event.历史办结" class="tag-history">历史办结，仅可回查</span>
        </h4>
        <p class="panel-sub">
          {{ event.路线名称 }} · 巡护人员 {{ event.巡护人员 || '—' }} · 处置单 {{ event.处置单号 || '—' }}
        </p>
      </div>
      <button class="btn" type="button" @click="$emit('close')">关闭</button>
    </header>

    <p v-if="!event.可继续办理 && event.历史办结" class="notice" data-testid="history-notice">
      该事件已办结，只能回查办结事实；同名第二处以前的办结不能打开成本次补证。
    </p>

    <div class="facts">
      <article class="fact">
        <span class="fact-label">报告状态</span>
        <strong data-testid="panel-report">{{ event.报告已更新 ? '报告已更新' : '报告未更新' }}</strong>
      </article>
      <article class="fact">
        <span class="fact-label">已收到 / 待采用</span>
        <strong>{{ receivedCount }} / {{ pendingAdoptCount }}</strong>
      </article>
      <article class="fact">
        <span class="fact-label">量测摘要</span>
        <strong>{{ event.量测摘要 || '—' }}</strong>
      </article>
    </div>

    <h5>区段与现场材料</h5>
    <div class="seg-grid">
      <article v-for="segment in event.区段明细" :key="segment.id" class="seg-card" :data-testid="`segment-${segment.id}`">
        <div class="seg-head">
          <strong>{{ segment.名称 }}</strong>
          <span class="seg-range">{{ segment.范围 }}</span>
        </div>
        <dl>
          <dt>封控</dt><dd>{{ segment.封控 }}</dd>
          <dt>复核</dt><dd>{{ segment.复核 }}</dd>
          <dt>临时警示</dt><dd>{{ segment.临时警示 }}</dd>
          <dt>临时凭据</dt>
          <dd>
            {{ segment.临时凭据 }}
            <span v-if="segment.临时凭据材料">（材料 #{{ segment.临时凭据材料 }}）</span>
          </dd>
          <dt v-if="segment.警示凭据">警示凭据</dt>
          <dd v-if="segment.警示凭据">
            材料 #{{ segment.警示凭据['材料'] }} · {{ segment.警示凭据['量测'] }} · {{ segment.警示凭据['经手人'] }}
          </dd>
        </dl>

        <div class="seg-materials">
          <label v-for="material in materialsFor(segment)" :key="material.id" class="material-row">
            <input type="radio" :name="`mat-${segment.id}`" :value="material.id" v-model="selectedMaterial[segment.id]" />
            <span>
              v{{ material.版本 }} · {{ material.量测 }} · {{ material.经手人 }} ·
              {{ material.收到 }}/{{ material.采用状态 }}
              <em v-if="material.更正">（更正，前版 #{{ material.前版 }}）</em>
            </span>
          </label>
          <span v-if="!materialsFor(segment).length" class="empty-state">暂无现场材料</span>
        </div>

        <div class="seg-actions">
          <button
            class="link"
            type="button"
            :data-testid="`temp-${segment.id}`"
            :disabled="!canTemporary(segment) || acting"
            @click="act({ action: '提交临时处置凭据', segment: segment.id, material_id: selectedMaterial[segment.id] })"
          >提交临时处置凭据</button>
          <button
            class="link"
            type="button"
            :data-testid="`adopt-${segment.id}`"
            :disabled="!canAdopt(segment) || acting"
            @click="act({ action: '评估采用', segment: segment.id, assessment_id: assessmentId, material_id: selectedMaterial[segment.id] })"
          >评估采用所选材料</button>
          <button
            class="link"
            type="button"
            :data-testid="`warn-${segment.id}`"
            :disabled="!canWarn(segment) || acting"
            @click="act({ action: '确认临时警示', segment: segment.id, assessment_id: assessmentId })"
          >确认临时警示</button>
          <button
            class="link"
            type="button"
            :data-testid="`seal-${segment.id}`"
            :disabled="!canSeal(segment) || acting"
            @click="act({ action: '办理剩余封控', segment: segment.id })"
          >办理剩余封控</button>
        </div>

        <details v-if="segment.需复核" class="review-box">
          <summary>提交外侧复核材料</summary>
          <label>量测 <input v-model="reviewForm[segment.id].量测" :data-testid="`review-measure-${segment.id}`" /></label>
          <label>经手人 <input v-model="reviewForm[segment.id].经手人" :data-testid="`review-handler-${segment.id}`" /></label>
          <button
            class="btn"
            type="button"
            :data-testid="`review-${segment.id}`"
            :disabled="acting"
            @click="act({ action: '复核通过', segment: segment.id, 量测: reviewForm[segment.id].量测, 经手人: reviewForm[segment.id].经手人, 照片: [photoInput] })"
          >复核通过</button>
        </details>
      </article>
    </div>

    <h5>现场材料更正</h5>
    <div class="correct-row">
      <select v-model.number="correctMaterialId" aria-label="选择要更正的现场材料">
        <option :value="0">选择材料</option>
        <option v-for="material in event.现场材料" :key="material.id" :value="material.id">
          #{{ material.id }} v{{ material.版本 }} · {{ material.量测 }} · {{ material.经手人 }}
        </option>
      </select>
      <input v-model="correctMeasurement" placeholder="更正后量测，例如 19 米" data-testid="correct-measure" />
      <input v-model="correctHandler" placeholder="本次经手人" />
      <button
        class="btn"
        type="button"
        data-testid="correct-submit"
        :disabled="!event.可继续办理 || !correctMaterialId || !correctMeasurement || acting"
        @click="act({ action: '提交更正量测', material_id: correctMaterialId, 量测: correctMeasurement, 经手人: correctHandler })"
      >提交更正</button>
    </div>

    <h5>评估与办结</h5>
    <div class="correct-row">
      <label>评估编号 <input v-model.number="assessmentId" type="number" min="1" data-testid="assessment-id" /></label>
      <button
        class="btn"
        type="button"
        data-testid="close-event"
        :disabled="!event.可继续办理 || acting"
        @click="act({ action: '确认全段待跟进结束', assessment_id: assessmentId })"
      >确认全段待跟进结束</button>
    </div>
    <p v-if="message" class="action-message" :class="{ 'error-text': !messageOk }" data-testid="action-message">{{ message }}</p>

    <h5>待补证事项</h5>
    <ul class="pending-list" data-testid="pending-items">
      <li v-for="item in event.待补证事项 ?? []" :key="item">{{ item }}</li>
      <li v-if="!(event.待补证事项 ?? []).length">无待补证事项</li>
    </ul>

    <h5>已采纳处置（办结事实）</h5>
    <div class="table-scroll">
      <table class="data-table">
        <thead>
          <tr><th>采用</th><th>评估</th><th>区段</th><th>材料</th><th>版本</th><th>量测</th><th>经手人</th><th>时间</th></tr>
        </thead>
        <tbody>
          <tr v-for="adoption in event.评估采用 ?? []" :key="adoption.id">
            <td>#{{ adoption.id }}</td>
            <td>{{ adoption.评估 }}</td>
            <td>{{ adoption.区段 }}</td>
            <td>#{{ adoption.材料 }}</td>
            <td>v{{ adoption.版本 }}</td>
            <td>{{ adoption.量测 }}</td>
            <td>{{ adoption.经手人 }}</td>
            <td>{{ adoption.采用时间 }}</td>
          </tr>
          <tr v-if="!(event.评估采用 ?? []).length">
            <td colspan="8" class="empty-state">尚未有评估采用的处置</td>
          </tr>
        </tbody>
      </table>
    </div>

    <p class="panel-links">
      回查：
      <a v-if="event.巡护记录" :href="`#/patrol_record`" data-testid="link-patrol">巡护记录 #{{ event.巡护记录 }}</a>
      <a v-if="event.威胁评估" :href="`#/threat_assessment`" data-testid="link-assessment">威胁评估 #{{ event.威胁评估 }}</a>
    </p>
  </section>
</template>

<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue'

import { actOnFollowUp, type FollowUpActionPayload } from '@/api/follow-up'
import type { FollowUpEvent, FollowUpMaterial, FollowUpSegment } from '@/data/follow-up-types'

const props = defineProps<{ event: FollowUpEvent; role?: string }>()
const emit = defineEmits<{ close: []; changed: [entry?: FollowUpEvent | null] }>()

const acting = ref(false)
const message = ref('')
const messageOk = ref(true)
const assessmentId = ref(Number(props.event.威胁评估) || 0)
const selectedMaterial = reactive<Record<string, number>>({})
const reviewForm = reactive<Record<string, { 量测: string; 经手人: string }>>({})
const correctMaterialId = ref(0)
const correctMeasurement = ref('')
const correctHandler = ref('')
const photoInput = '/archive/2026/patrol/BJ-A-04.jpg'

watch(
  () => props.event,
  (event) => {
    assessmentId.value = Number(event.威胁评估) || assessmentId.value
    for (const segment of event.区段明细 ?? []) {
      reviewForm[segment.id] ??= { 量测: '', 经手人: event.巡护人员?.split('/')[0] ?? '' }
      const materials = materialsFor(segment)
      if (!selectedMaterial[segment.id] && materials.length === 1) {
        selectedMaterial[segment.id] = materials[0].id
      }
    }
  },
  { immediate: true, deep: true },
)

const receivedCount = computed(
  () => (props.event.现场材料 ?? []).filter((m) => m.收到 === '已收到').length,
)
const pendingAdoptCount = computed(
  () => (props.event.现场材料 ?? []).filter((m) => m.收到 === '已收到' && m.采用状态 === '待评估采用').length,
)

function materialsFor(segment: FollowUpSegment): FollowUpMaterial[] {
  return (props.event.现场材料 ?? []).filter((m) => String(m.区段) === String(segment.id))
}

function canTemporary(segment: FollowUpSegment): boolean {
  return props.event.可继续办理 === true
    && segment.封控 !== '未封控'
    && !segment.需复核
    && Boolean(selectedMaterial[segment.id])
}

function canAdopt(segment: FollowUpSegment): boolean {
  return props.event.可继续办理 === true
    && Boolean(selectedMaterial[segment.id])
    && Boolean(assessmentId.value)
}

function canWarn(segment: FollowUpSegment): boolean {
  const adopted = (props.event.评估采用 ?? []).some((a) => String(a.区段) === String(segment.id))
  return props.event.可继续办理 === true && Boolean(adopted) && Boolean(assessmentId.value)
}

function canSeal(segment: FollowUpSegment): boolean {
  return props.event.可继续办理 === true && segment.复核 === '已核实' && segment.封控 !== '已封控'
}

async function act(payload: FollowUpActionPayload) {
  acting.value = true
  message.value = ''
  try {
    const result = await actOnFollowUp(props.event.事件编号, payload)
    messageOk.value = result.ok
    message.value = result.message
    if (result.ok) {
      correctMaterialId.value = 0
      correctMeasurement.value = ''
      emit('changed', result.entry ?? null)
    }
  } catch (error) {
    messageOk.value = false
    message.value = error instanceof Error ? error.message : '办理失败'
  } finally {
    acting.value = false
  }
}
</script>

<style scoped>
.panel-head { display: flex; justify-content: space-between; align-items: flex-start; gap: 12px; }
.panel-head h4 { margin: 0 0 4px; }
.panel-sub { margin: 0; color: #50665e; font-size: 12px; }
.notice { background: #fff5f5; border: 1px solid #fecaca; color: #991b1b; border-radius: 6px; padding: 8px 10px; font-size: 13px; }
.facts { display: flex; gap: 10px; flex-wrap: wrap; margin: 12px 0; }
.fact { flex: 1; min-width: 140px; background: #f6f8fb; border-radius: 6px; padding: 8px 10px; }
.fact-label { display: block; color: #50665e; font-size: 11px; }
.seg-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(320px, 1fr)); gap: 12px; }
.seg-card { border: 1px solid #cfdbd5; border-radius: 8px; padding: 12px; background: #fff; }
.seg-head { display: flex; justify-content: space-between; margin-bottom: 8px; }
.seg-range { color: #94a3b8; font-size: 12px; }
dl { display: grid; grid-template-columns: 5em 1fr; gap: 2px 8px; margin: 0 0 8px; font-size: 12px; }
dt { color: #50665e; }
dd { margin: 0; }
.seg-materials { display: flex; flex-direction: column; gap: 4px; font-size: 12px; }
.material-row { display: flex; gap: 6px; align-items: flex-start; }
.seg-actions { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 8px; }
.review-box { margin-top: 8px; font-size: 12px; display: flex; flex-direction: column; gap: 6px; }
.review-box label { display: flex; gap: 6px; align-items: center; }
.correct-row { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; margin-bottom: 8px; font-size: 13px; }
.correct-row input, .correct-row select { padding: 6px 8px; border: 1px solid #9eafa4; border-radius: 6px; }
.action-message { font-size: 13px; color: #166534; }
.pending-list { margin: 0 0 12px; padding-left: 18px; font-size: 13px; }
.panel-links { font-size: 13px; }
.panel-links a { margin-right: 12px; color: #175849; }
.tag-history { margin-left: 6px; font-size: 11px; color: #94a3b8; border: 1px solid #cbd5e1; border-radius: 4px; padding: 0 4px; }
</style>
