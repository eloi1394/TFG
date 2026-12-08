<script setup>
import { computed } from 'vue'
import { initials } from '@/memberColors'

// A member's initials on their colour. Decorative by default (the name is written next to it); pass `label`
// when the avatar is shown alone.
const props = defineProps({
  name: { type: String, required: true },
  color: { type: Object, required: true }, // an entry of MEMBER_COLORS
  size: { type: Number, default: 32 },
  label: { type: Boolean, default: false },
})
const style = computed(() => ({
  width: `${props.size}px`,
  height: `${props.size}px`,
  fontSize: `${Math.round(props.size * 0.4)}px`,
  background: props.color.solid,
  color: props.color.on,
}))
</script>

<template>
  <span class="member-avatar" :style="style" :role="label ? 'img' : undefined" :aria-label="label ? name : undefined"
        :aria-hidden="label ? undefined : 'true'">{{ initials(name) }}</span>
</template>

<style scoped>
.member-avatar {
  display: inline-flex;
  flex-shrink: 0;
  align-items: center;
  justify-content: center;
  border-radius: 50%;
  font-weight: 700;
  line-height: 1;
}
</style>
