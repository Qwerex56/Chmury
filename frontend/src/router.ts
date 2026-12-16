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

/**
 * Po wdrożeniu nowej wersji otwarta karta ma stare nazwy plików widoków (hash w nazwie), które już nie istnieją:
 * przejście na np. /forum cicho się nie udaje. Wtedy przeładowujemy stronę na docelowy adres, raz na adres,
 * żeby pobrać aktualną wersję (strażnik w sessionStorage chroni przed pętlą, gdy plik naprawdę zniknął).
 */
router.onError((error, to) => {
  const message = error instanceof Error ? error.message : String(error)
  if (!/dynamically imported module|Importing a module script failed|error loading dynamically imported/i.test(message)) return
  const key = `chunk-reload:${to.fullPath}`
  if (sessionStorage.getItem(key)) return
  sessionStorage.setItem(key, '1')
  window.location.assign(to.fullPath)
})

router.afterEach((to) => sessionStorage.removeItem(`chunk-reload:${to.fullPath}`))
