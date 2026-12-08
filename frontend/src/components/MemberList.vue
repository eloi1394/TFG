<script setup>
import { useSessionStore } from '@/stores/session'

// The household's members with their role. `markMe` adds "(you)"; the `actions` slot adds buttons per member.
defineProps({
  members: { type: Array, required: true },
  markMe: { type: Boolean, default: false },
})
const session = useSessionStore()
</script>

<template>
  <v-list lines="one" class="pa-0">
    <v-list-item v-for="member in members" :key="member.user_id" class="px-0">
      <template #prepend><v-icon icon="mdi-account-circle-outline" aria-hidden="true" /></template>
      <v-list-item-title>
        {{ member.display_name }}<span v-if="markMe && member.user_id === session.user?.id"
                                       class="text-medium-emphasis"> (you)</span>
      </v-list-item-title>
      <template #append>
        <v-chip size="small" :color="member.role === 'admin' ? 'primary' : undefined" variant="tonal">
          {{ member.role === 'admin' ? 'Admin' : 'Member' }}
        </v-chip>
        <slot name="actions" :member="member" />
      </template>
    </v-list-item>
  </v-list>
</template>
