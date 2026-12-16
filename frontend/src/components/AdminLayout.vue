<template>
  <div class="admin-layout">
    <aside class="sidebar">
      <div class="brand">
        <div class="logo">民族地区药学科普</div>
        <div class="logo-sub">四川 · 甘孜阿坝凉山</div>
      </div>
      <nav class="nav-menu">
        <router-link
          v-for="item in visibleItems"
          :key="item.to"
          :to="item.to"
          class="nav-item"
          :class="{ active: isActive(item) }"
        >
          <span class="nav-icon">{{ item.icon }}</span>
          <span class="nav-text">{{ item.label }}</span>
        </router-link>
      </nav>
      <div class="user-info" @click="$router.push('/profile')">
        <div class="avatar">{{ avatar }}</div>
        <div class="user-details">
          <div class="user-name">{{ auth.user?.display_name || '未登录' }}</div>
          <div class="user-role">{{ roleLabel }}</div>
        </div>
      </div>
    </aside>
    <div class="workspace">
      <header class="topbar">
        <p class="crumb">浅色工作台 · 内容生产与审批</p>
        <div class="topbar-actions">
          <BackLink class="ghost" fallback="/" />
          <router-link class="ghost" to="/">返回前台</router-link>
          <router-link class="ghost" to="/profile">个人中心</router-link>
        </div>
      </header>
      <div class="main-content">
        <slot />
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import { useAuthStore } from '../stores/auth'
import BackLink from './BackLink.vue'

const props = defineProps({
  active: { type: String, default: '' }
})

const route = useRoute()
const auth = useAuthStore()

const items = [
  { to: '/admin/dashboard', label: '数据概览', icon: '📊', roles: ['admin', 'reviewer'] },
  { to: '/admin/unmet', label: '未满足需求', icon: '🔍', roles: ['admin', 'reviewer'] },
  { to: '/admin/users', label: '用户管理', icon: '👥', roles: ['admin'] },
  { to: '/admin/activity', label: '用户行为', icon: '🕒', roles: ['admin'] },
  { to: '/admin/authorizations', label: '授权设置', icon: '🔑', roles: ['admin'] },
  { to: '/admin/credentials', label: '资质管理', icon: '📄', roles: ['admin'] },
  { to: '/admin/content', label: '内容管理', icon: '📝', roles: ['admin', 'reviewer'] },
  { to: '/admin/themes', label: '主题管理', icon: '🏷️', roles: ['admin', 'reviewer'] },
  { to: '/admin/approvals', label: '审批中心', icon: '✅', roles: ['admin', 'reviewer'] },
  { to: '/admin/translation-errors', label: '翻译错误', icon: '⚠️', roles: ['admin', 'reviewer'] },
  { to: '/admin/settings', label: '系统设置', icon: '⚙️', roles: ['admin'] }
]

const visibleItems = computed(() =>
  items.filter((item) => item.roles.includes(auth.user?.role || ''))
)

const avatar = computed(() => (auth.user?.display_name || '用').slice(0, 1))
const roleLabel = computed(() => {
  const map = { admin: '管理员', reviewer: '审批人 / 药师', user: '普通用户' }
  return map[auth.user?.role] || ''
})

function isActive(item) {
  if (props.active) return item.to.includes(props.active)
  return route.path === item.to || route.path.startsWith(item.to + '/')
}
</script>

<style scoped>
.admin-layout {
  display: flex;
  min-height: 100vh;
  background: var(--bg-color);
  color: var(--text-color);
}
.sidebar {
  width: 248px;
  background: var(--sidebar-bg);
  border-right: 1px solid var(--border-color);
  padding: 1.4rem 1rem 1.2rem;
  display: flex;
  flex-direction: column;
}
.brand {
  padding: 0.2rem 0.7rem 1.4rem;
}
.logo {
  font-family: var(--font-serif);
  font-size: 1.45rem;
  font-weight: 700;
  color: #1e4f8b;
  letter-spacing: 0.04em;
}
.logo-sub {
  margin-top: 0.15rem;
  font-size: 0.78rem;
  color: var(--text-light);
}
.nav-menu {
  display: flex;
  flex-direction: column;
  gap: 0.28rem;
  flex: 1;
}
.nav-item {
  display: flex;
  align-items: center;
  padding: 0.7rem 0.85rem;
  border-radius: 10px;
  color: #3d5368;
  transition: background-color 0.15s ease, color 0.15s ease;
}
.nav-item:hover {
  background: #f3f8fd;
  color: #1e4f8b;
}
.nav-item.active {
  background: var(--primary-soft);
  color: #1a5fb4;
  font-weight: 600;
  box-shadow: inset 3px 0 0 var(--primary-color);
}
.nav-icon {
  margin-right: 0.7rem;
  font-size: 1.05rem;
}
.user-info {
  margin-top: 1rem;
  display: flex;
  align-items: center;
  padding: 0.85rem;
  border-radius: 12px;
  background: #f4f9ff;
  border: 1px solid #dceaf7;
  cursor: pointer;
}
.avatar {
  width: 40px;
  height: 40px;
  border-radius: 50%;
  background: linear-gradient(135deg, #5aa2ff, #2f9e6a);
  color: #fff;
  display: flex;
  align-items: center;
  justify-content: center;
  font-weight: 700;
  margin-right: 0.75rem;
}
.user-name {
  font-weight: 600;
  color: var(--text-color);
}
.user-role {
  font-size: 0.78rem;
  color: var(--text-light);
}
.workspace {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
}
.topbar {
  height: 64px;
  background: #fff;
  border-bottom: 1px solid var(--border-color);
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 1.6rem;
}
.crumb {
  color: var(--text-light);
  font-size: 0.9rem;
}
.topbar-actions {
  display: flex;
  gap: 0.7rem;
  align-items: center;
}
.topbar-actions :deep(.back-link) {
  margin-bottom: 0;
}
.ghost {
  padding: 0.35rem 0.85rem;
  min-height: 2rem;
  border-radius: 999px;
  font-size: 0.85rem;
  box-shadow: none;
}
.main-content {
  flex: 1;
  padding: 1.6rem 1.8rem 2.4rem;
  background:
    radial-gradient(circle at top right, rgba(43, 125, 233, 0.06), transparent 28%),
    var(--bg-color);
}
.main-content :deep(h1),
.main-content :deep(.page-title) {
  font-family: var(--font-serif);
  color: #1e4f8b;
  font-size: 1.55rem;
}
.main-content :deep(table) {
  width: 100%;
  background: #fff;
  border-collapse: collapse;
  border: 1px solid var(--border-color);
  border-radius: 12px;
  overflow: hidden;
  box-shadow: var(--shadow);
}
.main-content :deep(th) {
  background: #eef5fc;
  color: #3d5a73;
  font-weight: 600;
}
.main-content :deep(th),
.main-content :deep(td) {
  padding: 0.75rem 0.85rem;
  border-bottom: 1px solid #edf3f8;
  text-align: left;
}
.main-content :deep(input),
.main-content :deep(select),
.main-content :deep(textarea),
.main-content :deep(button) {
  border-radius: var(--control-radius);
}
</style>
