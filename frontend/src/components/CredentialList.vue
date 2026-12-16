<template>
  <div class="credential-list">
    <div v-if="showUpload" class="upload-box">
      <select v-model="uploadForm.credential_type">
        <option v-for="(label, code) in CREDENTIAL_TYPE_LABELS" :key="code" :value="code">
          {{ label }}
        </option>
      </select>
      <input v-model="uploadForm.note" placeholder="备注（可选）" />
      <input type="file" multiple accept=".pdf,.jpg,.jpeg,.png,.webp,application/pdf,image/*" @change="onPick" />
      <button class="primary" :disabled="uploading || !picked.length" @click="upload">
        {{ uploading ? '上传中...' : '补充上传' }}
      </button>
    </div>
    <table>
      <thead>
        <tr>
          <th v-if="!userId">账号</th>
          <th>类型</th>
          <th>文件</th>
          <th>状态</th>
          <th>备注</th>
          <th></th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="item in items" :key="item.id">
          <td v-if="!userId">{{ item.display_name }}（{{ item.username }}）</td>
          <td>
            <select :value="item.credential_type" @change="patch(item, { credential_type: $event.target.value })">
              <option v-for="(label, code) in CREDENTIAL_TYPE_LABELS" :key="code" :value="code">
                {{ label }}
              </option>
            </select>
          </td>
          <td>
            <button class="link" @click="preview(item)">{{ item.original_filename }}</button>
            <span class="meta">{{ formatSize(item.file_size) }}</span>
          </td>
          <td>
            <span class="status" :class="item.review_status">{{ CREDENTIAL_STATUS_LABELS[item.review_status] }}</span>
            <p v-if="item.review_comment" class="comment">{{ item.review_comment }}</p>
          </td>
          <td>{{ item.note || '-' }}</td>
          <td class="actions">
            <button @click="preview(item)">查看</button>
            <button class="primary" @click="review(item, 'verified')">核验通过</button>
            <button class="danger" @click="review(item, 'rejected')">驳回</button>
            <button @click="remove(item)">删除</button>
          </td>
        </tr>
      </tbody>
    </table>
    <p v-if="!items.length" class="empty">暂无资质文件。</p>
    <p v-if="error" class="error">{{ error }}</p>
    <p v-if="message" class="ok">{{ message }}</p>

    <div v-if="previewItem" class="modal" @click.self="closePreview">
      <div class="preview-box">
        <header>
          <strong>{{ previewItem.original_filename }}</strong>
          <button @click="closePreview">关闭</button>
        </header>
        <img v-if="previewUrl && isImage(previewItem)" :src="previewUrl" alt="资质预览" />
        <iframe v-else-if="previewUrl && isPdf(previewItem)" :src="previewUrl" title="资质预览" />
        <p v-else>无法预览，请下载查看。</p>
        <a v-if="previewUrl" class="primary download" :href="previewUrl" :download="previewItem.original_filename">
          下载文件
        </a>
      </div>
    </div>
  </div>
</template>

<script setup>
import { onMounted, reactive, ref, watch } from 'vue'
import { api, fetchAuthorizedBlob } from '../api/http'
import { CREDENTIAL_STATUS_LABELS, CREDENTIAL_TYPE_LABELS } from '../constants'

const props = defineProps({
  userId: { type: Number, default: null },
  query: { type: String, default: '' },
  reviewStatus: { type: String, default: '' },
  credentialType: { type: String, default: '' },
  showUpload: { type: Boolean, default: false }
})

const emit = defineEmits(['changed'])

const items = ref([])
const error = ref('')
const message = ref('')
const uploading = ref(false)
const picked = ref([])
const previewItem = ref(null)
const previewUrl = ref('')
const uploadForm = reactive({
  credential_type: 'pharmacist_license',
  note: ''
})

function formatSize(bytes) {
  if (!bytes) return '0 B'
  if (bytes < 1024) return `${bytes} B`
  return `${(bytes / 1024).toFixed(1)} KB`
}

