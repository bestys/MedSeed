<template>
  <AdminLayout>
    <h1>未满足需求</h1>
    <p class="hint">来自搜索无结果记录。可一键生成待创作主题，进入主题管理后「开始创作」。</p>
    <table>
      <thead>
        <tr>
          <th>搜索词</th>
          <th>次数</th>
          <th>最近搜索</th>
          <th></th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="item in unmet" :key="item.query">
          <td>{{ item.query }}</td>
          <td>{{ item.count }}</td>
          <td>{{ item.last_searched_at?.replace('T', ' ').slice(0, 16) }}</td>
          <td>
            <button v-if="item.theme_id" class="primary" @click="openTheme(item)">查看主题</button>
            <button v-else class="primary" @click="toTheme(item)">生成主题</button>
          </td>
        </tr>
      </tbody>
    </table>
  </AdminLayout>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { api } from '../../api/http'
import AdminLayout from '../../components/AdminLayout.vue'

const unmet = ref([])
const router = useRouter()

onMounted(async () => {
  unmet.value = await api('/api/search/unmet')
})

async function toTheme(item) {
  const theme = await api('/api/themes/from-unmet', {
    method: 'POST',
    body: JSON.stringify({ query: item.query, priority: 'high' })
  })
  router.push({ name: 'themes', query: { highlight: String(theme.id) } })
}

function openTheme(item) {
  router.push({ name: 'themes', query: { highlight: String(item.theme_id) } })
}
</script>

<style scoped>
.hint {
  color: #718096;
  margin-bottom: 1rem;
}
table {
  width: 100%;
  background: #fff;
  border-collapse: collapse;
}
th, td {
  padding: 0.7rem;
  border-bottom: 1px solid #edf2f7;
  text-align: left;
}
</style>
