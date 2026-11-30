import { createRouter, createWebHistory } from 'vue-router'
import HomeView from './views/HomeView.vue'
import { auth } from './stores/auth'

export const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/', name: 'home', component: HomeView },
    { path: '/mapa', name: 'map', component: () => import('./views/MapView.vue') },
    { path: '/atlas', name: 'atlas', component: () => import('./views/AtlasView.vue') },
    { path: '/forum', name: 'forum', component: () => import('./views/ForumView.vue') },
    { path: '/forum/:id', name: 'thread', component: () => import('./views/ThreadView.vue'), props: true },
    { path: '/profil', name: 'profile', component: () => import('./views/ProfileView.vue'), meta: { requiresAuth: true } },
    { path: '/logowanie', name: 'login', component: () => import('./views/AuthView.vue') },
    { path: '/status', name: 'status', component: () => import('./views/StatusView.vue') },
    { path: '/:pathMatch(.*)*', redirect: '/' },
  ],
})

router.beforeEach((to) => {
  if (to.meta.requiresAuth && !auth.isLoggedIn) {
    return { name: 'login', query: { next: to.fullPath } }
  }
})
