<template>
  <div class="results-page">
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
      <div class="results-header">
        <div class="results-stats">
          找到约 {{ totalResults }} 条结果 ({{ searchTime }} 秒)
        </div>
        <div class="results-filters">
          <div class="filter-group">
            <span class="filter-label">排序方式:</span>
            <select v-model="sortBy" class="filter-select">
              <option value="relevance">相关性</option>
              <option value="date">时间</option>
              <option value="popularity">热度</option>
            </select>
          </div>
          <div class="filter-group">
            <span class="filter-label">时间范围:</span>
            <select v-model="timeRange" class="filter-select">
              <option value="all">全部</option>
              <option value="day">24小时内</option>
              <option value="week">一周内</option>
              <option value="month">一个月内</option>
              <option value="year">一年内</option>
            </select>
          </div>
        </div>
      </div>

      <div class="results-list">
        <div 
          class="result-item" 
          v-for="(result, index) in searchResults" 
          :key="index"
        >
          <h3 class="result-title">
            <a :href="result.url" class="result-link">{{ result.title }}</a>
          </h3>
          <div class="result-url">{{ result.url }}</div>
          <div class="result-snippet">{{ result.snippet }}</div>
          <div class="result-meta">
            <span class="result-date">{{ result.date }}</span>
            <span class="result-source">{{ result.source }}</span>
          </div>
        </div>
      </div>

      <div class="pagination">
        <button 
          class="pagination-btn" 
          :disabled="currentPage === 1"
          @click="changePage(currentPage - 1)"
        >
          上一页
        </button>
        <div class="pagination-pages">
          <button 
            v-for="page in displayedPages" 
            :key="page"
            class="page-btn"
            :class="{ active: page === currentPage }"
            @click="changePage(page)"
          >
            {{ page }}
          </button>
        </div>
        <button 
          class="pagination-btn"
          :disabled="currentPage === totalPages"
          @click="changePage(currentPage + 1)"
        >
          下一页
        </button>
      </div>

      <div class="related-searches">
        <h3 class="section-title">相关搜索</h3>
        <div class="related-list">
          <a 
            v-for="(related, index) in relatedSearches" 
            :key="index"
            class="related-item"
            @click.prevent="quickSearch(related)"
          >
            {{ related }}
          </a>
        </div>
      </div>
    </main>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue';
import { useRouter, useRoute } from 'vue-router';

const router = useRouter();
const route = useRoute();

// 搜索相关状态
const searchQuery = ref('');
const sortBy = ref('relevance');
const timeRange = ref('all');
const currentPage = ref(1);
const totalPages = ref(10);
const totalResults = ref(1250);
const searchTime = ref(0.32);

// 模拟搜索结果数据
const mockResults = [
  {
    title: '人工智能技术在医疗领域的应用研究',
    url: 'https://example.com/ai-medical-research',
    snippet: '本文探讨了人工智能技术在医疗领域的应用，包括疾病诊断、医学影像分析、药物研发等方面的最新进展和未来发展趋势。',
    date: '2023-09-15',
    source: '科技期刊'
  },
  {
    title: '大数据分析技术与商业智能',
    url: 'https://example.com/big-data-business',
    snippet: '大数据分析技术如何帮助企业提升决策效率，优化业务流程，挖掘潜在商业价值，实现精准营销和个性化服务。',
    date: '2023-08-22',
    source: '商业评论'
  },
  {
    title: '云计算架构设计与实践指南',
    url: 'https://example.com/cloud-computing-guide',
    snippet: '详细介绍云计算架构的设计原则、关键技术和最佳实践，帮助企业构建高可用、高性能、可扩展的云计算平台。',
    date: '2023-07-10',
    source: '技术博客'
  },
  {
    title: '区块链技术在金融领域的创新应用',
    url: 'https://example.com/blockchain-finance',
    snippet: '探讨区块链技术如何改变传统金融服务模式，包括支付结算、资产交易、供应链金融等方面的创新应用案例。',
    date: '2023-09-05',
    source: '金融科技'
  },
  {
    title: '物联网与智能家居发展趋势分析',
    url: 'https://example.com/iot-smart-home',
    snippet: '分析物联网技术在智能家居领域的应用现状和未来发展趋势，包括智能设备互联、家庭安全、能源管理等方面。',
    date: '2023-08-30',
    source: '科技报告'
  },
  {
    title: '机器学习算法在推荐系统中的应用',
    url: 'https://example.com/ml-recommendation',
    snippet: '详细介绍各种机器学习算法在个性化推荐系统中的应用，包括协同过滤、内容推荐、深度学习等技术的实现方法。',
    date: '2023-09-12',
    source: '技术论坛'
  },
  {
    title: '自然语言处理技术的最新进展',
    url: 'https://example.com/nlp-advances',
    snippet: '介绍自然语言处理领域的最新研究成果和技术突破，包括语言模型、机器翻译、情感分析等方面的进展。',
    date: '2023-09-08',
    source: '研究报告'
  },
  {
    title: '计算机视觉在自动驾驶中的关键技术',
    url: 'https://example.com/cv-autonomous-driving',
    snippet: '探讨计算机视觉技术在自动驾驶领域的应用，包括环境感知、目标检测、路径规划等关键技术的实现方法。',
    date: '2023-08-15',
    source: '汽车科技'
  }
];

