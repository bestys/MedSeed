<template>
  <div class="home-page">
    <!-- 顶部搜索区域 -->
    <section class="search-section">
      <div class="container">
        <h1 class="title">四川民族地区药学科普</h1>
        <p class="subtitle">面向甘孜、阿坝、凉山等民族地区，提供汉语、藏语、彝语、羌语对照的用药科普</p>
        <div class="home-auth">
          <router-link v-if="!auth.isLoggedIn" to="/login">登录</router-link>
          <router-link v-else to="/profile">{{ auth.user.display_name }}</router-link>
        </div>
        <div class="search-container">
          <input 
            type="text" 
            class="search-input" 
            placeholder="搜索药品、疾病或健康问题"
            v-model="searchQuery"
            @keyup.enter="performSearch"
            @focus="showSearchSuggestions = true"
          />
          <button class="search-button" @click="performSearch">
            <span class="search-icon">🔍</span>
          </button>
        </div>
        
        <!-- 搜索建议面板 -->
        <div class="search-suggestions" v-if="showSearchSuggestions">
          <!-- 当前搜索状态 -->
          <div class="search-status" v-if="searchQuery">
            <div class="status-label">当前搜索：</div>
            <div class="status-content">{{ searchQuery }}</div>
          </div>
          
          <!-- 搜索历史区域 -->
          <div class="search-history">
            <div class="section-header">
              <h3>搜索历史</h3>
              <button class="clear-btn" @click="clearHistory">清除</button>
            </div>
            <ul class="history-list">
              <li v-if="!searchHistory.length" class="history-empty">暂无搜索历史</li>
              <li v-for="(item, index) in searchHistory" :key="index" @click="useHistoryItem(item)">
                <span class="history-icon">🕒</span>
                <span class="history-text">{{ item }}</span>
              </li>
            </ul>
          </div>
          
          <!-- 热门搜索区域 -->
          <div class="hot-searches">
            <h3>热门搜索</h3>
            <div class="hot-tags">
              <span v-if="!hotSearchTags.length" class="history-empty">暂无热门搜索</span>
              <a 
                v-for="(tag, index) in hotSearchTags" 
                :key="index" 
                class="hot-tag"
                @click="useHotTag(tag)"
              >
                #{{ tag }}#
              </a>
            </div>
          </div>
        </div>
      </div>
    </section>

    <!-- 快捷功能入口（九宫格布局） -->
    <section class="quick-access">
      <div class="container">
        <h2 class="section-title">快捷功能</h2>
        <div class="quick-grid">
          <div class="quick-item" @click="navigateTo('/articles?category=medication_guide')">
            <div class="quick-icon">💊</div>
            <div class="quick-text">用药指导</div>
          </div>
          <div class="quick-item" @click="navigateTo('/articles?category=disease_edu')">
            <div class="quick-icon">📖</div>
            <div class="quick-text">疾病科普</div>
          </div>
          <div class="quick-item" @click="navigateTo('/articles?category=side_effect')">
            <div class="quick-icon">⚠️</div>
            <div class="quick-text">副作用解析</div>
          </div>
          <div class="quick-item" @click="navigateTo('/articles?category=special_population')">
            <div class="quick-icon">👶</div>
            <div class="quick-text">特殊人群</div>
          </div>
        </div>
      </div>
    </section>

    <!-- 热门科普专题区 -->
    <section class="popular-topics">
      <div class="container">
        <h2 class="section-title">热门科普专题</h2>
        <div class="topics-grid">
          <div class="topic-card" v-for="topic in popularTopics" :key="topic.id" @click="openArticle(topic)">
            <div class="topic-content">
              <h3 class="topic-title">{{ topic.title }}</h3>
              <p class="topic-description">{{ topic.excerpt }}</p>
              <div class="topic-stats">{{ topic.view_count }} 次阅读</div>
              <span class="topic-link">查看详情 →</span>
            </div>
          </div>
        </div>
      </div>
    </section>

    <!-- 底部导航栏 -->
    <nav class="bottom-nav">
      <div class="nav-item" :class="{ active: true }">
        <div class="nav-icon">🏠</div>
        <div class="nav-text">首页</div>
      </div>
      <div class="nav-item" @click="navigateTo('/articles')">
        <div class="nav-icon">📚</div>
        <div class="nav-text">科普</div>
      </div>
      <div class="nav-item" @click="focusSearch">
        <div class="nav-icon">🔍</div>
        <div class="nav-text">查询</div>
      </div>
      <div class="nav-item" @click="goMine">
        <div class="nav-icon">👤</div>
        <div class="nav-text">我的</div>
      </div>
    </nav>
    
    <!-- 点击其他区域关闭搜索建议 -->
    <div 
      class="overlay" 
      v-if="showSearchSuggestions" 
      @click="showSearchSuggestions = false"
    ></div>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue';
import { useRouter } from 'vue-router';
import { api } from '../../api/http';
import { useAuthStore } from '../../stores/auth';

const router = useRouter();
const auth = useAuthStore();
const LOCAL_HISTORY_KEY = 'medseed_search_history';

