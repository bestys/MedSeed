<template>
  <AdminLayout>
    <header class="header">
      <div>
        <h1>用户管理</h1>
        <p class="hint">管理已通过审核的账号角色、状态和资质。待审申请请到授权设置处理。</p>
      </div>
      <div class="header-actions">
        <router-link class="ghost" to="/admin/authorizations">授权设置</router-link>
        <button class="primary" @click="openCreate">新建用户</button>
      </div>
    </header>

    <div class="stats">
      <div class="stat">
        <span class="stat-num">{{ users.length }}</span>
        <span class="stat-label">当前列表</span>
      </div>
      <div class="stat">
        <span class="stat-num">{{ countByRole.admin }}</span>
        <span class="stat-label">管理员</span>
      </div>
      <div class="stat">
        <span class="stat-num">{{ countByRole.reviewer }}</span>
        <span class="stat-label">审批人 / 药师</span>
      </div>
      <div class="stat">
        <span class="stat-num">{{ countByRole.user }}</span>
        <span class="stat-label">普通用户</span>
      </div>
    </div>

    <div class="filters">
      <input v-model="q" class="search" placeholder="搜索用户名 / 显示名" @keyup.enter="load" />
      <select v-model="role" @change="load">
        <option value="">全部角色</option>
        <option value="user">普通用户</option>
        <option value="reviewer">审批人 / 药师</option>
        <option value="admin">管理员</option>
      </select>
      <button @click="load">筛选</button>
    </div>

    <div class="table-wrap">
      <table>
        <thead>
          <tr>
            <th>账号</th>
            <th>显示名</th>
            <th>角色</th>
            <th>负责语种</th>
            <th>状态</th>
            <th>操作</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="item in users" :key="item.id" :class="{ inactive: !item.is_active }">
            <td>
              <div class="account">
                <span class="avatar" :class="item.role">{{ (item.display_name || item.username).slice(0, 1) }}</span>
                <div>
                  <strong>{{ item.username }}</strong>
                  <small>{{ ROLE_LABELS[item.role] || item.role }}</small>
                </div>
              </div>
            </td>
            <td>{{ item.display_name }}</td>
            <td>
              <select class="compact" :value="item.role" @change="patch(item, { role: $event.target.value })">
                <option value="user">普通用户</option>
                <option value="reviewer">审批人 / 药师</option>
                <option value="admin">管理员</option>
              </select>
            </td>
            <td>
              <span v-if="item.locale_expertise" class="chip">{{ LOCALE_LABELS[item.locale_expertise] || item.locale_expertise }}</span>
              <span v-else class="muted">未指定</span>
            </td>
            <td>
              <span class="badge" :class="item.is_active ? 'on' : 'off'">
                {{ item.is_active ? '启用' : '停用' }}
              </span>
            </td>
            <td class="ops">
              <button :class="{ danger: item.is_active }" @click="patch(item, { is_active: !item.is_active })">
                {{ item.is_active ? '停用' : '启用' }}
              </button>
              <button @click="openReset(item)">重置密码</button>
              <button @click="credentialUser = item">资质</button>
            </td>
          </tr>
        </tbody>
      </table>
      <p v-if="!users.length" class="empty">没有符合条件的用户。</p>
    </div>
    <p v-if="message" class="ok">{{ message }}</p>
    <p v-if="error" class="error">{{ error }}</p>

    <div v-if="credentialUser" class="modal" @click.self="credentialUser = null">
      <div class="box wide">
        <header class="modal-head">
          <div>
            <h3>{{ credentialUser.display_name }} 的资质</h3>
            <p class="hint">{{ credentialUser.username }}</p>
          </div>
          <button @click="credentialUser = null">关闭</button>
        </header>
        <CredentialList :user-id="credentialUser.id" show-upload />
      </div>
    </div>

    <div v-if="showCreate" class="modal" @click.self="showCreate = false">
      <div class="box">
        <h3>新建用户</h3>
        <p class="hint">管理员直接创建的账号无需再审核，创建后即可登录。</p>
        <label>用户名</label>
        <input v-model="form.username" placeholder="字母、数字或下划线" />
        <label>显示名</label>
        <input v-model="form.display_name" placeholder="页面上展示的名称" />
        <label>初始密码</label>
        <input v-model="form.password" placeholder="至少 8 位" type="password" />
        <label>角色</label>
        <select v-model="form.role">
          <option value="user">普通用户</option>
          <option value="reviewer">审批人 / 药师</option>
          <option value="admin">管理员</option>
        </select>
        <div class="actions">
          <button @click="showCreate = false">取消</button>
          <button class="primary" @click="create">创建</button>
        </div>
      </div>
    </div>

    <div v-if="resetUser" class="modal" @click.self="resetUser = null">
      <div class="box">
        <h3>重置密码</h3>
        <p class="hint">将为 {{ resetUser.username }} 设置新密码。</p>
        <label>新密码</label>
        <input v-model="resetPassword" type="password" placeholder="至少 8 位" />
        <div class="actions">
          <button @click="resetUser = null">取消</button>
          <button class="primary" @click="confirmReset">确认重置</button>
        </div>
      </div>
    </div>
  </AdminLayout>
