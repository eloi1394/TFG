<script setup>
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { useSessionStore } from '@/stores/session'
import { errorMessage } from '@/api'

const session = useSessionStore()
const router = useRouter()

const name = ref('')
const code = ref('')
const error = ref('')
const busy = ref(false)
const required = (value) => !!value?.trim() || 'Required'

async function run(event, action) {
  const { valid } = await event
  if (!valid) return
  busy.value = true
  error.value = ''
  try {
    await action()
    router.push('/')
  } catch (e) {
    error.value = errorMessage(e)
  } finally {
    busy.value = false
  }
}

const create = (event) => run(event, () => session.createHousehold(name.value.trim()))
const join = (event) => run(event, () => session.joinHousehold(code.value.trim()))

async function logout() {
  await session.logout()
  router.push('/login')
}
</script>

<template>
  <v-main class="bg-grey-lighten-4">
    <v-container style="max-width: 820px">
      <div class="d-flex align-center mb-6">
        <h1 class="text-headline-small">Hi {{ session.user?.display_name }}, set up your household</h1>
        <v-spacer />
        <v-btn variant="text" @click="logout">Log out</v-btn>
      </div>

      <v-alert v-if="error" type="error" variant="tonal" density="compact" class="mb-4">{{ error }}</v-alert>

      <v-row>
        <v-col cols="12" md="6">
          <v-card class="pa-5 h-100" elevation="1">
            <h2 class="text-title-large mb-1">Create a household</h2>
            <p class="text-body-medium text-medium-emphasis mb-4">
              You will be its admin and get a code to invite the others.
            </p>
            <v-form @submit.prevent="create">
              <v-text-field v-model="name" label="Household name" maxlength="60" :rules="[required]" />
              <v-btn type="submit" color="primary" block :loading="busy">Create household</v-btn>
            </v-form>
          </v-card>
        </v-col>
        <v-col cols="12" md="6">
          <v-card class="pa-5 h-100" elevation="1">
            <h2 class="text-title-large mb-1">Join a household</h2>
            <p class="text-body-medium text-medium-emphasis mb-4">
              Enter the code an admin of the household gave you.
            </p>
            <v-form @submit.prevent="join">
              <v-text-field v-model="code" label="Join code" maxlength="20" autocomplete="off" :rules="[required]" />
              <v-btn type="submit" color="primary" variant="outlined" block :loading="busy">Join household</v-btn>
            </v-form>
          </v-card>
        </v-col>
      </v-row>
    </v-container>
  </v-main>
</template>
