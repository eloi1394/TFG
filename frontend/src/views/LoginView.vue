<script setup>
import { ref, computed } from 'vue'
import { useRouter } from 'vue-router'
import { useSessionStore } from '@/stores/session'
import { errorMessage } from '@/api'

const session = useSessionStore()
const router = useRouter()

const mode = ref('login')
const displayName = ref('')
const email = ref('')
const password = ref('')
const error = ref('')
const busy = ref(false)

const isSignup = computed(() => mode.value === 'signup')
const required = (value) => !!value?.trim() || 'Required'
const longEnough = (value) => (value?.length ?? 0) >= 8 || 'At least 8 characters'

async function submit(event) {
  const { valid } = await event
  if (!valid) return
  busy.value = true
  error.value = ''
  try {
    if (isSignup.value) await session.register(email.value.trim(), password.value, displayName.value.trim())
    else await session.login(email.value.trim(), password.value)
    router.push('/')
  } catch (e) {
    error.value = errorMessage(e)
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <v-main class="bg-background">
    <v-container class="d-flex fill-height align-center justify-center py-8">
      <div class="login-frame d-flex w-100">
        <!-- desktop: what the app is about, next to the form -->
        <section class="welcome d-none d-md-flex flex-column justify-space-between pa-10" aria-label="About Equity tasks">
          <div>
            <p class="welcome-title mb-4">Share the housework the way you agreed.</p>
            <p class="welcome-text mb-8">
              Everyone enters their free time, an admin lists the week's tasks, and the planner makes a fair week
              for the whole household.
            </p>
            <ul class="welcome-list">
              <li><v-icon icon="mdi-clock-outline" size="20" aria-hidden="true" /> Plans around each person's free time</li>
              <li><v-icon icon="mdi-scale-balance" size="20" aria-hidden="true" /> Keeps everyone close to the agreed split</li>
              <li><v-icon icon="mdi-check-circle-outline" size="20" aria-hidden="true" /> Tick tasks as you go, see the results</li>
            </ul>
          </div>
          <p class="welcome-foot">Equity tasks · TFG, UOC</p>
        </section>

      <v-card class="pa-8 login-card" width="100%">
        <div class="d-flex align-center ga-3 mb-3">
          <span class="brand-mark" aria-hidden="true"><v-icon icon="mdi-scale-balance" size="22" /></span>
          <h1 class="text-headline-small font-weight-bold">Equity tasks</h1>
        </div>
        <p class="text-body-medium text-secondary mb-6">
          A weekly plan for your household, split the way you agreed.
        </p>

        <v-tabs v-model="mode" grow class="mb-4" @update:model-value="error = ''">
          <v-tab value="login">Log in</v-tab>
          <v-tab value="signup">Sign up</v-tab>
        </v-tabs>

        <v-alert v-if="error" type="error" density="compact" class="mb-4">{{ error }}</v-alert>

        <v-form @submit.prevent="submit">
          <v-text-field
            v-if="isSignup"
            v-model="displayName"
            label="Your name"
            autocomplete="name"
            maxlength="50"
            :rules="[required]"
          />
          <v-text-field
            v-model="email"
            label="Email"
            type="email"
            autocomplete="email"
            :rules="[required]"
          />
          <v-text-field
            v-model="password"
            label="Password"
            type="password"
            :autocomplete="isSignup ? 'new-password' : 'current-password'"
            :rules="isSignup ? [required, longEnough] : [required]"
          />
          <v-btn type="submit" color="primary" block size="large" :loading="busy">
            {{ isSignup ? 'Create account' : 'Log in' }}
          </v-btn>
        </v-form>
      </v-card>
      </div>
    </v-container>
  </v-main>
</template>

<style scoped>
.brand-mark {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 40px;
  height: 40px;
  border-radius: 12px;
  background: rgb(var(--v-theme-primary));
  color: #fff;
}
.login-frame {
  max-width: 980px;
  border-radius: 28px;
  overflow: hidden;
  box-shadow: 0 24px 60px rgba(47, 42, 122, 0.14);
}
.welcome {
  flex: 1 1 55%;
  background: rgb(var(--v-theme-primary));
  color: #fff;
}
.welcome-title {
  font-family: 'Space Grotesk', 'Segoe UI', system-ui, sans-serif;
  font-size: 2rem;
  font-weight: 700;
  line-height: 1.2;
}
.welcome-text,
.welcome-foot {
  color: #d6d3f5; /* 9.4:1 on indigo */
}
.welcome-foot {
  font-size: 0.8125rem;
}
.welcome-list {
  list-style: none;
  padding: 0;
  display: grid;
  gap: 14px;
}
.welcome-list .v-icon {
  color: #f2b84b; /* amber accent, decoration only */
  margin-right: 8px;
}
.login-card {
  flex: 1 1 45%;
  max-width: 440px;
  margin: 0 auto;
}
@media (min-width: 840px) {
  .login-card {
    max-width: none;
    border-radius: 0 !important;
  }
}
@media (max-width: 839px) {
  .login-frame {
    box-shadow: none;
    max-width: 440px;
  }
}
</style>
