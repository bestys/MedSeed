<template>
  <AdminLayout>
    <h1>内容管理</h1>
    <table>
      <thead>
        <tr>
          <th>标题</th>
          <th>分类</th>
          <th>主题</th>
          <th>状态</th>
          <th>多语审批</th>
          <th>下架记录</th>
          <th></th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="item in articles" :key="item.id">
          <td>{{ item.title }}</td>
          <td>{{ CATEGORY_LABELS[item.category] }}</td>
          <td>{{ item.theme_title || '-' }}</td>
          <td>{{ statusLabel(item.status) }}</td>
          <td>{{ translationSummary(item) }}</td>
          <td>{{ withdrawLabel(item) }}</td>
          <td class="actions">
            <router-link class="btn" :to="`/articles/${item.id}`">查看</router-link>
            <router-link v-if="canEdit(item)" class="btn" :to="`/articles/${item.id}/edit`">编辑</router-link>
            <button v-if="canReview(item)" class="btn" :disabled="busyId === item.id" @click="approve(item)">通过</button>
            <button v-if="canReview(item)" class="btn" :disabled="busyId === item.id" @click="reject(item)">驳回</button>
            <button v-if="canWithdraw(item)" class="danger" :disabled="busyId === item.id" @click="withdraw(item)">下架</button>
          </td>
        </tr>
      </tbody>
    </table>
    <p v-if="!articles.length">暂无内容</p>
    <p v-if="error" class="error">{{ error }}</p>
  </AdminLayout>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import { api } from '../../api/http'
import AdminLayout from '../../components/AdminLayout.vue'
import { CATEGORY_LABELS } from '../../constants'
import { useAuthStore } from '../../stores/auth'

const auth = useAuthStore()
const articles = ref([])
const busyId = ref(0)
const error = ref('')

const STATUS_LABELS = {
  draft: '草稿',
  pending_medical: '待医学审核',
  published: '已发布',
  withdrawn: '已下架'
}

function statusLabel(status) {
  return STATUS_LABELS[status] || status
}

function translationSummary(item) {
  if (item.status !== 'published') return '-'
  return item.for_reference_only ? '含未审批译文' : '中文已发布'
}

function canEdit(item) {
  return auth.canAuthor && item.status !== 'withdrawn'
}

function canReview(item) {
  return item.status === 'pending_medical' && auth.canAuthor && item.author_id !== auth.user?.id
}

function canWithdraw(item) {
  return auth.isAdmin && item.status === 'published'
}

function withdrawLabel(item) {
  if (item.status !== 'withdrawn') return '-'
  const when = item.withdrawn_at ? new Date(item.withdrawn_at).toLocaleString() : ''
  return [item.withdrawn_by_name || '未知', when, item.withdraw_reason].filter(Boolean).join(' · ')
}

async function load() {
  if (auth.isAdmin) {
    articles.value = await api('/api/articles?include_all=true')
    return
  }
  const mine = await api('/api/articles?mine=true')
  if (!auth.canAuthor) {
    articles.value = mine
    return
  }
  const pending = await api('/api/articles?status=pending_medical')
  const byId = new Map()
  for (const item of [...pending, ...mine]) byId.set(item.id, item)
  articles.value = [...byId.values()]
}

async function approve(item) {
  busyId.value = item.id
  error.value = ''
  try {
    await api(`/api/articles/${item.id}/medical-review`, {
      method: 'POST',
      body: JSON.stringify({ action: 'approve', comment: '' })
    })
    await load()
  } catch (err) {
    error.value = err.message || '审核失败'
  } finally {
    busyId.value = 0
  }
}

async function reject(item) {
  const comment = window.prompt('请填写驳回意见')
  if (!comment || !comment.trim()) return
  busyId.value = item.id
  error.value = ''
  try {
    await api(`/api/articles/${item.id}/medical-review`, {
      method: 'POST',
      body: JSON.stringify({ action: 'reject', comment: comment.trim() })
    })
    await load()
  } catch (err) {
    error.value = err.message || '驳回失败'
  } finally {
    busyId.value = 0
  }
}

async function withdraw(item) {
  const reason = window.prompt(`下架「${item.title}」的原因`)
  if (!reason || !reason.trim()) return
  busyId.value = item.id
  error.value = ''
  try {
    await api(`/api/articles/${item.id}/withdraw`, {
      method: 'POST',
      body: JSON.stringify({ reason: reason.trim() })
    })
    await load()
  } catch (err) {
    error.value = err.message || '下架失败'
  } finally {
    busyId.value = 0
  }
}

onMounted(load)
</script>

<style scoped>
table {
  width: 100%;
  background: #fff;
  border-collapse: collapse;
  margin-top: 1rem;
}
th, td {
  padding: 0.7rem;
  border-bottom: 1px solid #edf2f7;
  text-align: left;
}
.actions {
  display: flex;
  gap: 0.4rem;
  white-space: nowrap;
}
.error {
  color: #c53030;
  margin-top: 0.8rem;
}
</style>