</template>

<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import { api } from '../../api/http'
import AdminLayout from '../../components/AdminLayout.vue'
import CredentialList from '../../components/CredentialList.vue'
import { LOCALE_LABELS, ROLE_LABELS } from '../../constants'

const users = ref([])
const q = ref('')
const role = ref('')
const error = ref('')
const message = ref('')
const showCreate = ref(false)
const credentialUser = ref(null)
const resetUser = ref(null)
const resetPassword = ref('Password123')
const form = reactive({ username: '', display_name: '', password: 'Password123', role: 'user' })

const countByRole = computed(() => ({
  admin: users.value.filter((item) => item.role === 'admin').length,
  reviewer: users.value.filter((item) => item.role === 'reviewer').length,
  user: users.value.filter((item) => item.role === 'user').length
}))

async function load() {
  const params = new URLSearchParams()
  if (q.value) params.set('q', q.value)
  if (role.value) params.set('role', role.value)
  params.set('approval_status', 'approved')
  users.value = await api(`/api/admin/users?${params.toString()}`)
}

async function patch(item, payload) {
  error.value = ''
  message.value = ''
  try {
    await api(`/api/admin/users/${item.id}`, { method: 'PATCH', body: JSON.stringify(payload) })
    await load()
  } catch (err) {
    error.value = err.message
  }
}

function openReset(item) {
  resetUser.value = item
  resetPassword.value = 'Password123'
  error.value = ''
  message.value = ''
}

async function confirmReset() {
  if (!resetUser.value) return
  error.value = ''
  try {
    await api(`/api/admin/users/${resetUser.value.id}/reset-password`, {
      method: 'POST',
      body: JSON.stringify({ new_password: resetPassword.value })
    })
    message.value = `已重置 ${resetUser.value.username} 的密码`
    resetUser.value = null
  } catch (err) {
    error.value = err.message
  }
}

function openCreate() {
  form.username = ''
  form.display_name = ''
  form.password = 'Password123'
  form.role = 'user'
  showCreate.value = true
}

async function create() {
  error.value = ''
  message.value = ''
  try {
    await api('/api/admin/users', { method: 'POST', body: JSON.stringify(form) })
    showCreate.value = false
    message.value = '用户已创建'
    await load()
  } catch (err) {
    error.value = err.message
  }
}

onMounted(load)
</script>

