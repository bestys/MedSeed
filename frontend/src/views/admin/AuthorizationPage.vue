<template>
  <AdminLayout>
    <header class="header">
      <div>
        <h1>授权设置</h1>
        <p class="hint">审批人、管理员的注册申请需在此审核，并通过时设定角色与负责语种。</p>
      </div>
    </header>
    <div class="tabs">
      <button :class="{ active: tab === 'pending' }" @click="switchTab('pending')">
        待审核（{{ pending.length }}）
      </button>
      <button :class="{ active: tab === 'rejected' }" @click="switchTab('rejected')">
        未通过（{{ rejected.length }}）
      </button>
    </div>
    <table>
      <thead>
        <tr>
          <th>账号</th>
          <th>显示名</th>
          <th>申请身份</th>
          <th>建议语种</th>
          <th>授权角色</th>
          <th>负责语种</th>
          <th>资质</th>
          <th></th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="item in currentList" :key="item.id">
          <td>{{ item.username }}</td>
          <td>{{ item.display_name }}</td>
          <td>{{ ROLE_LABELS[item.requested_role] || item.requested_role || '-' }}</td>
          <td>{{ LOCALE_LABELS[item.locale_expertise] || item.locale_expertise || '-' }}</td>
          <td>
            <select v-model="drafts[item.id].role">
              <option value="user">普通用户</option>
              <option value="reviewer">审批人 / 药师</option>
              <option value="admin">管理员</option>
            </select>
          </td>
          <td>
            <select v-model="drafts[item.id].locale_expertise" :disabled="drafts[item.id].role !== 'reviewer'">
              <option value="">不指定</option>
              <option v-for="(label, code) in localeOptions" :key="code" :value="code">
                {{ label }}
              </option>
            </select>
          </td>
          <td>
            <button @click="openCredentials(item)">
              {{ credentialCount(item.id) ? `查看（${credentialCount(item.id)}）` : '暂无' }}
            </button>
          </td>
          <td class="actions">
            <button class="primary" @click="authorize(item, 'approve')">通过</button>
            <button v-if="tab === 'pending'" class="danger" @click="authorize(item, 'reject')">驳回</button>
          </td>
        </tr>
      </tbody>
    </table>
    <p v-if="!currentList.length" class="empty">当前没有{{ tab === 'pending' ? '待审核' : '未通过' }}申请。</p>
    <p v-if="error" class="error">{{ error }}</p>
    <p v-if="message" class="ok">{{ message }}</p>

    <div v-if="credentialUser" class="modal" @click.self="credentialUser = null">
      <div class="box">
        <header class="modal-head">
          <h3>{{ credentialUser.display_name }} 的资质</h3>
          <button @click="credentialUser = null">关闭</button>
        </header>
        <CredentialList :user-id="credentialUser.id" show-upload @changed="loadCredentials" />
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

const tab = ref('pending')
const pending = ref([])
const rejected = ref([])
const drafts = reactive({})
const credentials = ref([])
const credentialUser = ref(null)
const error = ref('')
const message = ref('')

const localeOptions = computed(() => {
  const { zh, ...rest } = LOCALE_LABELS
  return rest
})

const currentList = computed(() => (tab.value === 'pending' ? pending.value : rejected.value))

function ensureDraft(item) {
  if (!drafts[item.id]) {
    drafts[item.id] = {
      role: item.requested_role || 'reviewer',
      locale_expertise: item.locale_expertise || ''
    }
  }
}

function credentialCount(userId) {
  return credentials.value.filter((item) => item.user_id === userId).length
}

function openCredentials(item) {
  credentialUser.value = item
}

async function loadCredentials() {
  credentials.value = await api('/api/admin/credentials')
}

async function load() {
  const pendingRows = await api('/api/admin/users?approval_status=pending')
  const rejectedRows = await api('/api/admin/users?approval_status=rejected')
  ;[...pendingRows, ...rejectedRows].forEach(ensureDraft)
  pending.value = pendingRows
  rejected.value = rejectedRows
  await loadCredentials()
}

function switchTab(next) {
  tab.value = next
}

async function authorize(item, action) {
  error.value = ''
  message.value = ''
  const draft = drafts[item.id]
  if (action === 'approve' && draft.role === 'reviewer' && !credentialCount(item.id)) {
    if (!confirm(`${item.username} 尚未上传资质，仍要授权为审批人吗？`)) return
  }
  try {
    await api(`/api/admin/users/${item.id}/authorize`, {
      method: 'POST',
      body: JSON.stringify({
        action,
        role: action === 'approve' ? draft.role : undefined,
        locale_expertise:
          action === 'approve' && draft.role === 'reviewer' ? draft.locale_expertise || null : null
      })
    })
    message.value = action === 'approve' ? `已通过 ${item.username} 的申请` : `已驳回 ${item.username} 的申请`
    delete drafts[item.id]
    await load()
  } catch (err) {
    error.value = err.message
  }
}

onMounted(load)
</script>

<style scoped>
.header {
  margin-bottom: 1rem;
}
.hint,
.empty {
  color: #718096;
}
.tabs {
  display: flex;
  gap: 0.5rem;
  margin-bottom: 1rem;
}
.tabs button {
  min-height: 2rem;
  box-shadow: none;
}
.tabs button.active,
.tabs button.active:hover {
  background: #e8f2ff;
  color: #1a5fb4;
  border-color: #9ec5ea;
  box-shadow: none;
}
.actions {
  display: flex;
  gap: 0.4rem;
}
.error {
  color: #c53030;
  margin-top: 0.8rem;
}
.ok {
  color: #2f855a;
  margin-top: 0.8rem;
}
.empty {
  margin-top: 1rem;
}
.modal {
  position: fixed;
  inset: 0;
  background: rgba(36, 86, 140, 0.18);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 10;
}
.box {
  width: min(960px, 94vw);
  max-height: 88vh;
  overflow: auto;
  background: #fff;
  padding: 1.2rem 1.4rem;
  border-radius: 12px;
}
.modal-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 0.8rem;
}
.modal-head h3 {
  margin: 0;
}
</style>