const searchQuery = ref('');
const showSearchSuggestions = ref(false);
const popularTopics = ref([]);
const searchHistory = ref([]);
const hotSearchTags = ref([]);

const loadHistory = async () => {
  if (auth.isLoggedIn) {
    try {
      const rows = await api('/api/search/history');
      searchHistory.value = rows.map((item) => item.query);
    } catch {
      searchHistory.value = [];
    }
    return;
  }
  try {
    const saved = JSON.parse(localStorage.getItem(LOCAL_HISTORY_KEY) || '[]');
    searchHistory.value = Array.isArray(saved) ? saved.filter((item) => typeof item === 'string') : [];
  } catch {
    searchHistory.value = [];
  }
};

const loadHot = async () => {
  try {
    const rows = await api('/api/search/hot');
    hotSearchTags.value = rows.map((item) => item.query);
  } catch {
    hotSearchTags.value = [];
  }
};

const rememberLocalSearch = (query) => {
  const next = [query, ...searchHistory.value.filter((item) => item !== query)].slice(0, 10);
  searchHistory.value = next;
  localStorage.setItem(LOCAL_HISTORY_KEY, JSON.stringify(next));
};

const performSearch = () => {
  const query = searchQuery.value.trim();
  if (!query) return;
  searchQuery.value = query;
  if (!auth.isLoggedIn) rememberLocalSearch(query);
  router.push({
    name: 'search-results',
    query: { q: query }
  });
  showSearchSuggestions.value = false;
};

const useHistoryItem = (item) => {
  searchQuery.value = item;
  performSearch();
};

const useHotTag = (tag) => {
  searchQuery.value = tag;
  performSearch();
};

const clearHistory = async () => {
  if (auth.isLoggedIn) {
    try {
      await api('/api/search/history', { method: 'DELETE' });
    } catch {
      return;
    }
  } else {
    localStorage.removeItem(LOCAL_HISTORY_KEY);
  }
  searchHistory.value = [];
};

const navigateTo = (path) => {
  router.push(path);
};

const openArticle = (topic) => {
  router.push(`/articles/${topic.id}`);
};

const goMine = () => {
  router.push(auth.isLoggedIn ? '/profile' : '/login');
};

const focusSearch = () => {
  const input = document.querySelector('.search-input');
  if (input) {
    input.focus();
    showSearchSuggestions.value = true;
  }
};

onMounted(async () => {
  await loadHistory();
  await loadHot();
  try {
    popularTopics.value = (await api('/api/articles')).slice(0, 4);
  } catch {
    popularTopics.value = [];
  }
});
</script>

<style scoped>
.home-page {
  font-family: var(--font-sans);
  color: var(--text-color);
  padding-bottom: 70px; /* 为底部导航留出空间 */
}

/* 顶部搜索区域样式 */
.search-section {
  background: linear-gradient(135deg, #4285f4, #34a853);
  color: white;
  padding: 3rem 1rem;
  text-align: center;
  position: relative;
}

.container {
  max-width: 1200px;
  margin: 0 auto;
  padding: 0 1rem;
}

.title {
  font-size: 2.5rem;
  margin-bottom: 1rem;
  font-weight: bold;
}

.subtitle {
  font-size: 1.2rem;
  margin-bottom: 2rem;
  opacity: 0.9;
}

.home-auth {
  position: absolute;
  top: 1.2rem;
  right: 1.5rem;
}
.home-auth a {
  color: #fff;
  font-weight: 600;
}

.search-container {
  display: flex;
  max-width: 600px;
  margin: 0 auto;
  box-shadow: 0 4px 6px rgba(0, 0, 0, 0.1);
  border-radius: 50px;
  overflow: hidden;
  position: relative;
  z-index: 10;
}

.search-input {
  flex: 1;
  padding: 1rem 1.5rem;
  font-size: 1.1rem;
  border: none;
  outline: none;
}

.search-button {
  background: var(--primary-color);
  border: none;
  color: #fff;
  padding: 0 1.35rem;
  cursor: pointer;
  font-size: 1.15rem;
  min-height: 0;
  border-radius: 0;
  box-shadow: none;
}

.search-button:hover:not(:disabled) {
  background: var(--primary-strong);
  color: #fff;
  box-shadow: none;
  transform: none;
}

/* 搜索建议面板样式 */
.search-suggestions {
  position: absolute;
  top: calc(100% - 10px);
  left: 50%;
  transform: translateX(-50%);
  width: 600px;
  max-width: 90%;
  background-color: white;
  border-radius: 8px;
  box-shadow: 0 4px 15px rgba(0, 0, 0, 0.15);
  padding: 1.5rem;
  text-align: left;
  color: #333;
  z-index: 9;
}

.section-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 0.5rem;
}

.section-header h3 {
  margin: 0;
  font-size: 1rem;
  color: #666;
}

.clear-btn {
  background: none;
  border: none;
  color: #4285f4;
  font-size: 0.8rem;
  cursor: pointer;
}