// 相关搜索建议
const relatedSearches = [
  '人工智能最新技术',
  '人工智能应用场景',
  '人工智能发展趋势',
  '人工智能与机器学习区别',
  '人工智能编程语言',
  '人工智能入门教程'
];

// 计算显示的搜索结果
const searchResults = computed(() => {
  return mockResults;
});

// 计算分页显示
const displayedPages = computed(() => {
  const pages = [];
  const maxVisiblePages = 5;
  
  let startPage = Math.max(1, currentPage.value - Math.floor(maxVisiblePages / 2));
  let endPage = Math.min(totalPages.value, startPage + maxVisiblePages - 1);
  
  if (endPage - startPage + 1 < maxVisiblePages) {
    startPage = Math.max(1, endPage - maxVisiblePages + 1);
  }
  
  for (let i = startPage; i <= endPage; i++) {
    pages.push(i);
  }
  
  return pages;
});

// 初始化
onMounted(() => {
  if (route.query.q) {
    searchQuery.value = route.query.q;
    // 这里可以调用实际的搜索API
  } else {
    router.push({ name: 'search' });
  }
});

// 处理搜索
const handleSearch = () => {
  if (searchQuery.value.trim()) {
    router.push({
      name: 'searchResults',
      query: { q: searchQuery.value }
    });
    // 这里可以调用实际的搜索API
  }
};

// 快速搜索
const quickSearch = (query) => {
  searchQuery.value = query;
  handleSearch();
};

// 切换页面
const changePage = (page) => {
  currentPage.value = page;
  // 这里可以调用实际的搜索API，获取对应页的数据
};

// 返回首页
const goToHome = () => {
  router.push({ name: 'home' });
};
</script>

<style scoped>
.results-page {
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

.results-header {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 1.5rem;
}

.results-stats {
  color: #5f6368;
  font-size: 0.9rem;
}

.results-filters {
  display: flex;
  gap: 1rem;
}

.filter-group {
  display: flex;
  align-items: center;
  gap: 0.5rem;
}

.filter-label {
  font-size: 0.9rem;
  color: #5f6368;
}

.filter-select {
  padding: 0.5rem;
  border: 1px solid #ddd;
  border-radius: 4px;
  background-color: #fff;
  font-size: 0.9rem;
  color: #333;
}

.results-list {
  margin-bottom: 2rem;
}

.result-item {
  padding: 1.5rem 0;
  border-bottom: 1px solid #eee;
}

.result-title {
  margin: 0 0 0.5rem;
  font-size: 1.2rem;
}

.result-link {
  color: #1a0dab;
  text-decoration: none;
}

.result-link:hover {
  text-decoration: underline;
}

.result-url {
  color: #006621;
  font-size: 0.9rem;
  margin-bottom: 0.5rem;
}

.result-snippet {
  color: #545454;
  line-height: 1.5;
  margin-bottom: 0.5rem;
}

.result-meta {
  display: flex;
  gap: 1rem;
  font-size: 0.85rem;
  color: #70757a;
}

.pagination {
  display: flex;
  justify-content: center;
  align-items: center;
  margin: 2rem 0;
}

.pagination-btn {
  padding: 0.5rem 1rem;
  background-color: #fff;
  border: 1px solid #ddd;
  border-radius: 4px;
  color: #4285f4;
  cursor: pointer;
}

.pagination-btn:disabled {
  color: #70757a;
  cursor: not-allowed;
}

.pagination-pages {
  display: flex;
  margin: 0 1rem;
}

.page-btn {
  width: 36px;
  height: 36px;
  display: flex;
  justify-content: center;
  align-items: center;
  margin: 0 0.25rem;
  border: none;
  background-color: transparent;
  color: #4285f4;
  cursor: pointer;
  border-radius: 50%;
}

.page-btn.active {
  background-color: #4285f4;
  color: #fff;
}

.related-searches {
  background-color: #fff;
  border-radius: 8px;
  padding: 1.5rem;
  box-shadow: 0 2px 4px rgba(0,0,0,0.05);
}

.section-title {
  font-size: 1.2rem;
  margin-bottom: 1rem;
  color: #333;
}

.related-list {
  display: flex;
  flex-wrap: wrap;
  gap: 0.75rem;
}

.related-item {
  padding: 0.5rem 1rem;
  background-color: #e8f0fe;
  color: #4285f4;
  border-radius: 16px;
  font-size: 0.9rem;
  cursor: pointer;
  text-decoration: none;
}

.related-item:hover {
  background-color: #d2e3fc;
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
  
  .results-header {
    flex-direction: column;
    align-items: flex-start;
    gap: 1rem;
  }
  
  .results-filters {
    flex-direction: column;
    width: 100%;
  }
}
</style>
