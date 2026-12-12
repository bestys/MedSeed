<template>
  <div class="profile-page">
    <header class="top">
      <BackLink fallback="/" />
      <h1>个人中心</h1>
    </header>
    <section class="card" v-if="auth.user">
      <p><strong>{{ auth.user.display_name }}</strong> · {{ ROLE_LABELS[auth.user.role] }}</p>
      <p class="muted">账号 {{ auth.user.username }}</p>
      <div class="actions">
        <router-link class="btn" to="/articles">科普文章</router-link>
        <router-link v-if="auth.canAuthor" class="btn" to="/articles/mine">我的文章</router-link>
        <router-link v-if="auth.canAuthor" class="btn" to="/articles/new">写文章</router-link>
        <router-link v-if="auth.isReviewer" class="btn" to="/admin/approvals">审批中心</router-link>
        <router-link v-if="auth.isAdmin || auth.isReviewer" class="btn primary" to="/admin/dashboard">管理后台</router-link>
        <button class="btn danger" @click="logout">退出登录</button>
      </div>
    </section>
    <section class="card">
      <h2>修改资料</h2>
      <form @submit.prevent="saveProfile">
        <label>显示名</label>
        <input v-model="profile.display_name" />
        <label>邮箱</label>
        <input v-model="profile.email" />
        <p v-if="message" class="ok">{{ message }}</p>
        <p v-if="error" class="error">{{ error }}</p>
        <button class="btn primary" type="submit">保存</button>
      </form>
    </section>
  </div>
</template>

<script setup>
import { reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { api } from '../../api/http'
import BackLink from '../../components/BackLink.vue'
import { ROLE_LABELS } from '../../constants'
import { useAuthStore } from '../../stores/auth'

const auth = useAuthStore()
const router = useRouter()
const message = ref('')
const error = ref('')
const profile = reactive({
  display_name: auth.user?.display_name || '',
  email: auth.user?.email || ''
})

async function saveProfile() {
  error.value = ''
  message.value = ''
  try {
    const user = await api('/api/auth/me', {
      method: 'PATCH',
      body: JSON.stringify(profile)
    })
    auth.save(auth.token, user)
    message.value = '已保存'
  } catch (err) {
    error.value = err.message
  }
}

async function logout() {
  await auth.logout()
  router.push('/login')
}
</script>

<style scoped>
.profile-page {
  max-width: 800px;
  margin: 0 auto;
  padding: 2rem 1rem 4rem;
}
.top a {
  color: #2b6cb0;
}
.card {
  background: #fff;
  border-radius: 12px;
  padding: 1.5rem;
  margin-top: 1rem;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.04);
}
.muted {
  color: #718096;
}
.actions {
  display: flex;
  flex-wrap: wrap;
  gap: 0.6rem;
  margin-top: 1rem;
}
form {
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
}
.ok {
  color: #2f855a;
}
.error {
  color: #c53030;
}
</style>
