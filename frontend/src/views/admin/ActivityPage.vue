<template>
  <AdminLayout>
    <header class="header">
      <div>
        <h1>用户行为</h1>
        <p class="hint">记录每次登录、最后活动、退出时间和本会话阅读篇数。超过 15 分钟无心跳视为超时退出。</p>
      </div>
    </header>
    <table>
      <thead>
        <tr>
          <th>账号</th>
          <th>登录</th>
          <th>退出</th>
          <th>时长</th>
          <th>阅读篇数</th>
          <th>状态</th>
          <th></th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="item in sessions" :key="item.id">
          <td>
            <strong>{{ item.display_name }}</strong>
            <div class="muted">{{ item.username }}</div>
          </td>
          <td>{{ formatTime(item.login_at) }}</td>
          <td>{{ item.logout_at ? formatTime(item.logout_at) : '—' }}</td>
          <td>{{ formatDuration(item.duration_seconds) }}</td>
          <td>{{ item.article_view_count }}</td>
          <td>
            <span class="badge" :class="item.is_open ? 'on' : 'off'">
              {{ item.is_open ? '在线' : reasonLabel(item.ended_reason) }}
            </span>
          </td>
          <td><button @click="open(item)">阅读明细</button></td>
        </tr>
      </tbody>
    </table>
    <p v-if="!sessions.length" class="empty">暂无登录记录。</p>

    <div v-if="detail" class="modal" @click.self="detail = null">
      <div class="box">
        <header class="modal-head">
          <div>
            <h3>{{ detail.display_name }} 的阅读</h3>
            <p class="hint">{{ formatTime(detail.login_at) }} 起，共 {{ detail.article_view_count }} 篇</p>
          </div>
          <button @click="detail = null">关闭</button>
        </header>
        <ul>
          <li v-for="view in detail.views" :key="view.article_id + view.created_at">
            <router-link :to="`/articles/${view.article_id}?locale=${view.locale}`">{{ view.title }}</router-link>
            <span class="muted">{{ LOCALE_LABELS[view.locale] || view.locale }} · {{ formatTime(view.created_at) }}</span>
          </li>
        </ul>
        <p v-if="!detail.views.length" class="empty">该会话尚未阅读文章。</p>
      </div>
    </div>
  </AdminLayout>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import { api } from '../../api/http'
import AdminLayout from '../../components/AdminLayout.vue'
import { LOCALE_LABELS } from '../../constants'

const sessions = ref([])
const detail = ref(null)

function formatTime(value) {
  if (!value) return '—'
  return String(value).replace('T', ' ').slice(0, 19)
}

function formatDuration(seconds) {
  const total = Number(seconds) || 0
  const hours = Math.floor(total / 3600)
  const minutes = Math.floor((total % 3600) / 60)
  const rest = total % 60
  if (hours) return `${hours}小时${minutes}分`
  if (minutes) return `${minutes}分${rest}秒`
  return `${rest}秒`
}

function reasonLabel(reason) {
  return { logout: '已退出', timeout: '超时退出', expire: '已过期' }[reason] || '已结束'
}

async function open(item) {
  detail.value = await api(`/api/admin/sessions/${item.id}`)
}

onMounted(async () => {
  sessions.value = await api('/api/admin/sessions')
})
</script>

<style scoped>
.header { margin-bottom: 1rem; }
.hint, .muted { color: #718096; font-size: 0.9rem; }
table { width: 100%; border-collapse: collapse; background: #fff; }
th, td { text-align: left; padding: 0.7rem; border-bottom: 1px solid #edf2f7; }
.badge { padding: 0.15rem 0.5rem; border-radius: 999px; }
.badge.on { background: #c6f6d5; color: #276749; }
.badge.off { background: #edf2f7; color: #4a5568; }
.empty { color: #718096; padding: 1rem 0; }
.modal {
  position: fixed; inset: 0; background: rgba(15, 23, 42, 0.35);
  display: flex; align-items: center; justify-content: center; z-index: 20;
}
.box { width: min(560px, 92vw); background: #fff; border-radius: 12px; padding: 1rem 1.2rem; }
.modal-head { display: flex; justify-content: space-between; gap: 1rem; margin-bottom: 0.8rem; }
ul { list-style: none; display: grid; gap: 0.6rem; }
li { display: grid; }
a { color: #2b6cb0; }
</style>
