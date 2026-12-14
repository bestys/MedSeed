<template>
  <AdminLayout>
    <header class="header">
      <h1 class="page-title">四川民族地区药学科普平台数据看板</h1>
    </header>
    <div class="dashboard-grid">
      <div class="stat-card" v-for="stat in statsCards" :key="stat.title">
        <div class="stat-icon" :style="{ backgroundColor: stat.color }"><span>{{ stat.icon }}</span></div>
        <div>
          <div class="stat-value">{{ stat.value }}</div>
          <div class="stat-title">{{ stat.title }}</div>
        </div>
      </div>
    </div>
    <div class="charts-container">
      <div class="chart-card">
        <h3>实时搜索词云</h3>
        <div class="word-cloud">
          <span v-for="word in summary.word_cloud" :key="word.text" class="word-tag" :style="{ fontSize: word.size + 'px', color: word.color }">
            {{ word.text }}
          </span>
        </div>
      </div>
      <div class="chart-card">
        <h3>需求趋势分析</h3>
        <div class="trend-item" v-for="trend in summary.demand_trends" :key="trend.text">
          <span>{{ trend.text }}</span>
          <strong>{{ trend.count }}</strong>
        </div>
      </div>
    </div>
    <div class="chart-card">
      <div class="row">
        <h3>待创作主题优先级</h3>
        <button class="chart-btn" @click="$router.push('/admin/themes')">管理主题</button>
      </div>
      <div class="priority-item" v-for="(topic, index) in summary.pending_topics" :key="topic.id" @click="$router.push('/admin/themes')">
        <div class="rank">{{ index + 1 }}</div>
        <div>
          <div>{{ topic.title }}</div>
          <small>搜索 {{ topic.search_count }} 次 · {{ topic.affected_users_note }}</small>
        </div>
        <span class="badge" :class="topic.priority">{{ topic.priority }}</span>
      </div>
    </div>
    <div class="charts-container">
      <div class="chart-card">
        <h3>近 7 日阅读量</h3>
        <svg v-if="summary.view_trend.length" class="line-chart" viewBox="0 0 360 140" preserveAspectRatio="none">
          <polyline :points="viewLinePoints" fill="none" stroke="#2b7de9" stroke-width="3" />
          <circle v-for="point in viewDots" :key="point.date" :cx="point.x" :cy="point.y" r="3.5" fill="#2b7de9" />
        </svg>
        <div class="axis">
          <span v-for="item in summary.view_trend" :key="item.date">{{ item.date.slice(5) }}</span>
        </div>
      </div>
      <div class="chart-card">
        <h3>文章点击量 Top 10</h3>
        <div v-for="item in summary.top_articles" :key="item.id" class="content-stat-item">
          <div class="row"><span>{{ item.title }}</span><span>{{ item.view_count }}</span></div>
          <div class="bar"><div :style="{ width: barWidth(item.view_count) + '%', background: '#2b7de9' }"></div></div>
        </div>
        <p v-if="!summary.top_articles.length" class="muted">暂无阅读数据</p>
      </div>
    </div>
    <div class="charts-container">
      <div class="chart-card">
        <h3>AI 生成效率</h3>
        <p class="muted">字速 = 译文字数 / 耗时秒。与模型、语种、原文长度、是否重试有关。</p>
        <div class="kpi-row">
          <div><strong>{{ summary.generation.chars_per_sec || 0 }}</strong><span>字/秒</span></div>
          <div><strong>{{ summary.generation.avg_duration_ms || 0 }}</strong><span>篇均毫秒</span></div>
          <div><strong>{{ summary.generation.success_rate || 0 }}%</strong><span>成功率</span></div>
        </div>
        <p v-if="summary.generation.using_stub" class="warn">占位译文未计入成功率。</p>
        <ul class="factors">
          <li v-for="item in summary.generation.factors || []" :key="item">{{ item }}</li>
        </ul>
        <table v-if="summary.generation.by_model_locale?.length">
          <thead><tr><th>模型</th><th>语种</th><th>字/秒</th><th>成功率</th></tr></thead>
          <tbody>
            <tr v-for="row in summary.generation.by_model_locale" :key="row.model + row.locale">
              <td>{{ row.model }}</td>
              <td>{{ LOCALE_LABELS[row.locale] || row.locale }}</td>
              <td>{{ row.chars_per_sec }}</td>
              <td>{{ row.success_rate }}%</td>
            </tr>
          </tbody>
        </table>
      </div>
      <div class="chart-card">
        <div class="row">
          <h3>转换效率</h3>
          <button class="chart-btn" @click="$router.push('/admin/translation-errors')">查看错误列表</button>
        </div>
        <p class="muted">{{ summary.conversion.note }}</p>
        <div class="kpi-row">
          <div><strong>{{ summary.conversion.conversion_rate || 0 }}%</strong><span>转换效率</span></div>
          <div><strong>{{ summary.conversion.first_pass_rate || 0 }}%</strong><span>一次通过率</span></div>
          <div><strong>{{ summary.conversion.sample_size || 0 }}</strong><span>已审样本</span></div>
        </div>
        <div v-for="item in summary.conversion.error_types || []" :key="item.type" class="content-stat-item">
          <div class="row"><span>{{ TRANSLATION_ERROR_TYPE_LABELS[item.type] || item.type }}</span><span>{{ item.count }}</span></div>
        </div>
        <table v-if="summary.conversion.by_model_locale?.length">
          <thead><tr><th>模型</th><th>语种</th><th>转换效率</th><th>一次通过</th></tr></thead>
          <tbody>
            <tr v-for="row in summary.conversion.by_model_locale" :key="row.model + row.locale">
              <td>{{ row.model }}</td>
              <td>{{ LOCALE_LABELS[row.locale] || row.locale }}</td>
              <td>{{ row.conversion_rate }}%</td>
              <td>{{ row.first_pass_rate }}%</td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
    <div class="charts-container">
      <div class="chart-card">
        <h3>内容类型分布</h3>
        <div v-for="item in summary.content_stats" :key="item.key" class="content-stat-item">
          <div class="row"><span>{{ item.title }}</span><span>{{ item.value }}</span></div>
          <div class="bar"><div :style="{ width: item.percentage + '%', background: item.color }"></div></div>
        </div>
      </div>
      <div class="chart-card">
        <h3>快速操作</h3>
        <div class="actions-grid">
          <button @click="$router.push('/admin/themes')">创建新主题</button>
          <button @click="$router.push('/admin/unmet')">查看未满足需求</button>
          <button @click="$router.push('/admin/themes')">分配创作任务</button>
          <button @click="$router.push('/admin/content')">内容管理</button>
        </div>
      </div>
    </div>
  </AdminLayout>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { api } from '../../api/http'
