<template>
  <AdminLayout>
    <header class="header">
      <div>
        <h1>资质管理</h1>
        <p class="hint">核验药师资格证、语言能力证明等注册材料，也可为已有账号补充上传。</p>
      </div>
    </header>
    <div class="filters">
      <input v-model="q" placeholder="搜索账号/文件名" @keyup.enter="appliedQuery = q" />
      <select v-model="reviewStatus" @change="load">
        <option value="">全部状态</option>
        <option value="pending">待核验</option>
        <option value="verified">已核验</option>
        <option value="rejected">未通过</option>
      </select>
      <select v-model="credentialType" @change="load">
        <option value="">全部类型</option>
        <option v-for="(label, code) in CREDENTIAL_TYPE_LABELS" :key="code" :value="code">
          {{ label }}
        </option>
      </select>
      <select v-model.number="userId" @change="load">
        <option :value="0">全部用户</option>
        <option v-for="person in people" :key="person.id" :value="person.id">
          {{ person.display_name }}（{{ person.username }}）
        </option>
      </select>
      <button @click="appliedQuery = q">筛选</button>
    </div>
    <CredentialList
      :user-id="userId || null"
      :query="appliedQuery"
      :review-status="reviewStatus"
      :credential-type="credentialType"
      :show-upload="Boolean(userId)"
    />
  </AdminLayout>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import { api } from '../../api/http'
import AdminLayout from '../../components/AdminLayout.vue'
import CredentialList from '../../components/CredentialList.vue'
import { CREDENTIAL_TYPE_LABELS } from '../../constants'

const q = ref('')
const appliedQuery = ref('')
const reviewStatus = ref('')
const credentialType = ref('')
const userId = ref(0)
const people = ref([])

async function loadPeople() {
  people.value = await api('/api/admin/users')
}

async function load() {
  await loadPeople()
}

onMounted(load)
</script>

<style scoped>
.header,
.filters {
  display: flex;
  justify-content: space-between;
  gap: 0.6rem;
  margin-bottom: 1rem;
}
.hint {
  color: #718096;
}
.filters {
  justify-content: flex-start;
  flex-wrap: wrap;
}
</style>
