<script setup>
import MemberAvatar from './MemberAvatar.vue'

// A member's avatar and name in a pill of their colour (e.g. column headers, legends).
defineProps({
  name: { type: String, required: true },
  color: { type: Object, required: true },
})
</script>

<template>
  <span class="member-chip" :style="{ background: color.tint, color: color.fg }">
    <MemberAvatar :name="name" :color="color" :size="22" />
    <span class="member-chip-name">{{ name }}</span>
  </span>
</template>

<style scoped>
.member-chip {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 3px 10px 3px 3px;
  border-radius: 999px;
  font-size: 0.875rem;
  font-weight: 600;
}
</style>
