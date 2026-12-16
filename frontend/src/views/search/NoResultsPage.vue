<template>
  <div class="no-results-page">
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
      <div class="no-results-container">
        <div class="no-results-icon">
          <svg xmlns="http://www.w3.org/2000/svg" width="64" height="64" viewBox="0 0 24 24" fill="none" stroke="#4285f4" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <circle cx="11" cy="11" r="8"></circle>
            <line x1="21" y1="21" x2="16.65" y2="16.65"></line>
            <line x1="8" y1="11" x2="14" y2="11"></line>
          </svg>
        </div>
        <h2 class="no-results-title">未找到与"{{ searchQuery }}"相关的结果</h2>
        <p class="no-results-message">请尝试以下方法：</p>
        <ul class="suggestions-list">
          <li>检查您的拼写</li>
          <li>尝试使用更通用的关键词</li>
          <li>减少搜索关键词数量</li>
          <li>尝试使用同义词</li>
        </ul>
        
        <div class="feedback-section">
          <p>没有找到您需要的信息？</p>
          <button class="feedback-btn">提交反馈</button>
        </div>
      </div>

      <div class="popular-topics">
        <h3 class="section-title">热门主题</h3>
        <div class="topics-grid">
          <div class="topic-card" v-for="(topic, index) in popularTopics" :key="index" @click="quickSearch(topic.title)">
            <div class="topic-icon" v-html="topic.icon"></div>
            <h4 class="topic-title">{{ topic.title }}</h4>
            <p class="topic-description">{{ topic.description }}</p>
          </div>
        </div>
      </div>
    </main>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue';
import { useRouter, useRoute } from 'vue-router';

const router = useRouter();
const route = useRoute();
const searchQuery = ref('');

// 热门主题数据
const popularTopics = [
  {
    title: '人工智能',
    description: '探索AI技术的最新发展和应用',
    icon: '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="#4285f4" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 2a10 10 0 1 0 10 10H12V2z"/><path d="M12 2a10 10 0 0 1 10 10h-10V2z"/><path d="M12 12l0 10"/><path d="M12 12l10 0"/></svg>'
  },
  {
    title: '大数据',
    description: '了解大数据分析和应用场景',
    icon: '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="#4285f4" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="22 12 18 12 15 21 9 3 6 12 2 12"/></svg>'
  },
  {
    title: '云计算',
    description: '云服务和云架构的最佳实践',
    icon: '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="#4285f4" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M18 10h-1.26A8 8 0 1 0 9 20h9a5 5 0 0 0 0-10z"/></svg>'
  },
  {
    title: '区块链',
    description: '区块链技术及其应用案例',
    icon: '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="#4285f4" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="2" y="7" width="20" height="14" rx="2" ry="2"/><path d="M16 21V5a2 2 0 0 0-2-2h-4a2 2 0 0 0-2 2v16"/></svg>'
  }
];

// 初始化
onMounted(() => {
  if (route.query.q) {
    searchQuery.value = route.query.q;
  }
});

// 处理搜索
const handleSearch = () => {
  if (searchQuery.value.trim()) {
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
.no-results-page {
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

.no-results-container {
  background-color: #fff;
  border-radius: 8px;
  padding: 2rem;
  text-align: center;
  margin-bottom: 2rem;
  box-shadow: 0 2px 4px rgba(0,0,0,0.05);
}

.no-results-icon {
  margin-bottom: 1.5rem;
}

.no-results-title {
  font-size: 1.5rem;
  margin-bottom: 1rem;
  color: #333;
}

.no-results-message {
  font-size: 1.1rem;
  margin-bottom: 1rem;
  color: #5f6368;
}

.suggestions-list {
  list-style-type: none;
  padding: 0;
  margin: 0 0 2rem;
  text-align: center;
}

.suggestions-list li {
  margin: 0.5rem 0;
  color: #5f6368;
}

.feedback-section {
  margin-top: 2rem;
  padding-top: 1.5rem;
  border-top: 1px solid #eee;
}

.feedback-btn {
  padding: 0.75rem 1.5rem;
  background-color: #4285f4;
  color: white;
  border: none;
  border-radius: 4px;
  cursor: pointer;
  font-weight: 500;
  margin-top: 0.5rem;
}

.section-title {
  font-size: 1.3rem;
  margin-bottom: 1.5rem;
  color: #333;
  text-align: center;
}

.topics-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(180px, 1fr));
  gap: 1.5rem;
}

.topic-card {
  background-color: #fff;
  border-radius: 8px;
  padding: 1.5rem;
  text-align: center;
  box-shadow: 0 2px 4px rgba(0,0,0,0.05);
  cursor: pointer;
  transition: transform 0.3s ease, box-shadow 0.3s ease;
}

.topic-card:hover {
  transform: translateY(-5px);
  box-shadow: 0 4px 8px rgba(0,0,0,0.1);
}

.topic-icon {
  margin-bottom: 1rem;
}

.topic-title {
  font-size: 1.1rem;
  margin-bottom: 0.5rem;
  color: #333;
}

.topic-description {
  font-size: 0.9rem;
  color: #5f6368;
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
  
  .topics-grid {
    grid-template-columns: 1fr 1fr;
  }
}

@media (max-width: 480px) {
  .topics-grid {
    grid-template-columns: 1fr;
  }
}
</style>
