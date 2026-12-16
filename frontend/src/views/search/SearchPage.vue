<template>
  <div class="search-page">
    <header class="header">
      <div class="logo" @click="goToHome">搜索平台</div>
      <div class="search-container">
        <input 
          type="text" 
          class="search-input" 
          placeholder="请输入搜索关键词..." 
          v-model="searchQuery"
          @keyup.enter="handleSearch"
        />
        <button class="search-btn" @click="handleSearch">搜索</button>
      </div>
      <div class="user-actions">
        <button class="login-btn">登录</button>
      </div>
    </header>

    <main class="main-content">
      <div class="search-suggestions">
        <div class="history-section" v-if="searchHistory.length > 0">
          <h3 class="section-title">搜索历史</h3>
          <div class="history-list">
            <div 
              class="history-item" 
              v-for="(item, index) in searchHistory" 
              :key="index"
              @click="quickSearch(item)"
            >
              {{ item }}
            </div>
            <button class="clear-history" @click="clearHistory">清除历史</button>
          </div>
        </div>

        <div class="hot-section">
          <h3 class="section-title">热门搜索</h3>
          <div class="hot-tags">
            <div 
              class="hot-tag" 
              v-for="(tag, index) in hotTags" 
              :key="index"
              @click="quickSearch(tag)"
            >
              {{ tag }}
            </div>
          </div>
        </div>
      </div>

      <div class="real-time-suggestions" v-if="searchQuery && suggestions.length > 0">
        <h3 class="section-title">搜索建议</h3>
        <div class="suggestions-list">
          <div 
            class="suggestion-item" 
            v-for="(suggestion, index) in suggestions" 
            :key="index"
            @click="quickSearch(suggestion)"
          >
            {{ suggestion }}
          </div>
        </div>
      </div>
    </main>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, watch } from 'vue';
import { useRouter } from 'vue-router';

const router = useRouter();
const searchQuery = ref('');
const searchHistory = ref([]);
const suggestions = ref([]);

const hotTags = [
  '人工智能', '大数据', '云计算', '区块链', '物联网',
  '机器学习', '深度学习', '自然语言处理', '计算机视觉', '数据挖掘'
];

// 模拟搜索建议
const mockSuggestions = [
  '人工智能应用', '人工智能发展', '人工智能技术', '人工智能研究',
  '大数据分析', '大数据技术', '大数据应用', '大数据平台',
  '云计算服务', '云计算架构', '云计算安全', '云计算平台',
  '区块链技术', '区块链应用', '区块链安全', '区块链发展',
  '物联网技术', '物联网应用', '物联网安全', '物联网平台'
];

// 根据输入生成搜索建议
watch(searchQuery, (newValue) => {
  if (newValue.trim()) {
    suggestions.value = mockSuggestions.filter(item => 
      item.includes(newValue.trim())
    ).slice(0, 5);
  } else {
    suggestions.value = [];
  }
});

// 从本地存储加载搜索历史
onMounted(() => {
  const history = localStorage.getItem('searchHistory');
  if (history) {
    searchHistory.value = JSON.parse(history);
  }
});

// 保存搜索历史到本地存储
const saveSearchHistory = (query) => {
  if (!query.trim()) return;
  
  // 移除重复项
  const index = searchHistory.value.indexOf(query);
  if (index !== -1) {
    searchHistory.value.splice(index, 1);
  }
  
  // 添加到历史记录开头
  searchHistory.value.unshift(query);
  
  // 限制历史记录数量
  if (searchHistory.value.length > 10) {
    searchHistory.value = searchHistory.value.slice(0, 10);
  }
  
  // 保存到本地存储
  localStorage.setItem('searchHistory', JSON.stringify(searchHistory.value));
};

// 清除搜索历史
const clearHistory = () => {
  searchHistory.value = [];
  localStorage.removeItem('searchHistory');
};

// 处理搜索
const handleSearch = () => {
  if (searchQuery.value.trim()) {
    saveSearchHistory(searchQuery.value);
    router.push({
      name: 'searchResults',
      query: { q: searchQuery.value }
    });
  }
};

// 快速搜索
const quickSearch = (query) => {
  searchQuery.value = query;
  handleSearch();
};

// 返回首页
const goToHome = () => {
  router.push({ name: 'home' });
};
</script>

<style scoped>
.search-page {
  font-family: 'Arial', sans-serif;
  min-height: 100vh;
  background-color: #f8f9fa;
}

.header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 1rem 2rem;
  background-color: #fff;
  box-shadow: 0 2px 4px rgba(0,0,0,0.1);
}

.logo {
  font-size: 1.5rem;
  font-weight: bold;
  color: #4285f4;
  cursor: pointer;
}

.search-container {
  display: flex;
  width: 50%;
  max-width: 600px;
}

.search-input {
  flex: 1;
  padding: 0.8rem 1rem;
  font-size: 1rem;
  border: 2px solid #ddd;
  border-radius: 4px 0 0 4px;
  outline: none;
}

.search-input:focus {
  border-color: #4285f4;
}

.search-btn {
  padding: 0.8rem 1.5rem;
  background-color: #4285f4;
  color: white;
  border: none;
  border-radius: 0 4px 4px 0;
  cursor: pointer;
  font-weight: 500;
}

.user-actions {
  display: flex;
  gap: 1rem;
}

.login-btn {
  padding: 0.5rem 1rem;
  background-color: transparent;
  color: #4285f4;
  border: 1px solid #4285f4;
  border-radius: 4px;
  cursor: pointer;
  font-weight: 500;
}

.main-content {
  max-width: 800px;
  margin: 2rem auto;
  padding: 0 1rem;
}

.section-title {
  font-size: 1.2rem;
  margin-bottom: 1rem;
  color: #333;
}

.search-suggestions, .real-time-suggestions {
  background-color: #fff;
  border-radius: 8px;
  padding: 1.5rem;
  margin-bottom: 1.5rem;
  box-shadow: 0 2px 4px rgba(0,0,0,0.05);
}

.history-list {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem;
  margin-bottom: 1rem;
}

.history-item {
  padding: 0.5rem 1rem;
  background-color: #f1f3f4;
  border-radius: 16px;
  font-size: 0.9rem;
  cursor: pointer;
}

.history-item:hover {
  background-color: #e8eaed;
}

.clear-history {
  padding: 0.5rem 1rem;
  background-color: transparent;
  color: #5f6368;
  border: none;
  cursor: pointer;
  font-size: 0.9rem;
}

.hot-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 0.75rem;
}

.hot-tag {
  padding: 0.5rem 1rem;
  background-color: #e8f0fe;
  color: #4285f4;
  border-radius: 16px;
  font-size: 0.9rem;
  cursor: pointer;
}

.hot-tag:hover {
  background-color: #d2e3fc;
}

.suggestions-list {
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
}

.suggestion-item {
  padding: 0.75rem 1rem;
  background-color: #f8f9fa;
  border-radius: 4px;
  cursor: pointer;
}

.suggestion-item:hover {
  background-color: #f1f3f4;
}

@media (max-width: 768px) {
  .header {
    flex-direction: column;
    gap: 1rem;
    padding: 1rem;
  }
  
  .search-container {
    width: 100%;
  }
  
  .user-actions {
    width: 100%;
    justify-content: flex-end;
  }
}
</style>
