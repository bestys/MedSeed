<template>
  <AdminLayout>
    <h1>系统设置 · 语言默认审批人</h1>
    <p class="hint">发布文章后会按语言自动推送到下列审批人，之后仍可在编辑页改派。</p>
    <div v-for="item in defaults" :key="item.locale" class="row">
      <strong>{{ LOCALE_LABELS[item.locale] }}</strong>
      <select v-model="item.reviewer_id" @change="save(item)">
        <option v-for="person in reviewers" :key="person.id" :value="person.id">
          {{ person.display_name }}
        </option>
      </select>
      <span>{{ item.reviewer_name }}</span>
    </div>
    <p v-if="message" class="ok">{{ message }}</p>
  </AdminLayout>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import { api } from '../../api/http'
import AdminLayout from '../../components/AdminLayout.vue'
import { LOCALE_LABELS } from '../../constants'

const defaults = ref([])
const reviewers = ref([])
const message = ref('')

async function load() {
  reviewers.value = await api('/api/reviewers')
  defaults.value = await api('/api/settings/reviewer-defaults')
}

async function save(item) {
  await api(`/api/settings/reviewer-defaults/${item.locale}`, {
    method: 'PUT',
    body: JSON.stringify({ reviewer_id: Number(item.reviewer_id) })
  })
  message.value = `${LOCALE_LABELS[item.locale]} 默认审批人已更新`
  await load()
}

onMounted(load)
</script>

<style scoped>
.hint {
  color: #718096;
}
.row {
  display: flex;
  gap: 1rem;
  align-items: center;
  background: #fff;
  padding: 1rem;
  border-radius: 10px;
  margin-top: 0.8rem;
}
.row select {
  flex: 1;
  min-width: 12rem;
}
.ok {
  color: #2f855a;
  margin-top: 1rem;
}
</style>
