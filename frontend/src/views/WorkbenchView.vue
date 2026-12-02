<template>
  <section class="page" :data-module="meta.key">
    <header class="page-head">
      <div>
        <h2>{{ meta.name }}</h2>
        <p class="page-desc">{{ meta.desc }}</p>
      </div>
      <div class="page-actions">
        <select v-model="currentRole" class="role-select" :aria-label="`当前角色`">
          <option value="">全部角色</option>
          <option v-for="r in availableRoles" :key="r" :value="r">{{ r }}</option>
        </select>
        <button class="btn primary" data-testid="open-create" type="button" @click="openCreate" :disabled="!canCreate">
          登记{{ meta.entity }}
        </button>
        <button class="btn" data-testid="export" type="button" @click="exportRows" :disabled="rows.length === 0">
          导出{{ meta.name }}清单
        </button>
      </div>
    </header>

    <!-- 数据链路导航 -->
    <div v-if="crossRefs.length" class="link-nav">
      <span class="link-nav-label">数据链路：</span>
      <template v-for="(ref, i) in crossRefs" :key="ref.module">
        <span v-if="i > 0" class="link-arrow">→</span>
        <a :href="`#/${ref.module}`" class="link-tag">{{ ref.label }}</a>
      </template>
    </div>

    <div class="stat-row">
      <article v-for="item in stats" :key="item.label" class="stat-card">
        <span class="stat-label">{{ item.label }}</span>
        <strong class="stat-value">{{ item.value }}</strong>
      </article>
    </div>

    <p class="status-legend">
      <span v-for="item in statusSummary" :key="item.status" class="legend-item" :class="{ 'legend-active': item.count > 0 }">
        {{ item.status }}：{{ item.count }}
      </span>
    </p>

    <form class="filter-bar" @submit.prevent="reload">
      <label v-if="meta.key === 'follow_up'" class="filter-item">
        <span>路线名称</span>
        <input v-model="filters['巡护路线']" data-testid="filter-巡护路线" placeholder="按路线名称检索" />
      </label>
      <template v-else>
        <label v-for="field in filterFields" :key="field" class="filter-item">
          <span>{{ field }}</span>
          <input v-model="filters[field]" :data-testid="`filter-${field}`" :placeholder="`按${field}检索`" />
        </label>
      </template>
      <label class="filter-item" v-if="meta.key !== 'follow_up'">
        <span>状态筛选</span>
        <select v-model="filters.status" data-testid="filter-status">
          <option value="">全部状态</option>
          <option v-for="s in meta.statuses" :key="s" :value="s">{{ s }}</option>
        </select>
      </label>
      <button class="btn" data-testid="query" type="submit">查询</button>
      <button class="btn ghost" data-testid="reset" type="button" @click="resetFilters">重置条件</button>
    </form>

    <!-- 待跟进：按现场事件定位，列表同时展示区段与事件 -->
    <div v-if="meta.key === 'follow_up'" class="table-scroll"><table class="data-table">
      <thead>
        <tr>
          <th>事件</th>
          <th>现场</th>
          <th>路线名称</th>
          <th>区段</th>
          <th>巡护人员</th>
          <th>状态</th>
          <th>报告更新</th>
          <th>处置单</th>
          <th>办理</th>
        </tr>
      </thead>
      <tbody>
        <tr
          v-for="event in events"
          :key="String(event.事件编号)"
          :data-testid="`event-${event.事件编号}`"
          :data-event="String(event.事件编号)"
          :class="{ 'row-abnormal': event.状态 === '需跟进', 'row-pending': event.状态 !== '已办结' }"
        >
          <td>
            <button class="link" type="button" :data-testid="`open-${event.事件编号}`" @click="openEvent(event)">
              {{ event.事件编号 }}
            </button>
          </td>
          <td>{{ event.现场 }}<span v-if="event.历史办结" class="tag-history">历史</span></td>
          <td>{{ event.路线名称 }}</td>
          <td>{{ event.区段 }}</td>
          <td>{{ event.巡护人员 }}</td>
          <td><span class="status-badge" :class="`status-${String(event.状态).replace(/\s/g, '-')}`">{{ event.状态 }}</span></td>
          <td data-testid="report-updated">{{ event.报告已更新 ? '报告已更新' : '报告未更新' }}</td>
          <td>{{ event.处置单号 || '—' }}</td>
          <td class="row-actions">
            <button
              class="link"
              type="button"
              :data-testid="`continue-${event.事件编号}`"
              :disabled="!event.可继续办理"
              @click="openEvent(event)"
            >{{ event.可继续办理 ? '继续办理' : '回查' }}</button>
          </td>
        </tr>
        <tr v-if="!events.length">
          <td colspan="9" class="empty-state">暂无待跟进事件，可按路线名称查找</td>
        </tr>
      </tbody>
    </table></div>

    <div v-else class="table-scroll"><table class="data-table">
      <thead>
        <tr>
          <th v-for="column in meta.fields" :key="column">{{ column }}</th>
          <th>当前状态</th>
          <th>跨模块引用</th>
          <th>可执行动作</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="row in rows" :key="String(row.id)" :data-testid="`row-${row.id}`"
            :data-status="String(row.status)" :class="{ 'row-abnormal': row.abnormal, 'row-pending': row.pending }">
          <td v-for="column in meta.fields" :key="column">{{ row[column] ?? '—' }}</td>
          <td>
            <span class="status-badge" :class="`status-${String(row.status).replace(/\s/g,'-')}`">
              {{ row.status }}
            </span>
          </td>
          <td class="cross-refs">
            <span v-if="getRowRefs(row).length" class="ref-count" @click="toggleRowRefs(row)">
              {{ getRowRefs(row).length }}个关联
            </span>
            <span v-else class="no-ref">—</span>
          </td>
          <td class="row-actions">
            <template v-if="meta.key === 'patrol_record' || meta.key === 'threat_assessment'">
              <button class="link" type="button" :data-testid="`detail-${row.id}`" @click="openReview(row)">详情回查</button>
              <button
                v-if="meta.key === 'patrol_record' && row.事件"
                class="link"
                type="button"
                :data-testid="`followup-${row.id}`"
                @click="openLinkedEvent(row)"
              >待跟进</button>
            </template>
            <button
              v-for="action in getAvailableActions(row)"
              :key="action"
              class="link"
              :class="{ 'action-warn': isWarnAction(action), 'action-disabled': isActionDisabled(action, row) }"
              type="button"
              :data-testid="`action-${row.id}-${action}`"
              :disabled="isActionDisabled(action, row)"
              @click="runAction(action, row)"
            >
              {{ action }}
            </button>
          </td>
        </tr>
        <tr v-if="!rows.length">
          <td :colspan="meta.fields.length + 3" class="empty-state">
            暂无{{ meta.name }}数据，可先登记{{ meta.entity }}
          </td>
        </tr>
      </tbody>
    </table></div>

    <!-- 登记表单 -->
    <div v-if="showCreate" class="modal-backdrop" data-testid="create-modal">
      <form class="modal" @submit.prevent="submitCreate">
        <h3>登记{{ meta.entity }}</h3>
        <label v-for="field in meta.fields" :key="field" class="create-field">
          <span>{{ field }}
            <template v-if="createWarnings[field]">
              <span class="field-warn">{{ createWarnings[field] }}</span>
            </template>
          </span>
          <input
            v-model="createValues[field]"
            :data-testid="`create-${field}`"
            :required="meta.fields.slice(0, 3).includes(field)"
            @input="onFieldChange(field)"
          />
        </label>
        <div class="page-actions">
          <button class="btn" type="button" @click="showCreate = false">取消</button>
          <button class="btn primary" data-testid="submit-create" type="submit" :disabled="creating">
            {{ creating ? '提交中…' : '确认登记' }}
          </button>
        </div>
      </form>
    </div>

    <!-- 跨模块引用详情面板 -->
    <div v-if="expandedRow" class="ref-panel">
      <h4>{{ meta.entity }} {{ expandedRow.id }} 的跨模块关联</h4>
      <div v-if="getRowRefs(expandedRow).length" class="ref-grid">
        <div v-for="ref in getRowRefs(expandedRow)" :key="ref.module + ref.id" class="ref-card">
          <span class="ref-module">{{ ref.module }}</span>
          <span>#{{ ref.id }}</span>
          <span class="ref-status">{{ ref.status }}</span>
        </div>
      </div>
      <p v-else class="empty-state">暂无跨模块关联</p>
      <button class="btn" @click="expandedRow = null">关闭</button>
    </div>

    <FollowUpPanel
      v-if="(meta.key === 'follow_up' || meta.key === 'patrol_record') && activeEvent"
      :event="activeEvent"
      :role="currentRole"
      @close="activeEvent = null"
      @changed="onFollowUpChanged"
    />

    <!-- 巡护详情回查：实际办结事实和待补证事项 -->
    <div v-if="meta.key === 'patrol_record' && reviewDetail" class="ref-panel" data-testid="patrol-review">
      <h4>巡护回查</h4>
      <p>
        事件 {{ reviewDetail.event?.事件编号 }} · 区段 {{ reviewDetail.event?.区段 }} ·
        巡护人员 {{ reviewDetail.巡护人员 || '—' }} ·
        {{ reviewDetail.event?.报告已更新 ? '报告已更新' : '报告未更新' }}
      </p>
      <h5>封控事实</h5>
      <ul>
        <li v-for="seg in reviewDetail.封控事实 ?? []" :key="seg.id">
          {{ seg.名称 }}：{{ seg.封控 }}，{{ seg.复核 }}，临时警示{{ seg.临时警示 }}
        </li>
      </ul>
      <h5>已采纳处置</h5>
      <ul v-if="(reviewDetail.采用材料 ?? []).length">
        <li v-for="adoption in reviewDetail.采用材料 ?? []" :key="adoption.id">
          采用 #{{ adoption.id }} · 材料 #{{ adoption.材料 }} v{{ adoption.版本 }} ·
          {{ adoption.量测 }} · 经手人 {{ adoption.经手人 }} · 区段 {{ adoption.区段 }}
        </li>
      </ul>
      <p v-else class="empty-state">尚无已采纳处置</p>
      <h5>待补证事项</h5>
      <ul>
        <li v-for="item in reviewDetail.待补证事项 ?? []" :key="item">{{ item }}</li>
        <li v-if="!(reviewDetail.待补证事项 ?? []).length">无待补证事项</li>
      </ul>
      <button class="btn" type="button" @click="closeReview">关闭回查</button>
    </div>

    <!-- 威胁评估详情回查 + 按实际区段确认临时警示 -->
    <div v-if="meta.key === 'threat_assessment' && reviewDetail" class="ref-panel" data-testid="assessment-review">
      <h4>评估回查</h4>
      <p>
        事件 {{ reviewDetail.event?.事件编号 }} · {{ reviewDetail.报告已更新 ? '报告已更新' : '报告未更新' }}
      </p>
      <h5>已采纳处置</h5>
      <ul v-if="(reviewDetail.采用记录 ?? []).length">
        <li v-for="adoption in reviewDetail.采用记录 ?? []" :key="adoption.id">
          采用 #{{ adoption.id }} · 材料 #{{ adoption.材料 }} v{{ adoption.版本 }} ·
          {{ adoption.量测 }} · 经手人 {{ adoption.经手人 }} · 区段 {{ adoption.区段 }}
        </li>
      </ul>
      <p v-else class="empty-state">本评估尚未采用任何处置</p>
      <h5>待补证事项</h5>
      <ul>
        <li v-for="item in reviewDetail.待补证事项 ?? []" :key="item">{{ item }}</li>
        <li v-if="!(reviewDetail.待补证事项 ?? []).length">无待补证事项</li>
      </ul>
      <div class="review-row">
        <select v-model="warningSegment" aria-label="选择要确认临时警示的区段" data-testid="warning-segment">
          <option value="">选择区段</option>
          <option v-for="seg in (reviewDetail.event?.区段明细 ?? [])" :key="seg.id" :value="seg.id">
            {{ seg.名称 }}
          </option>
        </select>
        <button
          class="btn"
          type="button"
          data-testid="confirm-warning"
          :disabled="!warningSegment || !reviewDetail.event"
          @click="confirmWarning"
        >确认临时警示</button>
      </div>
      <p v-if="warningMessage" class="error-text" data-testid="warning-message">{{ warningMessage }}</p>
      <button class="btn" type="button" @click="closeReview">关闭回查</button>
    </div>

    <footer class="page-foot">
      <span>共 {{ meta.key === 'follow_up' ? eventTotal : total }} 条{{ meta.name }}记录</span>
      <span v-if="errorMessage" class="error-text">{{ errorMessage }}</span>
    </footer>
  </section>
