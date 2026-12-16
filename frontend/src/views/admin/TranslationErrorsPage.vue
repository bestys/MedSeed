<template>
  <AdminLayout>
    <header class="header">
      <div>
        <h1>翻译错误</h1>
        <p class="hint">审批通过时记下的 AI 出错点（自动对比 + 人工圈选）。可按语种、类型和来源筛选。</p>
      </div>
      <router-link class="ghost" to="/admin/approvals">去审批中心</router-link>
    </header>
    <div class="filters">
      <select v-model="locale" @change="load">
        <option value="">全部语种</option>
        <option v-for="(label, code) in localeOptions" :key="code" :value="code">{{ label }}</option>
      </select>
      <select v-model="errorType" @change="load">
        <option value="">全部类型</option>
        <option v-for="(label, code) in TRANSLATION_ERROR_TYPE_LABELS" :key="code" :value="code">{{ label }}</option>
      </select>
      <select v-model="source" @change="load">
        <option value="">全部来源</option>
        <option value="manual">人工圈选</option>
        <option value="diff">自动对比</option>
      </select>
      <input v-model="articleId" type="number" min="1" placeholder="文章 ID" @change="load" />
      <button @click="load">筛选</button>
    </div>
    <table>
      <thead>
        <tr>
          <th>文章</th>
          <th>语种</th>
          <th>类型</th>
          <th>来源</th>
          <th>原文片段</th>
          <th>修正</th>
          <th>说明</th>
          <th>审批人</th>
          <th>时间</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="item in items" :key="item.id">
          <td>
            <router-link :to="`/articles/${item.article_id}?locale=${item.locale}`">
              {{ item.article_title || '（已删除）' }}
            </router-link>
          </td>
          <td>{{ LOCALE_LABELS[item.locale] || item.locale }}</td>
          <td>{{ TRANSLATION_ERROR_TYPE_LABELS[item.error_type] || item.error_type }}</td>
          <td>{{ item.source === 'manual' ? '人工圈选' : '自动对比' }}</td>
          <td>{{ item.original_span || '—' }}</td>
          <td>{{ item.corrected_span || '—' }}</td>
          <td>{{ item.note || '—' }}</td>
          <td>{{ item.reviewer_name || '—' }}</td>
          <td>{{ formatTime(item.created_at) }}</td>
        </tr>
      </tbody>
    </table>
    <p v-if="!items.length" class="empty">还没有记录。在审批中心标错并「修正后通过」后会出现在这里。</p>
  </AdminLayout>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import { api } from '../../api/http'
import AdminLayout from '../../components/AdminLayout.vue'
import { LOCALE_LABELS, TRANSLATION_ERROR_TYPE_LABELS } from '../../constants'

const route = useRoute()
const items = ref([])
const locale = ref(String(route.query.locale || ''))
const errorType = ref(String(route.query.error_type || ''))
const source = ref(String(route.query.source || ''))
const articleId = ref(String(route.query.article_id || ''))
const localeOptions = computed(() => {
  const { zh, ...rest } = LOCALE_LABELS
  return rest
})

function formatTime(value) {
  if (!value) return '—'
  return String(value).replace('T', ' ').slice(0, 19)
}

async function load() {
  const params = new URLSearchParams()
  if (locale.value) params.set('locale', locale.value)
  if (errorType.value) params.set('error_type', errorType.value)
  if (source.value) params.set('source', source.value)
  if (articleId.value) params.set('article_id', articleId.value)
  const suffix = params.toString()
  items.value = await api(`/api/admin/translation-errors${suffix ? `?${suffix}` : ''}`)
}

onMounted(load)
</script>

<style scoped>
.header { display: flex; justify-content: space-between; gap: 1rem; margin-bottom: 1rem; }
.hint { color: #718096; }
.filters { display: flex; gap: 0.5rem; flex-wrap: wrap; margin-bottom: 1rem; }
table { width: 100%; border-collapse: collapse; background: #fff; }
th, td { text-align: left; padding: 0.65rem; border-bottom: 1px solid #edf2f7; vertical-align: top; }
a { color: #2b6cb0; }
.empty { color: #718096; padding: 1rem 0; }
</style>
