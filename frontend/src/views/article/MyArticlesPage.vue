<template>
  <div class="page">
    <div class="container">
      <BackLink fallback="/profile" />
      <div class="head">
        <h1>我的文章</h1>
        <router-link class="btn primary" to="/articles/new">新建</router-link>
      </div>
      <div v-for="item in articles" :key="item.id" class="card">
        <h3>{{ item.title }}</h3>
        <p>{{ statusLabel(item.status) }} · {{ CATEGORY_LABELS[item.category] }}</p>
        <p v-if="item.theme_title">主题：{{ item.theme_title }}</p>
        <div class="actions">
          <router-link class="btn" :to="`/articles/${item.id}/edit`">编辑</router-link>
          <router-link v-if="item.status === 'published'" class="btn" :to="`/articles/${item.id}`">查看</router-link>
        </div>
      </div>
      <p v-if="!articles.length">还没有文章，可从主题管理「开始创作」或在此新建。</p>
    </div>
  </div>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import { api } from '../../api/http'
import BackLink from '../../components/BackLink.vue'
import { CATEGORY_LABELS } from '../../constants'

const articles = ref([])
const STATUS_LABELS = {
  draft: '草稿',
  pending_medical: '待医学审核',
  published: '已发布',
  withdrawn: '已下架'
}

function statusLabel(status) {
  return STATUS_LABELS[status] || status
}

onMounted(async () => {
  articles.value = await api('/api/articles?mine=true')
})
</script>

<style scoped>
.container {
  max-width: 860px;
  margin: 0 auto;
  padding: 2rem 1rem;
}
.head {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.card {
  background: #fff;
  padding: 1rem;
  border-radius: 10px;
  margin-top: 0.8rem;
}
.actions {
  display: flex;
  gap: 0.5rem;
  margin-top: 0.7rem;
}
</style>
