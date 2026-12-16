<template>
  <div class="page">
    <header class="hero">
      <div class="container">
        <BackLink fallback="/" tone="light" class="back" />
        <h1>{{ title }}</h1>
        <div class="toolbar">
          <select v-model="locale" @change="load">
            <option v-for="(label, key) in LOCALE_LABELS" :key="key" :value="key">{{ label }}</option>
          </select>
          <select v-if="!props.category" v-model="category" @change="load">
            <option value="">全部分类</option>
            <option v-for="(label, key) in CATEGORY_LABELS" :key="key" :value="key">{{ label }}</option>
          </select>
        </div>
      </div>
    </header>
    <div class="container list">
      <article v-for="item in articles" :key="item.id" class="card" @click="$router.push(`/articles/${item.id}?locale=${locale}`)">
        <div class="meta">
          <span class="tag">{{ CATEGORY_LABELS[item.category] || item.category }}</span>
          <span v-if="item.for_reference_only" class="warn">仅供参考</span>
        </div>
        <h2>{{ item.title }}</h2>
        <p>{{ item.excerpt }}</p>
      </article>
      <p v-if="!articles.length" class="empty">暂无已发布文章</p>
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import { api } from '../../api/http'
import BackLink from '../../components/BackLink.vue'
import { CATEGORY_LABELS, LOCALE_LABELS } from '../../constants'

const props = defineProps({
  category: { type: String, default: '' }
})

const route = useRoute()
const locale = ref(route.query.locale || 'zh')
const category = ref(props.category || route.query.category || '')
const articles = ref([])

const title = computed(() => {
  const cat = props.category || category.value
  return cat ? CATEGORY_LABELS[cat] || '科普文章' : '民族地区药学科普'
})

async function load() {
  const params = new URLSearchParams({ locale: locale.value })
  const cat = props.category || category.value
  if (cat) params.set('category', cat)
  articles.value = await api(`/api/articles?${params.toString()}`)
}

onMounted(load)
</script>

<style scoped>
.hero {
  background: linear-gradient(135deg, #2b6cb0, #38a169);
  color: #fff;
  padding: 2rem 0 1.5rem;
}
.container {
  max-width: 960px;
  margin: 0 auto;
  padding: 0 1rem;
}
.back {
  color: #fff;
}
.toolbar {
  display: flex;
  gap: 0.6rem;
  margin-top: 1rem;
}
.toolbar select {
  min-width: 8.5rem;
  background-color: rgba(255, 255, 255, 0.96);
  border: none;
  color: var(--text-color);
  box-shadow: 0 4px 12px rgba(16, 48, 86, 0.12);
}
.list {
  padding: 1.5rem 1rem 4rem;
  display: grid;
  gap: 1rem;
}
.card {
  background: #fff;
  border-radius: 12px;
  padding: 1.2rem;
  cursor: pointer;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.05);
}
.meta {
  display: flex;
  gap: 0.5rem;
  margin-bottom: 0.4rem;
}
.tag {
  background: #ebf8ff;
  color: #2b6cb0;
  padding: 0.1rem 0.5rem;
  border-radius: 999px;
  font-size: 0.8rem;
}
.warn {
  background: #feebc8;
  color: #c05621;
  padding: 0.1rem 0.5rem;
  border-radius: 999px;
  font-size: 0.8rem;
}
.empty {
  color: #718096;
}
</style>