/* 当前搜索状态样式 */
.search-status {
  padding: 0.75rem;
  background-color: #f8f9fa;
  border-radius: 6px;
  margin-bottom: 1rem;
}

.status-label {
  font-weight: 500;
  margin-bottom: 0.25rem;
  color: #666;
}

.status-content {
  font-weight: 600;
  font-size: 1.1rem;
  margin-bottom: 0.25rem;
}

.status-description {
  font-size: 0.85rem;
  color: #666;
}

/* 搜索历史样式 */
.search-history {
  margin-bottom: 1.5rem;
}

.history-list {
  list-style: none;
  padding: 0;
  margin: 0;
}

.history-list li {
  display: flex;
  align-items: center;
  padding: 0.5rem 0;
  cursor: pointer;
  transition: background-color 0.2s;
}

.history-list li:hover {
  background-color: #f8f9fa;
}

.history-empty {
  color: #999;
  cursor: default;
}

.history-empty:hover {
  background: transparent;
}

.history-icon {
  margin-right: 0.5rem;
  color: #999;
}

/* 热门搜索样式 */
.hot-searches {
  margin-bottom: 0.5rem;
}

.hot-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem;
  margin-top: 0.5rem;
}

.hot-tag {
  display: inline-block;
  padding: 0.4rem 0.8rem;
  background-color: #f0f7ff;
  color: #4285f4;
  border-radius: 20px;
  font-size: 0.85rem;
  cursor: pointer;
  transition: background-color 0.2s;
}

.hot-tag:hover {
  background-color: #e3f2fd;
}

/* 遮罩层 */
.overlay {
  position: fixed;
  top: 0;
  left: 0;
  width: 100%;
  height: 100%;
  background-color: transparent;
  z-index: 8;
}

/* 快捷功能入口样式 */
.quick-access {
  padding: 3rem 1rem;
}

.section-title {
  text-align: center;
  font-size: 1.8rem;
  margin-bottom: 2rem;
  color: #333;
}

.quick-grid {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: 1.5rem;
  max-width: 800px;
  margin: 0 auto;
}

.quick-item {
  width: 120px;
  height: 120px;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  background-color: #f8f9fa;
  border-radius: 12px;
  box-shadow: 0 2px 4px rgba(0, 0, 0, 0.05);
  cursor: pointer;
  transition: transform 0.2s, box-shadow 0.2s;
}

.quick-item:hover {
  transform: translateY(-5px);
  box-shadow: 0 4px 8px rgba(0, 0, 0, 0.1);
}

.quick-icon {
  font-size: 2.5rem;
  margin-bottom: 0.5rem;
}

.quick-text {
  font-size: 0.9rem;
  font-weight: 500;
}

/* 热门科普专题区样式 */
.popular-topics {
  padding: 3rem 1rem;
  background-color: #f8f9fa;
}

.topics-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(350px, 1fr));
  gap: 2rem;
  max-width: 1200px;
  margin: 0 auto;
}

.topic-card {
  background-color: white;
  border-radius: 12px;
  overflow: hidden;
  box-shadow: 0 4px 6px rgba(0, 0, 0, 0.1);
  transition: transform 0.3s;
  cursor: pointer;
}

.topic-card:hover {
  transform: translateY(-5px);
}

.topic-image {
  height: 180px;
  background-size: cover;
  background-position: center;
}

.topic-content {
  padding: 1.5rem;
}

.topic-title {
  font-size: 1.3rem;
  margin-bottom: 0.5rem;
  color: #333;
}

.topic-description {
  color: #666;
  margin-bottom: 1rem;
  line-height: 1.5;
}

.topic-stats {
  color: #4285f4;
  font-weight: 500;
  margin-bottom: 0.5rem;
}

.topic-link {
  color: #4285f4;
  text-decoration: none;
  font-weight: 500;
}

/* 底部导航栏样式 */
.bottom-nav {
  position: fixed;
  bottom: 0;
  left: 0;
  width: 100%;
  display: flex;
  justify-content: space-around;
  background-color: white;
  box-shadow: 0 -2px 10px rgba(0, 0, 0, 0.1);
  padding: 0.8rem 0;
  z-index: 1000;
}

.nav-item {
  display: flex;
  flex-direction: column;
  align-items: center;
  cursor: pointer;
  opacity: 0.7;
  transition: opacity 0.2s;
}

.nav-item.active {
  opacity: 1;
  color: #4285f4;
}

.nav-icon {
  font-size: 1.5rem;
  margin-bottom: 0.3rem;
}

.nav-text {
  font-size: 0.8rem;
  font-weight: 500;
}

/* 响应式设计 */
@media (max-width: 768px) {
  .title {
    font-size: 2rem;
  }
  
  .subtitle {
    font-size: 1rem;
  }
  
  .topics-grid {
    grid-template-columns: 1fr;
  }
  
  .quick-item {
    width: 100px;
    height: 100px;
  }
  
  .quick-icon {
    font-size: 2rem;
  }
  
  .search-suggestions {
    width: 90%;
  }
}
</style>
