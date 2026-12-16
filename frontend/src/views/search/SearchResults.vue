<template>
  <div class="search-results-page">
    <div class="container">
      <!-- 搜索结果概览 -->
      <BackLink fallback="/" />
      <div class="search-overview" v-if="hasResults">
        <h2>搜索结果概览</h2>
        <div class="overview-content">
          <div class="search-term">搜索词："{{ searchQuery }}"</div>
          <div class="result-stats">结果统计：找到{{ totalResults }}条结果</div>
        </div>
      </div>

      <!-- 搜索结果列表 -->
      <div class="search-results-list" v-if="hasResults">
        <h2>搜索结果列表</h2>
        
        <div class="result-item" v-for="result in searchResults" :key="result.article_id" @click="openArticle(result)">
          <h3 class="result-title">{{ result.title }}</h3>
          <div class="result-meta">
            <span class="result-type">{{ result.category }}</span>
            <span v-if="result.for_reference_only" class="ref-flag">仅供参考</span>
          </div>
          <p class="result-description">{{ result.description }}</p>
        </div>
      </div>

      <!-- 无结果页面 -->
      <div class="no-results" v-if="!hasResults">
        <div class="no-results-icon">🔍</div>
        <h2>搜索状态</h2>
        <div class="search-term">搜索词："{{ searchQuery }}"</div>
        <div class="feedback-info">
          <p>暂未找到相关内容</p>
        </div>

        <div class="user-incentive">
          <h3>需求收集</h3>
          <div class="incentive-message">
            <p>这次搜索已记入未满足需求</p>
            <p class="user-count">该问题已被搜索 {{ unmetCount }} 次</p>
          </div>
        </div>

        <div class="related-topics">
          <h3>相关主题推荐</h3>
          <div class="topic-list">
            <div class="topic-item" v-for="topic in relatedTopics" :key="topic.id || topic" @click="goTheme(topic)">
              {{ topic.title || topic }}
            </div>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, watch } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import { api } from '../../api/http';
import BackLink from '../../components/BackLink.vue';

const route = useRoute();
const router = useRouter();
const searchQuery = ref('');
const hasResults = ref(true);
const searchResults = ref([]);
const relatedTopics = ref([]);
const unmetCount = ref(1);
const locale = ref(route.query.locale || 'zh');

const totalResults = computed(() => searchResults.value.length);

async function load() {
  searchQuery.value = route.query.q || '';
  if (!searchQuery.value) {
    hasResults.value = false;
    return;
  }
  const data = await api(`/api/search?q=${encodeURIComponent(searchQuery.value)}&locale=${locale.value}`);
  hasResults.value = data.has_results;
  searchResults.value = data.results;
  relatedTopics.value = data.related_themes || [];
  unmetCount.value = data.unmet_count || 0;
}

function openArticle(result) {
  router.push(`/articles/${result.article_id}?locale=${locale.value}`);
}

function goTheme(topic) {
  const query = topic.title || topic.origin_query || '';
  if (!query) return;
  router.push({ name: 'search-results', query: { q: query } });
}

onMounted(load);
watch(() => route.query.q, load);
</script>

<style scoped>
.back-home {
  display: inline-block;
  margin-bottom: 1rem;
  color: #2b6cb0;
}
.search-results-page {
  padding: 2rem 0;
  min-height: calc(100vh - 70px);
  background-color: #f8f9fa;
}

.container {
  max-width: 1000px;
  margin: 0 auto;
  padding: 0 1rem;
}

/* 搜索结果概览样式 */
.search-overview {
  background-color: white;
  border-radius: 8px;
  padding: 1.5rem;
  margin-bottom: 1.5rem;
  box-shadow: 0 2px 4px rgba(0, 0, 0, 0.05);
}

.search-overview h2 {
  font-size: 1.5rem;
  margin-bottom: 1rem;
  color: #333;
}

.overview-content {
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
}

.search-term {
  font-size: 1.1rem;
  font-weight: 500;
  color: #4285f4;
}

