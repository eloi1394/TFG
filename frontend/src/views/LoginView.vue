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
    <v-container class="d-flex fill-height align-center justify-center">
      <v-card class="pa-8" width="100%" max-width="440">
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
</style>
