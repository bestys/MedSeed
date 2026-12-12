<template>
  <AdminLayout>
    <header class="header">
      <h1>待处理科普主题 · 按优先级排序</h1>
      <button class="primary-btn" @click="openGenerateModal">+ 生成新主题</button>
    </header>
    <p v-if="notice" class="notice">{{ notice }}</p>

    <div v-for="group in groups" :key="group.key" class="priority-group">
      <div class="group-header">
        <h2><span class="dot" :class="group.key"></span>{{ group.label }}</h2>
        <span>{{ group.items.length }} 个主题</span>
      </div>
      <div class="themes-list">
        <div
          v-for="theme in group.items"
          :key="theme.id"
          class="theme-card"
          :class="['priority-' + theme.priority, { highlight: highlightedId === theme.id }]"
        >
          <h3>{{ theme.title }}</h3>
          <div class="theme-details">
            <div>搜索数据：{{ theme.search_count }} 次</div>
            <div>影响人群：{{ theme.affected_users_note || '待评估' }}</div>
            <div>分配：{{ theme.assigned_to_name || '待分配' }}</div>
            <div>截止：{{ theme.deadline || '-' }}</div>
            <div>状态：{{ statusLabel(theme.status) }}</div>
          </div>
          <div class="theme-actions-footer">
            <button class="action-btn outline" @click="$router.push('/admin/unmet')">查看搜索分析</button>
            <button v-if="auth.canAuthor && theme.status !== 'published'" class="action-btn" @click="claim(theme)">认领任务</button>
            <button v-if="theme.status === 'published' || auth.canAuthor" class="action-btn primary" @click="startCreation(theme)">
              {{ theme.status === 'published' ? '查看文章' : '开始创作' }}
            </button>
            <button
              class="action-btn danger"
              :disabled="deletingId === theme.id"
              @click="removeTheme(theme)"
            >删除</button>
          </div>
        </div>
      </div>
    </div>

    <div class="modal" v-if="showGenerateModal">
      <div class="modal-content">
        <div class="modal-header">
          <h2>生成新主题</h2>
          <button class="close-btn" @click="showGenerateModal = false">×</button>
        </div>
        <div class="modal-body">
          <div class="source-options">
            <button :class="{ active: generationSource === 'search' }" @click="generationSource = 'search'">搜索数据分析</button>
            <button :class="{ active: generationSource === 'manual' }" @click="generationSource = 'manual'">手动创建</button>
          </div>
          <div v-if="generationSource === 'search'">
            <p v-if="!pendingUnmet.length" class="hint">暂无待生成的搜索词，已生成的主题见上方列表。</p>
            <div class="preview-item" v-for="item in pendingUnmet" :key="item.query">
              <label>
                <input type="checkbox" :value="item.query" v-model="selectedQueries" />
                {{ item.query }}（{{ item.count }}次）
              </label>
            </div>
          </div>
          <div v-else class="manual">
            <input v-model="newTheme.title" placeholder="主题标题" />
            <textarea v-model="newTheme.description" placeholder="主题描述" />
            <select v-model="newTheme.priority">
              <option value="high">高优先级</option>
              <option value="medium">中优先级</option>
              <option value="low">低优先级</option>
            </select>
          </div>
        </div>
        <div class="modal-footer">
          <p v-if="generateError" class="error">{{ generateError }}</p>
          <button @click="showGenerateModal = false">取消</button>
          <button class="primary-btn" @click="generateThemes">创建</button>
        </div>
      </div>
    </div>
  </AdminLayout>
</template>

