<script setup>
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { useSessionStore } from '@/stores/session'
import { errorMessage } from '@/api'
import PageHeader from '@/components/ui/PageHeader.vue'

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
  <v-main class="bg-background">
    <v-container class="py-10" style="max-width: 860px">
      <div class="d-flex align-center ga-2 mb-6">
        <span class="brand-mark" aria-hidden="true"><v-icon icon="mdi-scale-balance" size="20" /></span>
        <span class="text-title-medium font-weight-bold">Equity tasks</span>
      </div>
      <PageHeader :title="`Hi ${session.user?.display_name}, set up your household`">
        <template #actions><v-btn variant="text" color="secondary" @click="logout">Log out</v-btn></template>
        Create a new household, or join one someone has already created.
      </PageHeader>

      <v-alert v-if="error" type="error" variant="tonal" density="compact" class="mb-4">{{ error }}</v-alert>

      <v-row>
        <v-col cols="12" md="6">
          <v-card class="pa-5 h-100">
            <h2 class="text-title-large mb-1">Create a household</h2>
            <p class="text-body-medium text-secondary mb-4">
              You will be its admin and get a code to invite the others.
            </p>
            <v-form @submit.prevent="create">
              <v-text-field v-model="name" label="Household name" maxlength="60" :rules="[required]" />
              <v-btn type="submit" color="primary" block :loading="busy">Create household</v-btn>
            </v-form>
          </v-card>
        </v-col>
        <v-col cols="12" md="6">
          <v-card class="pa-5 h-100">
            <h2 class="text-title-large mb-1">Join a household</h2>
            <p class="text-body-medium text-secondary mb-4">
              Enter the code an admin of the household gave you.
            </p>
            <v-form @submit.prevent="join">
              <v-text-field v-model="code" label="Join code" maxlength="20" autocomplete="off" :rules="[required]" />
              <v-btn type="submit" color="primary" variant="tonal" block :loading="busy">Join household</v-btn>
            </v-form>
          </v-card>
        </v-col>
      </v-row>
    </v-container>
  </v-main>
</template>

<style scoped>
.brand-mark {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 36px;
  height: 36px;
  border-radius: 11px;
  background: rgb(var(--v-theme-primary));
  color: #fff;
}
</style>