.result-stats {
  color: #666;
}

/* 搜索结果列表样式 */
.search-results-list {
  background-color: white;
  border-radius: 8px;
  padding: 1.5rem;
  box-shadow: 0 2px 4px rgba(0, 0, 0, 0.05);
}

.search-results-list h2 {
  font-size: 1.5rem;
  margin-bottom: 1.5rem;
  color: #333;
}

.result-item {
  cursor: pointer;
  padding: 1.5rem;
  border-bottom: 1px solid #eee;
}
.ref-flag {
  color: #c05621;
  background: #feebc8;
  padding: 0.1rem 0.4rem;
  border-radius: 999px;
  font-size: 0.8rem;
}

.result-item:last-child {
  border-bottom: none;
}

.result-title {
  font-size: 1.3rem;
  margin-bottom: 0.5rem;
  color: #1a73e8;
  cursor: pointer;
}

.result-title:hover {
  text-decoration: underline;
}

.result-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 1rem;
  margin-bottom: 0.75rem;
  color: #666;
  font-size: 0.9rem;
}

.result-description {
  margin-bottom: 0.75rem;
  line-height: 1.5;
  color: #333;
}

.result-stats {
  display: flex;
  gap: 1rem;
  color: #666;
  font-size: 0.9rem;
}

/* 无结果页面样式 */
.no-results {
  background-color: white;
  border-radius: 8px;
  padding: 2rem;
  text-align: center;
  box-shadow: 0 2px 4px rgba(0, 0, 0, 0.05);
}

.no-results-icon {
  font-size: 4rem;
  margin-bottom: 1rem;
  color: #4285f4;
}

.no-results h2 {
  font-size: 1.8rem;
  margin-bottom: 1rem;
  color: #333;
}

.feedback-info {
  margin: 1.5rem 0;
  font-size: 1.1rem;
  color: #666;
}

.user-incentive {
  margin: 2rem 0;
}

.user-incentive h3 {
  font-size: 1.3rem;
  margin-bottom: 1rem;
  color: #333;
}

.incentive-message {
  background-color: #f0f7ff;
  padding: 1.5rem;
  border-radius: 8px;
  margin-bottom: 1.5rem;
}

.user-count {
  font-weight: 600;
  color: #4285f4;
  margin: 0.5rem 0;
}

.expectation {
  color: #34a853;
}

.alternative-solutions {
  margin: 2rem 0;
}

.alternative-solutions h3 {
  font-size: 1.3rem;
  margin-bottom: 1rem;
  color: #333;
}

.action-buttons {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: 1rem;
  margin: 1.5rem 0;
}

.action-btn {
  padding: 0.8rem 1.5rem;
  border-radius: 50px;
  font-weight: 500;
  cursor: pointer;
  transition: all 0.2s;
  border: none;
  font-size: 1rem;
}

.contact-btn {
  background-color: #4285f4;
  color: white;
}

.contact-btn:hover {
  background-color: #3367d6;
}

.subscribe-btn {
  background-color: #34a853;
  color: white;
  display: flex;
  align-items: center;
  gap: 0.5rem;
}

.subscribe-btn:hover {
  background-color: #2e8b57;
}

.subscribe-icon {
  font-size: 1.2rem;
}

.related-topics {
  margin: 2rem 0;
}

.related-topics h3 {
  font-size: 1.3rem;
  margin-bottom: 1rem;
  color: #333;
}

.topic-list {
  display: flex;
  flex-direction: column;
  gap: 0.75rem;
  max-width: 500px;
  margin: 0 auto;
}

.topic-item {
  padding: 1rem;
  background-color: #f8f9fa;
  border-radius: 8px;
  cursor: pointer;
  transition: background-color 0.2s;
}

.topic-item:hover {
  background-color: #e9ecef;
}

@media (max-width: 768px) {
  .action-buttons {
    flex-direction: column;
    gap: 0.75rem;
  }
  
  .action-btn {
    width: 100%;
  }
}
</style>
