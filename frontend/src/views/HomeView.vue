<script setup>
import { computed, onMounted, ref } from 'vue'
import { useSessionStore } from '@/stores/session'
import { useWeekStore } from '@/stores/week'
import MemberList from '@/components/MemberList.vue'
import PageHeader from '@/components/ui/PageHeader.vue'

// Top bar and navigation are in AppShell.vue.
const session = useSessionStore()
const week = useWeekStore()
const copied = ref(false)

const household = computed(() => session.household)

onMounted(() => week.load())

async function copyCode() {
  await navigator.clipboard.writeText(household.value.join_code)
  copied.value = true
  setTimeout(() => (copied.value = false), 2000)
}
</script>

<template>
  <PageHeader :title="`Hi ${session.user.display_name}`">Here is your household at a glance.</PageHeader>

  <v-row>
    <v-col cols="12" md="7">
      <v-card class="pa-5 h-100">
        <h2 class="text-title-large mb-3">Members</h2>
        <MemberList :members="household.members" />
      </v-card>
    </v-col>

    <v-col v-if="session.isAdmin" cols="12" md="5">
      <v-card class="pa-5 h-100">
        <h2 class="text-title-large mb-1">Invite someone</h2>
        <p class="text-body-medium text-secondary mb-3">Share this code with the people you live with.</p>
        <div class="d-flex align-center">
          <code class="join-code text-title-large font-weight-bold" data-testid="join-code">{{ household.join_code }}</code>
          <v-spacer />
          <v-btn variant="tonal" color="primary" size="small" @click="copyCode">{{ copied ? 'Copied' : 'Copy' }}</v-btn>
        </div>
      </v-card>
    </v-col>

    <v-col cols="12">
      <v-card class="pa-5">
        <div class="d-flex align-center flex-wrap ga-2">
          <h2 class="text-title-large">This week</h2>
          <v-chip v-if="week.loaded && !week.error" size="small" variant="tonal"
                  :color="week.current ? 'primary' : undefined">
            {{ week.statusLabel }}
          </v-chip>
          <v-spacer />
          <v-btn :to="{ name: 'week' }" color="primary" variant="flat" append-icon="mdi-arrow-right">Open this week</v-btn>
        </div>
      </v-card>
    </v-col>
  </v-row>
</template>

<style scoped>
.join-code {
  padding: 4px 14px;
  border-radius: 12px;
  background: #e3e0f7;
  color: rgb(var(--v-theme-primary));
  letter-spacing: 0.08em;
}
</style>