<style scoped>
.header {
  display: flex;
  justify-content: space-between;
  gap: 1rem;
  align-items: flex-start;
  margin-bottom: 1.1rem;
}
.header-actions,
.filters,
.actions,
.ops {
  display: flex;
  gap: 0.55rem;
  align-items: center;
}
.hint {
  margin: 0.25rem 0 0;
  color: #718096;
  font-size: 0.9rem;
}
.stats {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 0.75rem;
  margin-bottom: 1rem;
}
.stat {
  background: #fff;
  border: 1px solid var(--border-color);
  border-radius: 14px;
  padding: 0.85rem 1rem;
  box-shadow: var(--shadow);
}
.stat-num {
  display: block;
  font-family: var(--font-serif);
  font-size: 1.45rem;
  color: #1e4f8b;
  line-height: 1.2;
}
.stat-label {
  color: #718096;
  font-size: 0.82rem;
}
.filters {
  background: #fff;
  border: 1px solid var(--border-color);
  border-radius: 14px;
  padding: 0.8rem;
  margin-bottom: 1rem;
  box-shadow: var(--shadow);
}
.search {
  flex: 1;
  min-width: 220px;
}
.table-wrap {
  background: #fff;
  border: 1px solid var(--border-color);
  border-radius: 14px;
  overflow: hidden;
  box-shadow: var(--shadow);
}
table {
  width: 100%;
  border-collapse: collapse;
  background: transparent;
  box-shadow: none;
  border: none;
}
th {
  font-size: 0.82rem;
  letter-spacing: 0.02em;
}
td {
  vertical-align: middle;
}
tr.inactive td {
  opacity: 0.72;
}
tbody tr:hover td {
  background: #f8fbff;
}
.account {
  display: flex;
  align-items: center;
  gap: 0.7rem;
}
.account small {
  display: block;
  color: #7b8b9c;
  font-size: 0.75rem;
  font-weight: 400;
}
.avatar {
  width: 36px;
  height: 36px;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  color: #fff;
  font-weight: 700;
  background: #6b8fb5;
  flex-shrink: 0;
}
.avatar.admin {
  background: linear-gradient(135deg, #2b7de9, #1a5fb4);
}
.avatar.reviewer {
  background: linear-gradient(135deg, #3cb371, #2f9e6a);
}
.avatar.user {
  background: linear-gradient(135deg, #7aa2d4, #4d7fb3);
}
.chip,
.badge {
  display: inline-flex;
  align-items: center;
  padding: 0.18rem 0.6rem;
  border-radius: 999px;
  font-size: 0.78rem;
  font-weight: 600;
}
.chip {
  background: #eef5ff;
  color: #1a5fb4;
}
.badge.on {
  background: #edf8f1;
  color: #276749;
}
.badge.off {
  background: #f4f6f8;
  color: #718096;
}
.muted {
  color: #a0aec0;
}
.compact {
  min-height: 2rem;
  padding-top: 0.28rem;
  padding-bottom: 0.28rem;
}
.ops {
  flex-wrap: wrap;
  justify-content: flex-end;
}
.empty {
  margin: 0;
  padding: 1.6rem;
  text-align: center;
  color: #718096;
}
.ok {
  color: #2f855a;
  margin-top: 0.8rem;
}
.error {
  color: #c53030;
  margin-top: 0.8rem;
}
.modal {
  position: fixed;
  inset: 0;
  background: rgba(36, 86, 140, 0.2);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 20;
  padding: 1rem;
}
.box {
  background: #fff;
  padding: 1.4rem 1.5rem;
  border-radius: 16px;
  display: flex;
  flex-direction: column;
  gap: 0.55rem;
  width: 420px;
  max-width: 100%;
  box-shadow: 0 20px 48px rgba(36, 86, 140, 0.16);
}
.box label {
  font-size: 0.82rem;
  color: #4a5568;
  margin-top: 0.2rem;
}
.box input,
.box select {
  width: 100%;
}
.box.wide {
  width: min(960px, 94vw);
  max-height: 88vh;
  overflow: auto;
}
.modal-head {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 0.8rem;
}
.modal-head h3 {
  margin: 0;
}
.actions {
  justify-content: flex-end;
  margin-top: 0.4rem;
}
@media (max-width: 900px) {
  .stats {
    grid-template-columns: 1fr 1fr;
  }
  .header {
    flex-direction: column;
  }
}
</style>
