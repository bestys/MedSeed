<template>
  <button
    type="button"
    class="back-link"
    :class="{ 'is-light': tone === 'light' }"
    @click="goBack"
  >
    ← 返回上一页
  </button>
</template>

<script setup>
import { useRouter } from 'vue-router'

const props = defineProps({
  fallback: { type: String, default: '/' },
  tone: { type: String, default: 'default' }
})

const router = useRouter()

function goBack() {
  if (window.history.state?.back != null) {
    router.back()
    return
  }
  router.push(props.fallback)
}
</script>