function isImage(item) {
  return (item.mime_type || '').startsWith('image/')
}

function isPdf(item) {
  return item.mime_type === 'application/pdf' || item.original_filename.toLowerCase().endsWith('.pdf')
}

function onPick(event) {
  picked.value = [...(event.target.files || [])]
}

async function load() {
  const params = new URLSearchParams()
  if (props.userId) params.set('user_id', String(props.userId))
  if (props.query) params.set('q', props.query)
  if (props.reviewStatus) params.set('review_status', props.reviewStatus)
  if (props.credentialType) params.set('credential_type', props.credentialType)
  items.value = await api(`/api/admin/credentials?${params.toString()}`)
}

async function patch(item, payload) {
  error.value = ''
  await api(`/api/admin/credentials/${item.id}`, {
    method: 'PATCH',
    body: JSON.stringify(payload)
  })
  await load()
  emit('changed')
}

async function review(item, review_status) {
  const review_comment =
    review_status === 'rejected' ? prompt('驳回原因（可选）', item.review_comment || '') : item.review_comment
  if (review_status === 'rejected' && review_comment === null) return
  await patch(item, { review_status, review_comment: review_comment || '' })
  message.value = review_status === 'verified' ? '已核验通过' : '已驳回该资质'
}

async function remove(item) {
  if (!confirm(`删除资质「${item.original_filename}」？`)) return
  error.value = ''
  await api(`/api/admin/credentials/${item.id}`, { method: 'DELETE' })
  await load()
  emit('changed')
}

async function upload() {
  if (!props.userId || !picked.value.length) return
  uploading.value = true
  error.value = ''
  try {
    const form = new FormData()
    form.append('credential_type', uploadForm.credential_type)
    form.append('note', uploadForm.note)
    picked.value.forEach((file) => form.append('files', file))
    await api(`/api/admin/users/${props.userId}/credentials`, { method: 'POST', body: form })
    picked.value = []
    uploadForm.note = ''
    message.value = '已补充上传'
    await load()
    emit('changed')
  } catch (err) {
    error.value = err.message
  } finally {
    uploading.value = false
  }
}

async function preview(item) {
  closePreview()
  previewItem.value = item
  previewUrl.value = await fetchAuthorizedBlob(`/api/admin/credentials/${item.id}/file`)
}

function closePreview() {
  if (previewUrl.value) URL.revokeObjectURL(previewUrl.value)
  previewUrl.value = ''
  previewItem.value = null
}

watch(() => [props.userId, props.query, props.reviewStatus, props.credentialType], load)
onMounted(load)
</script>

<style scoped>
.upload-box {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem;
  margin-bottom: 0.8rem;
}
.actions {
  display: flex;
  flex-wrap: wrap;
  gap: 0.35rem;
}
.link {
  border: none;
  background: none;
  color: #1a5fb4;
  padding: 0;
  cursor: pointer;
}
.meta {
  display: block;
  color: #718096;
  font-size: 0.78rem;
}
.status {
  font-size: 0.82rem;
}
.status.pending { color: #b7791f; }
.status.verified { color: #2f855a; }
.status.rejected { color: #c53030; }
.comment {
  margin: 0.2rem 0 0;
  color: #718096;
  font-size: 0.78rem;
}
.empty,
.error,
.ok {
  margin-top: 0.7rem;
}
.empty { color: #718096; }
.error { color: #c53030; }
.ok { color: #2f855a; }
.modal {
  position: fixed;
  inset: 0;
  background: rgba(36, 86, 140, 0.22);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 20;
}
.preview-box {
  width: min(860px, 92vw);
  max-height: 90vh;
  overflow: auto;
  background: #fff;
  border-radius: 12px;
  padding: 1rem;
  display: flex;
  flex-direction: column;
  gap: 0.8rem;
}
.preview-box header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.preview-box img,
.preview-box iframe {
  width: 100%;
  min-height: 420px;
  border: 1px solid #edf2f7;
  border-radius: 8px;
}
.download {
  align-self: flex-start;
  text-decoration: none;
}
</style>
