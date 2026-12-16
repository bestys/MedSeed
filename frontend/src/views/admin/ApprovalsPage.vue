<template>
  <AdminLayout>
    <h1>审批中心</h1>
    <p class="hint">
      在 AI 原稿中圈选错误后点「加入错误」，正文会按类型标色。通过后可在「翻译错误」页查看全部记录。
      <router-link to="/admin/translation-errors">查看错误列表</router-link>
    </p>
    <p class="legend">
      <span class="mark mistranslation">错译</span>
      <span class="mark omission">漏译</span>
      <span class="mark term">术语</span>
      <span class="mark grammar">语法</span>
      <span class="mark other">其他</span>
    </p>
    <div v-for="article in inbox" :key="article.id" class="card">
      <h3>{{ article.title }}</h3>
      <p>{{ article.author_name }} · {{ CATEGORY_LABELS[article.category] }}</p>
      <div v-for="tr in pendingOf(article)" :key="tr.locale" class="tr">
        <div class="head">
          <strong>{{ LOCALE_LABELS[tr.locale] }}</strong>
          <span class="warn">仅供参考</span>
        </div>
        <label>AI 原稿（只读，圈选后点「加入错误」）</label>
        <div class="ai-text" @mouseup="rememberSelection(article, tr)">
          <span
            v-for="(part, partIndex) in bodySegments(article, tr)"
            :key="partIndex"
            :class="part.error ? ['mark', part.error.error_type, { active: isActive(article, tr, part.index) }] : null"
            @click.stop="part.error && selectError(article, tr, part.index)"
          >{{ part.text }}</span>
        </div>
        <div class="mark-row">
          <select v-model="drafts[keyOf(article, tr.locale)].error_type">
            <option v-for="(label, code) in TRANSLATION_ERROR_TYPE_LABELS" :key="code" :value="code">
              {{ label }}
            </option>
          </select>
          <input v-model="drafts[keyOf(article, tr.locale)].error_note" placeholder="错误说明（可选）" />
          <button @click="addManualError(article, tr)">加入错误</button>
        </div>
        <ul v-if="drafts[keyOf(article, tr.locale)].manual_errors.length" class="errors">
          <li
            v-for="(err, index) in drafts[keyOf(article, tr.locale)].manual_errors"
            :key="index"
            :class="{ active: isActive(article, tr, index) }"
            @click="selectError(article, tr, index)"
          >
            <span>
              <strong>{{ TRANSLATION_ERROR_TYPE_LABELS[err.error_type] }}</strong>
              「{{ err.original_span }}」
              <span v-if="err.note"> · {{ err.note }}</span>
            </span>
            <button class="danger" @click.stop="removeError(article, tr, index)">删除</button>
          </li>
        </ul>
        <label>修正标题</label>
        <input v-model="drafts[keyOf(article, tr.locale)].title" />
        <label>修正正文</label>
        <textarea v-model="drafts[keyOf(article, tr.locale)].body" rows="6" />
        <textarea v-model="drafts[keyOf(article, tr.locale)].comment" placeholder="审批意见" />
        <div class="actions">
          <button class="primary" @click="act(article, tr.locale, 'approve')">修正后通过</button>
          <button class="danger" @click="act(article, tr.locale, 'reject')">驳回</button>
          <router-link class="btn" :to="`/articles/${article.id}?locale=${tr.locale}`">预览</router-link>
        </div>
      </div>
    </div>
    <p v-if="!inbox.length">当前没有待审批译文。</p>
  </AdminLayout>
</template>

<script setup>
import { onMounted, reactive, ref } from 'vue'
import { api } from '../../api/http'
import AdminLayout from '../../components/AdminLayout.vue'
import { CATEGORY_LABELS, LOCALE_LABELS, TRANSLATION_ERROR_TYPE_LABELS } from '../../constants'
import { useAuthStore } from '../../stores/auth'
import { highlightSegments } from './errorHighlight'

const auth = useAuthStore()
const inbox = ref([])
const drafts = reactive({})
const selections = reactive({})

function keyOf(article, locale) {
  return `${article.id}-${locale}`
}

function ensureDraft(article, tr) {
  const key = keyOf(article, tr.locale)
  if (!drafts[key]) {
    drafts[key] = {
      title: tr.title,
      body: tr.body,
      ai_body: tr.ai_body || tr.body,
      comment: '',
      error_type: 'mistranslation',
      error_note: '',
      manual_errors: [],
      activeIndex: -1
    }
  }
  return drafts[key]
}

