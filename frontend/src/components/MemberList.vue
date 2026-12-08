<script setup>
import { useSessionStore } from '@/stores/session'
import { useMemberColors } from '@/memberColors'
import MemberAvatar from '@/components/ui/MemberAvatar.vue'

// The household's members with their role. `markMe` adds "(you)"; the `actions` slot adds buttons per member.
defineProps({
  members: { type: Array, required: true },
  markMe: { type: Boolean, default: false },
})
const session = useSessionStore()
const colorOf = useMemberColors()
</script>

<template>
  <v-list lines="one" class="pa-0">
    <v-list-item v-for="member in members" :key="member.user_id" class="px-0 py-2">
      <template #prepend>
        <MemberAvatar :name="member.display_name" :color="colorOf(member.user_id)" :size="36" class="mr-3" />
      </template>
      <v-list-item-title>
        {{ member.display_name }}<span v-if="markMe && member.user_id === session.user?.id"
                                       class="text-secondary"> (you)</span>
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
