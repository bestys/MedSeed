<template>
  <div class="page" v-if="article">
    <div class="container">
      <BackLink fallback="/articles" />
      <div class="langs">
        <button
          v-for="(label, key) in LOCALE_LABELS"
          :key="key"
          :class="{ active: locale === key }"
          @click="switchLocale(key)"
        >
          {{ label }}
        </button>
      </div>
      <p class="disclaimer">本内容用于药学科普，不能替代执业药师或医师的个性化指导。</p>
      <div v-if="article.status === 'withdrawn'" class="banner">
        本文已下架。{{ article.withdrawn_by_name || '管理员' }}
        <span v-if="withdrawnAt">于 {{ withdrawnAt }}</span>
        下架<span v-if="article.withdraw_reason">：{{ article.withdraw_reason }}</span>
      </div>
      <div v-if="rejectedLocale" class="banner">该语种译文未通过审批</div>
      <div v-else-if="pendingLocale" class="banner info">
        {{ pendingText }}
      </div>
      <div v-else-if="article.for_reference_only" class="banner">
        本内容尚未完成专业审批，仅供参考，不能替代执业药师或医师指导。
      </div>
      <p class="meta">
        {{ CATEGORY_LABELS[article.category] }}
        · {{ article.author_name }}
        <span v-if="article.theme_title"> · 主题：{{ article.theme_title }}</span>
      </p>
      <template v-if="!rejectedLocale && !pendingLocale">
        <h1>{{ article.title }}</h1>
        <article class="body">{{ article.body }}</article>
      </template>
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { api } from '../../api/http'
import BackLink from '../../components/BackLink.vue'
import { CATEGORY_LABELS, LOCALE_LABELS } from '../../constants'

const route = useRoute()
const router = useRouter()
const article = ref(null)
const locale = ref(route.query.locale || 'zh')
let pollTimer = 0

const rejectedLocale = computed(() => locale.value !== 'zh' && article.value?.translation_status === 'rejected')
const withdrawnAt = computed(() => {
  if (!article.value?.withdrawn_at) return ''
  return new Date(article.value.withdrawn_at).toLocaleString()
})
const pendingLocale = computed(() => {
  const status = article.value?.translation_status
  return locale.value !== 'zh' && ['translating', 'missing', 'failed'].includes(status)
})
const pendingText = computed(() => {
  const status = article.value?.translation_status
  if (status === 'failed') return '该语种翻译失败，请到编辑页重试。'
  if (status === 'translating') return '该语种正在翻译，页面会自动刷新。'
  return '该语种译文尚未生成。'
})

function stopPolling() {
  if (pollTimer) {
    window.clearInterval(pollTimer)
    pollTimer = 0
  }
}

function startPolling() {
  stopPolling()
  pollTimer = window.setInterval(load, 2000)
}

async function load() {
  article.value = await api(`/api/articles/${route.params.id}?locale=${locale.value}`)
  if (article.value?.translation_status === 'translating') startPolling()
  else stopPolling()
}

async function recordView() {
  try {
    await api(`/api/articles/${route.params.id}/view?locale=${locale.value}`, { method: 'POST' })
  } catch {
    /* 草稿或未发布不计入阅读 */
  }
}

function switchLocale(key) {
  locale.value = key
  router.replace({ query: { ...route.query, locale: key } })
}

watch(() => route.query.locale, (value) => {
  locale.value = value || 'zh'
  load()
})

onMounted(() => {
  load()
  recordView()
})
onUnmounted(stopPolling)
</script>

<style scoped>
.container {
  max-width: 800px;
  margin: 0 auto;
  padding: 2rem 1rem 4rem;
}
.langs {
  display: flex;
  gap: 0.4rem;
  margin: 1rem 0;
}
.langs button {
  border: 1px solid #cbd5e0;
  background: #fff;
  border-radius: 999px;
  padding: 0.3rem 0.9rem;
  min-height: 2rem;
  box-shadow: none;
}
.langs .active,
.langs .active:hover {
  background: var(--primary-color);
  color: #fff;
  border-color: transparent;
  box-shadow: 0 4px 10px rgba(43, 125, 233, 0.22);
}
.banner {
  background: #fffaf0;
  border: 1px solid #f6ad55;
  color: #c05621;
  padding: 0.8rem 1rem;
  border-radius: 8px;
  margin-bottom: 1rem;
}
.banner.info {
  background: #ebf8ff;
  border-color: #90cdf4;
  color: #2b6cb0;
}
.disclaimer {
  margin: 1rem 0;
  color: #4a5568;
  font-size: 0.92rem;
}
.meta {
  color: #718096;
}
.body {
  white-space: pre-wrap;
  line-height: 1.8;
  margin-top: 1rem;
}
</style>