function pendingOf(article) {
  const items = (article.translations || []).filter((item) => item.status === 'pending_review')
  const filtered = auth.isAdmin
    ? items
    : auth.user?.locale_expertise
      ? items.filter((item) => item.locale === auth.user.locale_expertise)
      : items.filter((item) => item.reviewer_id === auth.user?.id)
  filtered.forEach((tr) => ensureDraft(article, tr))
  return filtered
}

function bodySegments(article, tr) {
  const draft = ensureDraft(article, tr)
  return highlightSegments(draft.ai_body || '', draft.manual_errors)
}

function isActive(article, tr, index) {
  return ensureDraft(article, tr).activeIndex === index
}

function selectError(article, tr, index) {
  ensureDraft(article, tr).activeIndex = index
}

function rememberSelection(article, tr) {
  const selected = window.getSelection()?.toString().trim()
  if (!selected) return
  const body = ensureDraft(article, tr).ai_body || ''
  const start = body.indexOf(selected)
  selections[keyOf(article, tr.locale)] = {
    original_span: selected,
    start_offset: start >= 0 ? start : 0,
    end_offset: start >= 0 ? start + selected.length : selected.length
  }
}

function addManualError(article, tr) {
  const key = keyOf(article, tr.locale)
  const draft = ensureDraft(article, tr)
  const picked = selections[key]
  if (!picked?.original_span) return
  draft.manual_errors.push({
    error_type: draft.error_type,
    original_span: picked.original_span,
    corrected_span: '',
    note: draft.error_note,
    start_offset: picked.start_offset,
    end_offset: picked.end_offset
  })
  draft.activeIndex = draft.manual_errors.length - 1
  draft.error_note = ''
}

function removeError(article, tr, index) {
  const draft = ensureDraft(article, tr)
  draft.manual_errors.splice(index, 1)
  if (draft.activeIndex === index) draft.activeIndex = -1
  else if (draft.activeIndex > index) draft.activeIndex -= 1
}

async function load() {
  inbox.value = await api('/api/approvals/inbox')
}

async function act(article, locale, action) {
  const draft = drafts[keyOf(article, locale)] || {}
  await api(`/api/articles/${article.id}/translations/${locale}/${action}`, {
    method: 'POST',
    body: JSON.stringify({
      comment: draft.comment || '',
      title: action === 'approve' ? draft.title : undefined,
      body: action === 'approve' ? draft.body : undefined,
      manual_errors: action === 'approve' ? draft.manual_errors || [] : []
    })
  })
  await load()
}

onMounted(load)
</script>

<style scoped>
.hint { color: #718096; margin: 0.5rem 0 1rem; }
.hint a { color: #2b6cb0; margin-left: 0.4rem; }
.card {
  background: #fff;
  padding: 1rem;
  border-radius: 12px;
  margin-bottom: 1rem;
  border: 1px solid #d7e3ee;
}
.tr {
  border-top: 1px solid #edf2f7;
  padding-top: 0.8rem;
  margin-top: 0.8rem;
  display: grid;
  gap: 0.5rem;
}
.head { display: flex; align-items: center; gap: 0.5rem; }
.warn { color: #c05621; }
.ai-text {
  white-space: pre-wrap;
  background: #f7fafc;
  border: 1px solid #e2e8f0;
  border-radius: 8px;
  padding: 0.7rem;
  min-height: 4rem;
  line-height: 1.7;
}
.mark {
  border-radius: 3px;
  padding: 0 0.1em;
  cursor: pointer;
}
.mark.mistranslation { background: #fed7d7; }
.mark.omission { background: #fefcbf; }
.mark.term { background: #bee3f8; }
.mark.grammar { background: #e9d8fd; }
.mark.other { background: #e2e8f0; }
.mark.active { outline: 2px solid #2b6cb0; }
.legend { display: flex; gap: 0.5rem; flex-wrap: wrap; color: #4a5568; font-size: 0.85rem; margin: -0.4rem 0 1rem; }
.mark-row, .actions { display: flex; gap: 0.5rem; flex-wrap: wrap; align-items: center; }
.errors { list-style: none; display: grid; gap: 0.3rem; }
.errors li {
  display: flex;
  justify-content: space-between;
  gap: 0.6rem;
  align-items: center;
  padding: 0.35rem 0.5rem;
  border-radius: 8px;
  cursor: pointer;
}
.errors li.active { background: #ebf8ff; }
label { color: #4a5568; font-size: 0.9rem; }
textarea, input { width: 100%; }
</style>
