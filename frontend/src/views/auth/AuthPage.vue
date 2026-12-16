<template>
  <div class="auth-page">
    <div class="auth-card">
      <p class="eyebrow">四川民族地区药学科普平台</p>
      <h1>{{ mode === 'login' ? '登录' : '注册' }}</h1>
      <p class="hint">{{ hint }}</p>
      <form v-if="!success" @submit.prevent="submit">
        <label>用户名</label>
        <input v-model="form.username" required minlength="3" maxlength="32" />
        <template v-if="mode === 'register'">
          <label>显示名</label>
          <input v-model="form.display_name" />
          <label>申请身份</label>
          <select v-model="form.requested_role">
            <option value="user">普通用户（无需审核）</option>
            <option value="reviewer">审批人 / 药师（需管理员审核）</option>
            <option value="admin">管理员（需管理员审核）</option>
          </select>
          <template v-if="form.requested_role === 'reviewer'">
            <label>负责语种（可选）</label>
            <select v-model="form.locale_expertise">
              <option value="">暂不指定</option>
              <option v-for="(label, code) in localeOptions" :key="code" :value="code">
                {{ label }}
              </option>
            </select>
            <label>资质类型</label>
            <select v-model="form.credential_type">
              <option v-for="(label, code) in CREDENTIAL_TYPE_LABELS" :key="code" :value="code">
                {{ label }}
              </option>
            </select>
            <label>资质文件（必传，PDF/JPG/PNG，最多 5 个）</label>
            <input type="file" multiple accept=".pdf,.jpg,.jpeg,.png,.webp,application/pdf,image/*" @change="onPickFiles" />
            <p v-if="fileNames" class="file-hint">已选择：{{ fileNames }}</p>
            <label>资质说明（可选）</label>
            <input v-model="form.credential_note" placeholder="如：执业药师证编号、发证机关" />
          </template>
        </template>
        <label>密码</label>
        <input v-model="form.password" type="password" required minlength="8" />
        <p v-if="error" class="error">{{ error }}</p>
        <button type="submit" class="primary" :disabled="loading">
          {{ submitLabel }}
        </button>
      </form>
      <p v-else class="success">{{ success }}</p>
      <p class="switch">
        <router-link v-if="mode === 'login'" to="/register">没有账号？去注册</router-link>
        <router-link v-else to="/login">已有账号？去登录</router-link>
        <router-link to="/">返回首页</router-link>
      </p>
      <div v-if="mode === 'login'" class="seed-box">
        <strong>案例账号（密码均为 Password123）</strong>
        <ul>
          <li>admin · 管理员</li>
          <li>zhangyaoshi · 内分泌科药师</li>
          <li>reviewer_en / reviewer_bo / reviewer_ii / reviewer_qxs · 英藏彝羌审批人</li>
          <li>demo · 普通读者</li>
        </ul>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useAuthStore } from '../../stores/auth'
import { CREDENTIAL_TYPE_LABELS, LOCALE_LABELS } from '../../constants'

const props = defineProps({
  mode: { type: String, default: 'login' }
})

const auth = useAuthStore()
const router = useRouter()
const route = useRoute()
const loading = ref(false)
const error = ref('')
const success = ref('')
const form = reactive({
  username: '',
  password: '',
  display_name: '',
  requested_role: 'user',
  locale_expertise: '',
  credential_type: 'pharmacist_license',
  credential_note: ''
})
const files = ref([])

const fileNames = computed(() => files.value.map((item) => item.name).join('、'))

function onPickFiles(event) {
  files.value = [...(event.target.files || [])]
}

const localeOptions = computed(() => {
  const { zh, ...rest } = LOCALE_LABELS
  return rest
})

const hint = computed(() => {
  if (props.mode === 'login') return '使用案例账号体验搜索-主题-发布闭环'
  if (form.requested_role === 'user') return '普通用户注册后即可搜索和阅读科普文章'
  if (form.requested_role === 'reviewer') return '药师 / 语言审批人需上传资质，提交后由管理员核验并设定权限'
  return '管理员申请提交后，需等待现有管理员审核并设定权限'
})

const submitLabel = computed(() => {
  if (loading.value) return '处理中...'
  if (props.mode === 'login') return '登录'
  return form.requested_role === 'user' ? '注册并登录' : '提交申请'
})

async function submit() {
  loading.value = true
  error.value = ''
  success.value = ''
  try {
    if (props.mode === 'login') {
      await auth.login(form.username, form.password)
    } else {
      if (form.requested_role === 'reviewer' && !files.value.length) {
        error.value = '请上传药师资格证或语言能力证明'
        return
      }
      let payload
      if (form.requested_role === 'reviewer') {
        payload = new FormData()
        payload.append('username', form.username)
        payload.append('password', form.password)
        payload.append('display_name', form.display_name || form.username)
        payload.append('requested_role', form.requested_role)
        if (form.locale_expertise) payload.append('locale_expertise', form.locale_expertise)
        payload.append('credential_type', form.credential_type)
        payload.append('credential_note', form.credential_note)
        files.value.forEach((file) => payload.append('files', file))
      } else {
        payload = {
          username: form.username,
          password: form.password,
          display_name: form.display_name || form.username,
          requested_role: form.requested_role
        }
      }
      const data = await auth.register(payload)
      if (data.pending_approval) {
        success.value = data.message || '申请已提交，请等待管理员审核后再登录'
        return
      }
    }
    const redirect = route.query.redirect || (auth.isAdmin ? '/admin/dashboard' : '/profile')
    router.push(String(redirect))
  } catch (err) {
    error.value = err.message
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
.auth-page {
  min-height: 100vh;
  display: flex;
  align-items: center;
  justify-content: center;
  background:
    radial-gradient(circle at 12% 20%, #d7ecff 0, transparent 36%),
    radial-gradient(circle at 88% 8%, #d9f5e8 0, transparent 32%),
    #eef5fb;
  padding: 2rem;
}
.file-hint {
  margin: 0;
  font-size: 0.8rem;
  color: #4a5568;
}
.auth-card {
  width: 100%;
  max-width: 460px;
  background: #fff;
  border-radius: 16px;
  padding: 2rem;
  box-shadow: 0 18px 40px rgba(36, 86, 140, 0.1);
  border: 1px solid #d7e3ee;
}
.eyebrow {
  color: #2b6cb0;
  font-weight: 600;
  margin-bottom: 0.4rem;
}
h1 {
  margin-bottom: 0.4rem;
  font-family: var(--font-serif);
  color: #1e4f8b;
}
.hint,
.switch {
  color: #718096;
  font-size: 0.9rem;
}
form {
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
  margin: 1.2rem 0;
}
label {
  font-size: 0.85rem;
  color: #4a5568;
}
.primary {
  margin-top: 0.5rem;
  width: 100%;
  min-height: 2.65rem;
  padding: 0.8rem;
}
.error {
  color: #c53030;
}
.success {
  margin: 1.2rem 0;
  padding: 0.9rem 1rem;
  background: #edf8f1;
  color: #276749;
  border-radius: 8px;
  line-height: 1.5;
}
.switch {
  display: flex;
  justify-content: space-between;
}
.switch a {
  color: #2b6cb0;
}
.seed-box {
  margin-top: 1.2rem;
  background: #f7fafc;
  border-radius: 10px;
  padding: 1rem;
  font-size: 0.85rem;
  color: #4a5568;
}
.seed-box ul {
  margin: 0.5rem 0 0 1rem;
}
</style>