import AdminLayout from '../../components/AdminLayout.vue'
import { LOCALE_LABELS, TRANSLATION_ERROR_TYPE_LABELS } from '../../constants'

const summary = ref({
  today_searches: 0,
  unmet_count: 0,
  unmet_rate: 0,
  coverage_rate: 0,
  word_cloud: [],
  demand_trends: [],
  pending_topics: [],
  content_stats: [],
  view_trend: [],
  top_articles: [],
  generation: {},
  conversion: {}
})

const maxViews = computed(() =>
  Math.max(1, ...((summary.value.top_articles || []).map((item) => item.view_count || 0)))
)

function barWidth(count) {
  return Math.max(4, Math.round(((count || 0) / maxViews.value) * 100))
}

const viewLinePoints = computed(() => viewDots.value.map((item) => `${item.x},${item.y}`).join(' '))
const viewDots = computed(() => {
  const rows = summary.value.view_trend || []
  const max = Math.max(1, ...rows.map((item) => item.count || 0))
  return rows.map((item, index) => ({
    ...item,
    x: rows.length <= 1 ? 180 : 20 + (index * 320) / (rows.length - 1),
    y: 120 - ((item.count || 0) / max) * 90
  }))
})

const statsCards = computed(() => [
  { title: '今日搜索次数', value: summary.value.today_searches, icon: '🔍', color: '#4285f4' },
  { title: '未满足需求', value: summary.value.unmet_count, icon: '❓', color: '#ea4335' },
  { title: '未满足率', value: `${summary.value.unmet_rate}%`, icon: '📈', color: '#fbbc05' },
  { title: '内容覆盖率', value: `${summary.value.coverage_rate}%`, icon: '✅', color: '#34a853' }
])

onMounted(async () => {
  summary.value = await api('/api/dashboard/summary')
})
</script>

<style scoped>
.header { margin-bottom: 1.5rem; }
.dashboard-grid {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 1rem;
  margin-bottom: 1.5rem;
}
.stat-card, .chart-card {
  background: #fff;
  border-radius: 12px;
  padding: 1.2rem;
  border: 1px solid #d7e3ee;
  box-shadow: 0 8px 24px rgba(36, 86, 140, 0.06);
}
.stat-card { display: flex; gap: 0.8rem; align-items: center; }
.stat-icon {
  width: 42px; height: 42px; border-radius: 10px; display: flex; align-items: center; justify-content: center;
}
.stat-value { font-size: 1.6rem; font-weight: 700; }
.stat-title { color: #718096; }
.charts-container { display: grid; grid-template-columns: 1fr 1fr; gap: 1rem; margin: 1rem 0; }
.word-cloud { display: flex; flex-wrap: wrap; gap: 0.6rem; }
.trend-item, .priority-item, .row, .content-stat-item .row {
  display: flex; justify-content: space-between; align-items: center; gap: 0.8rem;
}
.priority-item { padding: 0.7rem 0; border-bottom: 1px solid #edf2f7; cursor: pointer; }
.rank { width: 28px; height: 28px; border-radius: 50%; background: #edf2f7; display: flex; align-items: center; justify-content: center; }
.badge { padding: 0.15rem 0.5rem; border-radius: 999px; background: #edf2f7; }
.badge.high { background: #fed7d7; color: #c53030; }
.badge.medium { background: #feebc8; color: #c05621; }
.bar { height: 8px; background: #edf2f7; border-radius: 999px; overflow: hidden; margin: 0.3rem 0 0.8rem; }
.bar div { height: 100%; }
.actions-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 0.6rem; }
.actions-grid button, .chart-btn {
  min-height: 2.5rem;
  width: 100%;
}
.row .chart-btn { width: auto; min-width: 8.5rem; }
.line-chart { width: 100%; height: 140px; }
.axis { display: flex; justify-content: space-between; color: #718096; font-size: 0.8rem; }
.kpi-row { display: grid; grid-template-columns: repeat(3, 1fr); gap: 0.6rem; margin: 0.8rem 0; }
.kpi-row strong { display: block; font-size: 1.3rem; }
.kpi-row span, .muted { color: #718096; }
.warn { color: #c05621; }
.factors { margin: 0.4rem 0 0.8rem 1rem; color: #4a5568; }
table { width: 100%; border-collapse: collapse; font-size: 0.9rem; }
th, td { text-align: left; padding: 0.35rem 0.2rem; border-bottom: 1px solid #edf2f7; }
@media (max-width: 900px) {
  .dashboard-grid, .charts-container { grid-template-columns: 1fr; }
}
</style>
