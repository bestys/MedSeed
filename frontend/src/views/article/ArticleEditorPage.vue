<template>
  <div class="page">
    <div class="container">
      <BackLink fallback="/articles/mine" />
      <h1>{{ articleId ? '编辑文章' : '写一篇科普' }}</h1>
      <p v-if="form.theme_title" class="theme">关联主题：{{ form.theme_title }}</p>
      <p v-if="article?.status === 'draft' && article?.medical_comment" class="error">
        医学审核未通过：{{ article.medical_comment }}
      </p>
      <p v-else-if="article?.status === 'pending_medical'" class="hint">已提交医学审核，通过后才会生成四种语言译文。</p>
      <form @submit.prevent="save">
        <label>标题</label>
        <input v-model="form.title" required />
        <label>分类</label>
        <select v-model="form.category">
          <option v-for="(label, key) in CATEGORY_LABELS" :key="key" :value="key">{{ label }}</option>
        </select>
        <label>正文</label>
        <textarea v-model="form.body" rows="16" required />
        <p v-if="error" class="error">{{ error }}</p>
        <div class="actions">
          <button type="submit" class="btn" :disabled="busy">保存草稿</button>
          <button type="button" class="btn primary" :disabled="busy || article?.status === 'pending_medical'" @click="publish">
            {{ busy ? progressText : '提交医学审核' }}
          </button>
        </div>
      </form>
      <section v-if="article?.translations?.length" class="translations">
        <h2>多语译文（英 / 藏 / 彝 / 羌）</h2>
        <p v-if="translating" class="hint">正在生成英、藏、彝、羌译文，完成后会自动刷新。</p>
        <div v-for="item in article.translations" :key="item.locale" class="tr">
          <strong>{{ LOCALE_LABELS[item.locale] }}</strong>
          <span>{{ TRANSLATION_STATUS_LABELS[item.status] || item.status }}</span>
          <span v-if="item.for_reference_only" class="warn">仅供参考</span>
          <p v-if="item.title">{{ item.title }}</p>
          <p>审批人：{{ item.reviewer_name || '未分配' }}</p>
          <select v-model="reassign[item.locale]">
            <option :value="0">改派...</option>
            <option v-for="person in reviewers" :key="person.id" :value="person.id">
              {{ person.display_name }}
            </option>
          </select>
          <button class="btn" @click="changeReviewer(item.locale)">改派</button>
          <button v-if="item.status === 'failed'" class="btn" @click="retry(item.locale)">重试翻译</button>
          <p v-if="item.error_message" class="error">{{ item.error_message }}</p>
        </div>
      </section>
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted, onUnmounted, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { api } from '../../api/http'
import BackLink from '../../components/BackLink.vue'
import { CATEGORY_LABELS, LOCALE_LABELS, TRANSLATION_STATUS_LABELS } from '../../constants'

const route = useRoute()
const router = useRouter()
const articleId = ref(route.params.id ? Number(route.params.id) : null)
const article = ref(null)
const reviewers = ref([])
const error = ref('')
const reassign = reactive({})
const busy = ref(false)
let pollTimer = 0
const form = reactive({
  title: '',
  body: '',
  category: 'medication_guide',
  theme_id: route.query.theme_id ? Number(route.query.theme_id) : null,
  theme_title: ''
})

const translating = computed(() =>
  (article.value?.translations || []).some((item) => item.status === 'translating')
)
const progressText = computed(() => (translating.value ? '正在翻译四语…' : '正在提交…'))

function stopPolling() {
  if (pollTimer) {
    window.clearInterval(pollTimer)
    pollTimer = 0
  }
}

function startPolling() {
  stopPolling()
  pollTimer = window.setInterval(async () => {
    if (!articleId.value) return
    try {
      article.value = await api(`/api/articles/${articleId.value}`)
      if (!translating.value) stopPolling()
    } catch {
      stopPolling()
    }
  }, 2000)
}

async function load() {
  reviewers.value = await api('/api/reviewers')
  if (articleId.value) {
    article.value = await api(`/api/articles/${articleId.value}`)
    form.title = article.value.title
    form.body = article.value.body
    form.category = article.value.category
    form.theme_id = article.value.theme_id
    form.theme_title = article.value.theme_title
    if (translating.value) startPolling()
  }
}

async function persistDraft() {
  if (articleId.value) {
    article.value = await api(`/api/articles/${articleId.value}`, {
      method: 'PUT',
      body: JSON.stringify({ title: form.title, body: form.body, category: form.category })
    })
  } else {
    article.value = await api('/api/articles', {
      method: 'POST',
      body: JSON.stringify({
        title: form.title,
        body: form.body,
        category: form.category,
        theme_id: form.theme_id
      })
    })
    articleId.value = article.value.id
    router.replace(`/articles/${article.value.id}/edit`)
  }
}

async function save() {
  error.value = ''
  try {
    await persistDraft()
  } catch (err) {
    error.value = err.message
  }
}

async function publish() {
  error.value = ''
  busy.value = true
  try {
    await persistDraft()
    article.value = await api(`/api/articles/${articleId.value}/publish`, { method: 'POST' })
    if (translating.value) startPolling()
  } catch (err) {
    error.value = err.message
  } finally {
    busy.value = false
  }
}

async function changeReviewer(locale) {
  const reviewerId = Number(reassign[locale])
  if (!reviewerId) return
  article.value = await api(`/api/articles/${articleId.value}/translations/${locale}/reviewer`, {
    method: 'PATCH',
    body: JSON.stringify({ reviewer_id: reviewerId })
  })
}

async function retry(locale) {
  busy.value = true
  try {
    article.value = await api(`/api/articles/${articleId.value}/translations/${locale}/retry`, {
      method: 'POST'
    })
    if (translating.value) startPolling()
  } catch (err) {
    error.value = err.message
  } finally {
    busy.value = false
  }
}

onMounted(load)
onUnmounted(stopPolling)
</script>

<style scoped>
.container {
  max-width: 860px;
  margin: 0 auto;
  padding: 2rem 1rem 4rem;
}
form,
.tr {
  display: flex;
  flex-direction: column;
  gap: 0.45rem;
}
.actions {
  display: flex;
  gap: 0.6rem;
}
.theme {
  color: #2b6cb0;
}
.hint {
  color: #2b6cb0;
  margin: 0.4rem 0 0;
}
.translations {
  margin-top: 2rem;
}
.tr {
  background: #fff;
  padding: 1rem;
  border-radius: 10px;
  margin-top: 0.8rem;
}
.warn {
  color: #c05621;
}
.error {
  color: #c53030;
}
</style>
