<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { auth } from './stores/auth'

const router = useRouter()
const today = new Date().toLocaleDateString('pl-PL', { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' })
const renderTime = ref('')

function logout() {
  auth.logout()
  router.push('/')
}

onMounted(() => {
  // Prawdziwy czas od startu nawigacji do zamontowania aplikacji.
  renderTime.value = (performance.now() / 1000).toFixed(3).replace('.', ',')
})
</script>

<template>
  <div class="page">
    <header class="banner">
      <RouterLink to="/" class="logo">
        <img src="/favicon.svg" alt="" width="54" height="54" />
        <span>
          <strong>Atlas Grzybów</strong>
          <small>forum i mapa polskich grzybiarzy</small>
        </span>
      </RouterLink>
      <div class="today">Dzisiaj jest {{ today }}</div>
    </header>

    <nav class="navbar">
      <RouterLink to="/" class="home-link">Strona główna</RouterLink>
      <RouterLink to="/forum">Forum</RouterLink>
      <RouterLink to="/mapa">Mapa grzybów</RouterLink>
      <RouterLink to="/atlas">Atlas gatunków</RouterLink>
      <RouterLink v-if="auth.isLoggedIn" to="/profil">Mój profil</RouterLink>
      <span class="spacer" />
      <RouterLink to="/status">Stan serwisu</RouterLink>
    </nav>

    <div class="welcome">
      <template v-if="auth.isLoggedIn">
        Witaj, <strong>{{ auth.user?.userName }}</strong>!
        <span v-if="auth.isModerator" class="badge">moderator</span>
        [ <button class="link" @click="logout">Wyloguj</button> ]
      </template>
      <template v-else>
        Witaj, <strong>Gościu</strong>!
        <RouterLink to="/logowanie">Zaloguj się</RouterLink> albo
        <RouterLink :to="{ path: '/logowanie', query: { tryb: 'rejestracja' } }">zarejestruj</RouterLink>, żeby pisać na forum i dodawać znaleziska.
      </template>
    </div>

    <main>
      <RouterView />
    </main>

    <footer class="footer">
      Atlas Grzybów © 2026 · Darz grzyb! 🍄<br />
      Strona wygenerowana w {{ renderTime }} s · Najlepiej oglądać w rozdzielczości 1024×768
    </footer>
  </div>
</template>