</template>

<script setup lang="ts">
import { availableRoles, useWorkbench } from '@/composables/useWorkbench'
import FollowUpPanel from '@/views/FollowUpPanel.vue'

const props = defineProps<{ moduleKey: string }>()
const {
  meta, rows, total, errorMessage, filters, filterFields, showCreate, creating,
  createValues, createWarnings, expandedRow, currentRole, canCreate, crossRefs,
  stats, statusSummary, getRowRefs, toggleRowRefs, getAvailableActions,
  isWarnAction, isActionDisabled, onFieldChange, resetFilters, exportRows,
  openCreate, submitCreate, runAction,
  events, eventTotal, activeEvent, openEvent, reload, onFollowUpChanged,
  reviewDetail, warningSegment, warningMessage, openReview, closeReview,
  openLinkedEvent, confirmWarning,
} = useWorkbench(() => props.moduleKey)
</script>

<style scoped>
.link-nav {
  display: flex;
  align-items: center;
  gap: 6px;
  margin: 8px 0 12px;
  font-size: 13px;
}
.link-nav-label { color: #50665e; }
.link-arrow { color: #94a3b8; }
.link-tag {
  background: #e6ede7;
  padding: 2px 8px;
  border-radius: 4px;
  color: #175849;
  text-decoration: none;
  font-size: 12px;
}
.link-tag:hover { background: #dce9cc; }
.role-select {
  padding: 6px 10px;
  border: 1px solid #9eafa4;
  border-radius: 6px;
  font-size: 13px;
}
.status-badge {
  display: inline-block;
  padding: 2px 8px;
  border-radius: 10px;
  font-size: 12px;
  font-weight: 500;
}
.status-badge.status-已入库, .status-badge.status-信号正常, .status-badge.status-已归档,
.status-badge.status-已审核, .status-badge.status-已报到, .status-badge.status-已确认,
.status-badge.status-已康复, .status-badge.status-已放归, .status-badge.status-已发表,
.status-badge.status-已引用, .status-badge.status-已签发, .status-badge.status-已发布 {
  background: #dcfce7; color: #166534;
}
.status-badge.status-待登记, .status-badge.status-待部署, .status-badge.status-待调查,
.status-badge.status-待普查, .status-badge.status-待救护, .status-badge.status-待采集,
.status-badge.status-待填写, .status-badge.status-待整理, .status-badge.status-待评估,
.status-badge.status-待更新, .status-badge.status-待补充, .status-badge.status-待标注,
.status-badge.status-待复核, .status-badge.status-待分析, .status-badge.status-待立项,
.status-badge.status-待绘制, .status-badge.status-办理中 {
  background: #fef3c7; color: #92400e;
}
.status-badge.status-异常数据, .status-badge.status-需复查, .status-badge.status-需重查,
.status-badge.status-需跟进, .status-badge.status-需更新, .status-badge.status-待维修,
.status-badge.status-待更新 {
  background: #fee2e2; color: #991b1b;
}
.status-badge.status-已办结 { background: #dcfce7; color: #166534; }
.row-abnormal { background: #fff5f5; }
.row-pending { background: #fffbeb; }
.review-row { display: flex; gap: 8px; align-items: center; margin: 8px 0; }
.review-row select { padding: 6px 8px; border: 1px solid #9eafa4; border-radius: 6px; }
.tag-history {
  margin-left: 4px;
  font-size: 11px;
  color: #94a3b8;
  border: 1px solid #cbd5e1;
  border-radius: 4px;
  padding: 0 4px;
}
.cross-refs { min-width: 6em; }
.ref-count {
  color: #1f6feb;
  cursor: pointer;
  font-size: 12px;
  border-bottom: 1px dashed #1f6feb;
}
.no-ref { color: #94a3b8; }
.ref-panel {
  margin: 12px 0;
  padding: 16px;
  background: #fff;
  border: 1px solid #d8dee6;
  border-radius: 8px;
}
.ref-panel h4 { margin: 0 0 10px; }
.ref-grid { display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 10px; }
.ref-card {
  padding: 6px 10px;
  background: #f1f5f9;
  border-radius: 6px;
  font-size: 12px;
  display: flex;
  gap: 8px;
}
.ref-module { font-weight: 600; color: #175849; }
.ref-status { color: #94a3b8; }
.action-warn { color: #b42318 !important; }
.action-disabled { opacity: 0.4; cursor: not-allowed; }
.field-warn { color: #b45309; font-weight: normal; }
.legend-item { margin-right: 12px; color: #94a3b8; font-size: 12px; }
.legend-active { color: #1f2937; font-weight: 500; }
</style>