<script setup>
import { computed, nextTick, onMounted, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { api } from '../../api/http'
import AdminLayout from '../../components/AdminLayout.vue'
import { useAuthStore } from '../../stores/auth'

const auth = useAuthStore()
const route = useRoute()
const router = useRouter()
const themes = ref([])
const unmet = ref([])
const showGenerateModal = ref(false)
const generationSource = ref('search')
const newTheme = reactive({ title: '', description: '', priority: 'medium' })
const generateError = ref('')
const selectedQueries = ref([])
const notice = ref('')
const pinnedId = ref(0)
const deletingId = ref(0)

const highlightedId = computed(() => pinnedId.value || Number(route.query.highlight) || 0)

function queryKey(value) {
  return (value || '').trim()
}

const occupiedQueries = computed(() => {
  const keys = new Set()
  for (const theme of themes.value) {
    if (theme.origin_query) keys.add(queryKey(theme.origin_query))
    if (theme.title) keys.add(queryKey(theme.title))
  }
  return keys
})

const pendingUnmet = computed(() =>
  unmet.value.filter(
    (item) => !item.theme_id && !occupiedQueries.value.has(queryKey(item.query))
  )
)

const groups = computed(() => {
  const pin = highlightedId.value
  function inGroup(priority) {
    const items = themes.value.filter((t) => t.priority === priority)
    items.sort((a, b) => {
      if (a.id === pin) return -1
      if (b.id === pin) return 1
      return b.id - a.id
    })
    return items
  }
  return [
    { key: 'high', label: '高优先级 · 需3日内完成', items: inGroup('high') },
    { key: 'medium', label: '中优先级 · 需1周内完成', items: inGroup('medium') },
    { key: 'low', label: '低优先级', items: inGroup('low') }
  ]
})

function statusLabel(status) {
  return { unassigned: '待分配', in_progress: '创作中', published: '已上线' }[status] || status
}

async function load() {
  try {
    unmet.value = await api('/api/search/unmet')
  } catch {
    unmet.value = []
  }
  themes.value = await api('/api/themes')
}

function upsertTheme(theme) {
  const idx = themes.value.findIndex((item) => item.id === theme.id)
  if (idx >= 0) themes.value.splice(idx, 1)
  themes.value.unshift(theme)
}

async function revealTheme(theme, { silent = false } = {}) {
  pinnedId.value = theme.id
  if (!silent && theme.title) {
    notice.value = `已生成主题「${theme.title}」，已放到列表顶部高亮显示`
  }
  await nextTick()
  document.querySelector('.theme-card.highlight')?.scrollIntoView({ behavior: 'smooth', block: 'center' })
  router.replace({ query: { ...route.query, highlight: String(theme.id) } })
}

function openGenerateModal() {
  generateError.value = ''
  selectedQueries.value = []
  showGenerateModal.value = true
  api('/api/search/unmet')
    .then((rows) => {
      unmet.value = rows
    })
    .catch(() => {})
}

async function claim(theme) {
  await api(`/api/themes/${theme.id}/claim`, { method: 'POST' })
  await load()
}

async function removeTheme(theme) {
  if (!window.confirm(`确定删除主题「${theme.title}」？关联文章会保留，仅解除主题绑定。`)) {
    return
  }
  deletingId.value = theme.id
  notice.value = ''
  try {
    await api(`/api/themes/${theme.id}`, { method: 'DELETE' })
  } catch (err) {
    notice.value = err.message || '删除失败'
    deletingId.value = 0
    return
  }
  deletingId.value = 0
  themes.value = themes.value.filter((item) => item.id !== theme.id)
  if (pinnedId.value === theme.id) {
    pinnedId.value = 0
    const nextQuery = { ...route.query }
    delete nextQuery.highlight
    router.replace({ query: nextQuery })
  }
  try {
    unmet.value = await api('/api/search/unmet')
  } catch {
    unmet.value = []
  }
  notice.value = `已删除主题「${theme.title}」`
}

async function startCreation(theme) {
  if (theme.status === 'published' && theme.article_id) {
    router.push(`/articles/${theme.article_id}`)
    return
  }
  const data = await api(`/api/themes/${theme.id}/start-creation`, { method: 'POST' })
  router.push(`/articles/${data.article_id}/edit`)
}

async function generateThemes() {
  generateError.value = ''
  notice.value = ''
  if (generationSource.value === 'search') {
    if (!selectedQueries.value.length) {
      generateError.value = '请先勾选要生成的搜索词'
      return
    }
    const created = []
    try {
      for (const query of selectedQueries.value) {
        created.push(
          await api('/api/themes/from-unmet', {
            method: 'POST',
            body: JSON.stringify({ query, priority: 'high' })
          })
        )
      }
    } catch (err) {
      generateError.value = err.message || '生成失败'
      return
    }
    selectedQueries.value = []
    showGenerateModal.value = false
    created.forEach(upsertTheme)
    const createdQueries = new Set(created.map((item) => item.origin_query).filter(Boolean))
    unmet.value = unmet.value.map((item) =>
      createdQueries.has(item.query)
        ? { ...item, theme_id: created.find((theme) => theme.origin_query === item.query)?.id || item.theme_id }
        : item
    )
    await revealTheme(created[created.length - 1])
    return
  }
  if (!newTheme.title) {
    generateError.value = '请填写主题标题'
    return
  }
  let created
  try {
    created = await api('/api/themes', {
      method: 'POST',
      body: JSON.stringify(newTheme)
    })
  } catch (err) {
    generateError.value = err.message || '创建失败'
    return
  }
  newTheme.title = ''
  newTheme.description = ''
  showGenerateModal.value = false
  upsertTheme(created)
  await revealTheme(created)
}

onMounted(async () => {
  await load()
  if (highlightedId.value) {
    await revealTheme({ id: highlightedId.value, title: '' }, { silent: true })
  }
})
</script>

<style scoped>
.header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 1.5rem; }
.notice {
  background: #e8f2ff;
  color: #1e4f8b;
  border: 1px solid #c9def8;
  border-radius: 8px;
  padding: 0.7rem 1rem;
  margin: -0.5rem 0 1rem;
}
.hint { color: #718096; }
.primary-btn, .action-btn.primary {
  background: #2b6cb0; color: #fff; border: none; padding: 0.55rem 1rem; border-radius: 8px;
}
.priority-group { margin-bottom: 1.5rem; }
.group-header { display: flex; justify-content: space-between; margin-bottom: 0.8rem; }
.dot { display: inline-block; width: 10px; height: 10px; border-radius: 50%; margin-right: 0.4rem; }
.dot.high { background: #e53e3e; }
.dot.medium { background: #dd6b20; }
.dot.low { background: #38a169; }
.themes-list { display: grid; gap: 1rem; }
.theme-card {
  background: #fff;
  border-radius: 12px;
  padding: 1.2rem;
  border: 1px solid #d7e3ee;
  border-left: 4px solid #9bb8d4;
  box-shadow: 0 8px 24px rgba(36, 86, 140, 0.05);
}
.priority-high { border-left-color: #e53e3e; }
.priority-medium { border-left-color: #dd6b20; }
.priority-low { border-left-color: #38a169; }
.theme-card.highlight {
  outline: 2px solid #2b7de9;
  box-shadow: 0 0 0 4px rgba(43, 125, 233, 0.16);
}
.theme-details { display: grid; grid-template-columns: 1fr 1fr; gap: 0.4rem; color: #4a5568; margin: 0.8rem 0; }
.theme-actions-footer { display: flex; gap: 0.5rem; flex-wrap: wrap; }
.action-btn.danger { margin-left: auto; }
.modal { position: fixed; inset: 0; background: rgba(36, 86, 140, 0.18); display: flex; align-items: center; justify-content: center; }
.modal-content { background: #fff; width: 520px; max-width: 92%; border-radius: 12px; padding: 1.2rem; }
.modal-header, .modal-footer { display: flex; justify-content: space-between; align-items: center; gap: 0.6rem; }
.error { color: #c53030; margin-right: auto; }
.source-options { display: flex; gap: 0.5rem; margin: 1rem 0; }
.source-options button.active,
.source-options button.active:hover {
  background: var(--primary-color);
  color: #fff;
  border-color: transparent;
}
.manual { display: flex; flex-direction: column; gap: 0.5rem; }
.manual input,
.manual textarea,
.manual select {
  width: 100%;
}
.preview-item { margin: 0.4rem 0; }
.close-btn { border: none; background: none; font-size: 1.4rem; }
</style>
