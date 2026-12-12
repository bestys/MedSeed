import { createRouter, createWebHistory } from 'vue-router'
import { useAuthStore } from '../stores/auth'

function canAuthor(user) {
  if (!user) return false
  if (user.role === 'admin') return true
  return user.role === 'reviewer' && !user.locale_expertise
}

const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes: [
    { path: '/', name: 'home', component: () => import('../views/home/HomePage.vue') },
    { path: '/login', name: 'login', component: () => import('../views/auth/AuthPage.vue'), props: { mode: 'login' } },
    { path: '/register', name: 'register', component: () => import('../views/auth/AuthPage.vue'), props: { mode: 'register' } },
    { path: '/profile', name: 'profile', component: () => import('../views/user/ProfilePage.vue'), meta: { requiresAuth: true } },
    { path: '/articles', name: 'articles', component: () => import('../views/article/ArticleListPage.vue') },
    { path: '/articles/mine', name: 'my-articles', component: () => import('../views/article/MyArticlesPage.vue'), meta: { requiresAuth: true, authorsOnly: true } },
    { path: '/articles/new', name: 'article-new', component: () => import('../views/article/ArticleEditorPage.vue'), meta: { requiresAuth: true, authorsOnly: true } },
    { path: '/articles/:id/edit', name: 'article-edit', component: () => import('../views/article/ArticleEditorPage.vue'), meta: { requiresAuth: true, authorsOnly: true } },
    { path: '/articles/:id', name: 'article-detail', component: () => import('../views/article/ArticleDetailPage.vue') },
    { path: '/search-results', name: 'search-results', component: () => import('../views/search/SearchResults.vue') },
    { path: '/admin/dashboard', name: 'dashboard', component: () => import('../views/admin/DashboardPage.vue'), meta: { roles: ['admin', 'reviewer'] } },
    { path: '/admin/themes', name: 'themes', component: () => import('../views/theme/ThemesPage.vue'), meta: { roles: ['admin', 'reviewer'] } },
    { path: '/admin/users', name: 'users', component: () => import('../views/admin/UsersPage.vue'), meta: { roles: ['admin'] } },
    { path: '/admin/activity', name: 'activity', component: () => import('../views/admin/ActivityPage.vue'), meta: { roles: ['admin'] } },
    { path: '/admin/authorizations', name: 'authorizations', component: () => import('../views/admin/AuthorizationPage.vue'), meta: { roles: ['admin'] } },
    { path: '/admin/credentials', name: 'credentials', component: () => import('../views/admin/CredentialsPage.vue'), meta: { roles: ['admin'] } },
    { path: '/admin/content', name: 'content', component: () => import('../views/admin/ContentPage.vue'), meta: { roles: ['admin', 'reviewer'] } },
    { path: '/admin/approvals', name: 'approvals', component: () => import('../views/admin/ApprovalsPage.vue'), meta: { roles: ['admin', 'reviewer'] } },
    { path: '/admin/translation-errors', name: 'translation-errors', component: () => import('../views/admin/TranslationErrorsPage.vue'), meta: { roles: ['admin', 'reviewer'] } },
    { path: '/admin/settings', name: 'settings', component: () => import('../views/admin/SettingsPage.vue'), meta: { roles: ['admin'] } },
    { path: '/admin/unmet', name: 'unmet', component: () => import('../views/admin/UnmetPage.vue'), meta: { roles: ['admin', 'reviewer'] } }
  ]
})

router.beforeEach((to) => {
  const auth = useAuthStore()
  if ((to.meta.requiresAuth || to.meta.roles) && !auth.isLoggedIn) {
    return { path: '/login', query: { redirect: to.fullPath } }
  }
  if (to.meta.roles && !to.meta.roles.includes(auth.user?.role)) {
    return { path: '/profile' }
  }
  if (to.meta.authorsOnly && !canAuthor(auth.user)) {
    return { path: '/profile' }
  }
  return true
})

export default router
